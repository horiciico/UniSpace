"""Which modules of a day a professor and some groups can use, and which rooms are free in each.

Built on planning.occurrences, so parity, one-offs, exceptions, cancellations and moves apply the
same way as on the timetable. Approved bookings block a room; pending ones do not (D-023). Only
bookable rooms are listed, as in the free-room search.

A room whose every occupant ranks below the activity being placed is listed apart, as one a bump
could take (D-037). A class move is not blocked by the professor's own classes.

Reusable by PR 2 (Schedule Exam): it takes any list of groups and a day.
"""

import uuid
from collections import defaultdict
from datetime import date, time

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.academic_calendar import (
    all_in_exam_session,
    day_without_classes,
    exam_outside_session,
    get_period_type_for_date,
    teaching_faculty_ids,
)
from app.models import (
    AcademicPeriodType,
    Activity,
    ActivityGroup,
    Booking,
    BookingStatus,
    Classroom,
    Faculty,
    Priority,
)
from app.planning import MODULES, hhmm, occurrences
from app.refusals import Reason
from app.routers.bookings import approved_busy

Busy = tuple[str, time, time]  # (what is on, start, end)
BLOCKED = {AcademicPeriodType.HOLIDAY: "holiday", AcademicPeriodType.EXAM_SESSION: "examSession"}


def _overlaps(start: time, end: time, other_start: time, other_end: time) -> bool:
    return start < other_end and other_start < end


def _busy_of(db: Session, day: date, exclude: uuid.UUID | None, *conditions) -> list[Busy]:
    """Occurrences of the conditions on the day, minus the excluded activity's own occurrence."""
    found: list[Busy] = []
    for o in occurrences(db, day, day, *conditions):
        if exclude is not None and o.activity.id == exclude:
            continue
        assert o.start_time is not None and o.end_time is not None
        found.append((o.activity.name, o.start_time, o.end_time))
    return found


def _first_clash(busy: list[Busy], start: time, end: time) -> Busy | None:
    for item in busy:
        if _overlaps(start, end, item[1], item[2]):
            return item
    return None


def _day_state(
    db: Session,
    day: date,
    professor_id: uuid.UUID,
    groups: list[tuple[uuid.UUID, str]],
    exclude_activity_id: uuid.UUID | None,
    moved: Activity | None,
):
    """What is busy on the day: the professor, each group, each room; and the bookable rooms."""
    # A class may be moved beside the professor's own classes (D-037, rule 2).
    beside = moved is not None and moved.priority == Priority.COURSE
    own = [Activity.professor_id == professor_id]
    if beside:
        own.append(Activity.priority != Priority.COURSE)
    professor_busy = _busy_of(db, day, exclude_activity_id, *own)
    group_busy: list[tuple[str, list[Busy]]] = []
    for group_id, group_name in groups:
        in_group = Activity.id.in_(
            select(ActivityGroup.activity_id).where(ActivityGroup.group_id == group_id)
        )
        group_busy.append((group_name, _busy_of(db, day, exclude_activity_id, in_group)))

    # Per room: (start, end, priority) of everything in it.
    room_busy: dict[uuid.UUID, list[tuple[time, time, int]]] = defaultdict(list)
    for o in occurrences(db, day, day):
        activity = o.activity
        if exclude_activity_id is not None and activity.id == exclude_activity_id:
            continue
        own_course = activity.professor_id == professor_id and activity.priority == Priority.COURSE
        if beside and own_course:
            continue
        assert o.start_time is not None and o.end_time is not None
        room_busy[activity.classroom_id].append((o.start_time, o.end_time, activity.priority))
    bookings = select(Booking).where(
        Booking.specific_date == day, Booking.status == BookingStatus.APPROVED
    )
    for booking in db.scalars(bookings).all():
        room_busy[booking.classroom_id].append(
            (booking.start_time, booking.end_time, booking.priority)
        )

    # Each room with the name of the faculty that owns it (None for a campus room).
    rooms = db.execute(
        select(Classroom, Faculty.name)
        .outerjoin(Faculty, Faculty.id == Classroom.faculty_id)
        .where(Classroom.is_bookable.is_(True))
        .order_by(Classroom.name)
    ).all()
    return professor_busy, group_busy, room_busy, rooms


def _reason(start: time, end: time, professor_busy, group_busy) -> list[Reason]:
    """Why the professor or a group cannot use start-end; [] when they can. Names what is on."""
    reasons: list[Reason] = []
    clash = _first_clash(professor_busy, start, end)
    if clash is not None:
        reasons.append(
            Reason("professorBusy", name=clash[0], start=hhmm(clash[1]), end=hhmm(clash[2]))
        )
    for group_name, busy in group_busy:
        clash = _first_clash(busy, start, end)
        if clash is not None:
            reasons.append(Reason("groupBusy", group=group_name, name=clash[0]))
    return reasons


def _why(reasons: list[Reason]) -> dict:
    return {
        "available": not reasons,
        "conflict_reason": " ".join(reasons) or None,
        "conflict_reasons": [reason.as_dict() for reason in reasons],
    }


def _rooms_at(rooms, room_busy, start: time, end: time, level: int | None) -> dict:
    """The bookable rooms free in start-end, and those a placement of `level` could take: every
    occurrence and approved booking that overlaps ranks below it."""
    free: list[dict] = []
    bumpable: list[dict] = []
    for room, faculty_name in rooms:
        there = [p for s, e, p in room_busy.get(room.id, []) if _overlaps(start, end, s, e)]
        if there and (level is None or max(there) >= level):
            continue
        (bumpable if there else free).append(
            {
                "id": str(room.id),
                "name": room.name,
                "capacity": room.capacity,
                "has_projector": room.has_projector,
                "is_field_verified": room.is_field_verified,
                "faculty_id": str(room.faculty_id) if room.faculty_id else None,
                "faculty_name": faculty_name,
            }
        )
    return {"free_classrooms": free, "bumpable_classrooms": bumpable}


def day_availability(
    db: Session,
    day: date,
    professor_id: uuid.UUID,
    groups: list[tuple[uuid.UUID, str]],
    exclude_activity_id: uuid.UUID | None = None,
) -> list[dict]:
    """One entry per module of the day: whether the professor and every group are free in it,
    the reason when not, and the bookable rooms free in it. On a holiday or exam session of the
    moved activity's faculty no module is available, and rooms of such a faculty are left out; for
    an exam, no module is available on a holiday or outside its exam session (D-029)."""
    moved = db.get(Activity, exclude_activity_id) if exclude_activity_id else None
    blocked = (
        day_without_classes(db, day, teaching_faculty_ids(db, moved), moved) if moved else None
    )
    outside = moved is not None and exam_outside_session(db, day, moved)
    professor_busy, group_busy, room_busy, rooms = _day_state(
        db, day, professor_id, groups, exclude_activity_id, moved
    )
    level = moved.priority if moved else None
    closed = {
        faculty_id
        for faculty_id in {room.faculty_id for room, _ in rooms}
        if day_without_classes(db, day, {faculty_id}, moved) is not None
    }
    rooms = [row for row in rooms if row[0].faculty_id not in closed]
    modules = []
    for start, end in MODULES:
        reason = _reason(start, end, professor_busy, group_busy)
        if blocked:
            reason.insert(0, Reason(BLOCKED[blocked]))
        elif outside:
            reason.insert(0, Reason("notExamSession"))
        modules.append(
            {
                "start_time": hhmm(start),
                "end_time": hhmm(end),
                **_why(reason),
                **_rooms_at(rooms, room_busy, start, end, level),
            }
        )
    return modules


def interval_availability(
    db: Session,
    day: date,
    start: time,
    end: time,
    professor_id: uuid.UUID,
    groups: list[tuple[uuid.UUID, str]],
    exclude_activity_id: uuid.UUID | None = None,
) -> dict:
    """Any start-end interval of the day (an exam can be 2 hours, or start at 14:30). Same shape as
    a module entry. Overlap decides: a class that starts inside the interval takes it.
    `exam_session` says whether every group's faculty is in an exam session that day; rooms of a
    faculty on holiday are left out (D-030)."""
    moved = db.get(Activity, exclude_activity_id) if exclude_activity_id else None
    professor_busy, group_busy, room_busy, rooms = _day_state(
        db, day, professor_id, groups, exclude_activity_id, moved
    )
    level = moved.priority if moved else Priority.EXAM  # the caller is the exam dialog
    on_holiday = {
        faculty_id
        for faculty_id in {room.faculty_id for room, _ in rooms}
        if get_period_type_for_date(db, day, faculty_id) == AcademicPeriodType.HOLIDAY
    }
    rooms = [row for row in rooms if row[0].faculty_id not in on_holiday]
    reason = _reason(start, end, professor_busy, group_busy)
    return {
        "start_time": hhmm(start),
        "end_time": hhmm(end),
        **_why(reason),
        **_rooms_at(rooms, room_busy, start, end, level),
        "exam_session": all_in_exam_session(db, day, [group_id for group_id, _ in groups]),
    }


def slot_clashes(
    db: Session,
    day: date,
    start: time,
    end: time,
    professor_id: uuid.UUID,
    groups: list[tuple[uuid.UUID, str]],
    room_id: uuid.UUID,
    exclude_activity_id: uuid.UUID | None = None,
) -> list[str]:
    """Why the professor, a group or the room cannot use start-end on the day; [] when all are free.

    The excluded activity's own occurrence on `day` does not count (a move's own original slot).
    Approved bookings block the room; pending ones do not (D-023).
    """
    reasons: list[str] = []
    clash = _first_clash(
        _busy_of(db, day, exclude_activity_id, Activity.professor_id == professor_id), start, end
    )
    if clash is not None:
        reasons.append(f"Professor busy: {clash[0]} {hhmm(clash[1])}-{hhmm(clash[2])}.")
    for group_id, group_name in groups:
        in_group = Activity.id.in_(
            select(ActivityGroup.activity_id).where(ActivityGroup.group_id == group_id)
        )
        clash = _first_clash(_busy_of(db, day, exclude_activity_id, in_group), start, end)
        if clash is not None:
            reasons.append(f"Group {group_name} busy: {clash[0]}.")

    room_busy = _busy_of(db, day, exclude_activity_id, Activity.classroom_id == room_id)
    room_busy += [
        ("an approved booking", booked_start, booked_end)
        for booked_room, booked_start, booked_end in approved_busy(db, day)
        if booked_room == room_id
    ]
    clash = _first_clash(room_busy, start, end)
    if clash is not None:
        reasons.append(f"Room busy: {clash[0]} {hhmm(clash[1])}-{hhmm(clash[2])}.")
    return reasons
