"""Moving one teaching occurrence (step 3; D-026, business rules 1 to 6).

- A weekly occurrence moves by an ActivityException with is_cancelled = True (the original slot
  stops happening, so it is free at once) plus a new one-off row for the new slot.
- A one-off moves by a new one-off row, and the old row is set CANCELLED. An imported one-off is
  marked is_manually_modified, so the ETL does not overwrite it.
- Whole 90-minute modules only; the room must be bookable; a new date before today is refused.
- An exam moves only within the exam session of its groups' faculties (D-029).
- A new date that is a holiday or an exam session for the teaching faculty or the room's faculty
  is refused (D-029). An exam may move within a session, not onto a holiday.
- The new slot must be free for the activity's groups. The room and the professor follow the
  priority bump (D-037): lower levels may be moved, and a professor's own classes do not block
  their class move.
"""

import uuid
from datetime import date, time

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.academic_calendar import (
    day_without_classes,
    exam_outside_session,
    teaching_faculty_ids,
)
from app.availability import slot_clashes
from app.bump_api import BumpOptions, settle
from app.bump_engine import Placement
from app.models import (
    AcademicPeriodType,
    Activity,
    ActivityException,
    ActivityGroup,
    Classroom,
    Parity,
    Professor,
    Status,
    StudentGroup,
    User,
)
from app.planning import booking_window, lock_schedule, occurrences
from app.refusals import Reason, Refused

REFUSALS = {
    AcademicPeriodType.HOLIDAY: "moveOntoHoliday",
    AcademicPeriodType.EXAM_SESSION: "moveIntoSession",
}


def write_move(
    db: Session,
    activity: Activity,
    user: User,
    original_date: date,
    new_date: date,
    start: time,
    end: time,
    room: Classroom,
    group_ids: list[uuid.UUID],
) -> Activity:
    """Add the move without checking or committing: returns the new one-off."""
    if activity.specific_date is not None:
        activity.status = Status.CANCELLED
        activity.is_manually_modified = True
    else:
        db.add(
            ActivityException(
                activity_id=activity.id,
                original_date=original_date,
                is_cancelled=True,
                created_by_id=user.id,
            )
        )
    new = Activity(
        name=activity.name,
        type=activity.type,
        priority=activity.priority,
        classroom_id=room.id,
        day_of_week=new_date.isoweekday(),
        start_time=start,
        end_time=end,
        parity=Parity.ALL,
        specific_date=new_date,
        professor_id=activity.professor_id,
        professor_name=activity.professor_name,
        user_id=user.id,
        status=Status.APPROVED,
        is_manually_modified=True,
        required_seats=activity.required_seats,
        needs_projector=activity.needs_projector,
        needs_boards=activity.needs_boards,
    )
    db.add(new)
    db.flush()
    for group_id in group_ids:
        db.add(ActivityGroup(activity_id=new.id, group_id=group_id))
    return new


def move_occurrence(
    db: Session,
    professor: Professor,
    user: User,
    activity_id: uuid.UUID,
    original_date: date,
    new_date: date,
    start_time: time,
    end_time: time,
    new_classroom_id: uuid.UUID,
    today: date,
    options: BumpOptions,
) -> tuple[Activity, Classroom]:
    """Move one occurrence: returns the new one-off and its room, or raises HTTPException."""
    lock_schedule(db)
    activity = db.get(Activity, activity_id)
    if activity is None:
        raise Refused(404, Reason("activityNotFound"))
    if activity.professor_id != professor.id:
        raise Refused(403, Reason("notYourActivity"))
    if new_date < today:
        raise Refused(400, Reason("newDatePast"))
    try:
        start, end = booking_window(start_time, end_time)
    except ValueError as exc:
        raise Refused(400, exc.args[0]) from exc
    room = db.get(Classroom, new_classroom_id)
    if room is None:
        raise Refused(404, Reason("roomNotFound"))
    if not room.is_bookable:
        raise Refused(400, Reason("roomNotBookable"))
    faculties = teaching_faculty_ids(db, activity) | {room.faculty_id}
    closed = day_without_classes(db, new_date, faculties, activity)
    if closed is not None:
        raise Refused(400, Reason(REFUSALS[closed]))
    if exam_outside_session(db, new_date, activity):
        raise Refused(400, Reason("examOutsideSession"))

    is_one_off = activity.specific_date is not None
    if is_one_off:
        if original_date != activity.specific_date:
            raise Refused(400, Reason("oneOffDate"))
    elif (
        db.scalar(
            select(ActivityException.id).where(
                ActivityException.activity_id == activity.id,
                ActivityException.original_date == original_date,
            )
        )
        is not None
    ):
        raise Refused(400, Reason("alreadyMoved"))
    if not occurrences(db, original_date, original_date, Activity.id == activity.id):
        raise Refused(400, Reason("noOccurrence"))

    groups = [
        (group.id, group.name)
        for group in db.scalars(
            select(StudentGroup)
            .join(ActivityGroup, ActivityGroup.group_id == StudentGroup.id)
            .where(ActivityGroup.activity_id == activity.id)
        ).all()
    ]
    same_day = new_date == original_date
    reasons = slot_clashes(
        db,
        new_date,
        start,
        end,
        professor.id,
        groups,
        room.id,
        exclude_activity_id=activity.id if same_day else None,
    )
    group_ids = [group_id for group_id, _ in groups]
    placement = Placement(
        priority=activity.priority,
        day=new_date,
        start=start,
        end=end,
        room_id=room.id,
        professor_id=professor.id,
        group_ids=frozenset(group_ids),
        vacates=(activity.id, original_date),
    )

    def apply(session: Session) -> Activity:
        return write_move(
            session, activity, user, original_date, new_date, start, end, room, group_ids
        )

    try:
        new = settle(db, placement, reasons, apply, options)
    except IntegrityError:
        db.rollback()
        raise Refused(409, Reason("justMoved")) from None
    db.refresh(new)
    return new, room
