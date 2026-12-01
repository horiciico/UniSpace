"""A professor's subjects, and scheduling an exam for some of their groups.

- professor_subjects: the distinct subjects the professor teaches (activities not CANCELLED),
  each with the groups that take part. Subjects are matched by name.
- cancel_exam: the professor's own exam, while it has not started.
- schedule_exam: one one-off EXAM activity for the chosen groups, on a date that is in an exam
  session for every group's faculty, in half-hour steps (D-030). The professor and every group
  must be free; a room taken by a lower level can be bumped (D-037). One atomic write.
"""

import uuid
from collections import defaultdict
from datetime import date, datetime, time

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.academic_calendar import all_in_exam_session, get_period_type_for_date
from app.availability import slot_clashes
from app.bump_api import BumpOptions, settle
from app.bump_engine import Placement
from app.models import (
    AcademicPeriodType,
    Activity,
    ActivityGroup,
    ActivityType,
    Classroom,
    Parity,
    Priority,
    Professor,
    Status,
    StudentGroup,
    User,
)
from app.planning import LOCAL_TZ, lock_schedule, session_window
from app.refusals import Reason, Refused


def professor_subjects(db: Session, professor: Professor) -> list[dict]:
    """[{name, groups: [{id, name}]}] by subject name, each subject's groups by name."""
    rows = db.execute(
        select(Activity.name, StudentGroup.id, StudentGroup.name)
        .outerjoin(ActivityGroup, ActivityGroup.activity_id == Activity.id)
        .outerjoin(StudentGroup, StudentGroup.id == ActivityGroup.group_id)
        .where(Activity.professor_id == professor.id, Activity.status != Status.CANCELLED)
    ).all()
    groups_of: dict[str, dict[uuid.UUID, str]] = defaultdict(dict)
    for name, group_id, group_name in rows:
        bucket = groups_of[name]  # a subject with no group still counts
        if group_id is not None:
            bucket[group_id] = group_name
    return [
        {
            "name": name,
            "groups": [
                {"id": str(group_id), "name": group_name}
                for group_id, group_name in sorted(bucket.items(), key=lambda item: item[1])
            ],
        }
        for name, bucket in sorted(groups_of.items())
    ]


def write_exam(
    db: Session,
    professor: Professor,
    user: User,
    subject_name: str,
    group_ids: list[uuid.UUID],
    exam_date: date,
    start: time,
    end: time,
    classroom_id: uuid.UUID,
) -> Activity:
    """Add the exam and its groups without checking or committing."""
    exam = Activity(
        name=subject_name,
        type=ActivityType.EXAM,
        priority=Priority.EXAM,
        classroom_id=classroom_id,
        day_of_week=exam_date.isoweekday(),
        start_time=start,
        end_time=end,
        parity=Parity.ALL,
        specific_date=exam_date,
        professor_id=professor.id,
        professor_name=professor.name,
        user_id=user.id,
        status=Status.APPROVED,
        is_manually_modified=True,
    )
    db.add(exam)
    db.flush()
    for group_id in group_ids:
        db.add(ActivityGroup(activity_id=exam.id, group_id=group_id))
    return exam


def cancel_exam(
    db: Session, professor: Professor, activity_id: uuid.UUID, now: datetime
) -> Activity:
    """Cancel a future exam of the professor's (D-037). The row is kept, marked as edited here so
    an import leaves it alone (D-015). Returns the exam, committed, or raises."""
    lock_schedule(db)
    exam = db.get(Activity, activity_id)
    if exam is None:
        raise Refused(404, Reason("examNotFound"))
    if exam.type != ActivityType.EXAM or exam.specific_date is None:
        raise Refused(400, Reason("notAnExam"))
    if exam.professor_id != professor.id:
        raise Refused(403, Reason("notYourExam"))
    if exam.status == Status.CANCELLED:
        raise Refused(409, Reason("examCancelled"))
    assert exam.start_time is not None
    if datetime.combine(exam.specific_date, exam.start_time, tzinfo=LOCAL_TZ) <= now:
        raise Refused(409, Reason("examStarted"))
    exam.status = Status.CANCELLED
    exam.is_manually_modified = True
    db.commit()
    return exam


def schedule_exam(
    db: Session,
    professor: Professor,
    user: User,
    subject_name: str,
    group_ids: list[uuid.UUID],
    exam_date: date,
    start_time: time,
    end_time: time,
    classroom_id: uuid.UUID,
    today: date,
    options: BumpOptions,
) -> tuple[Activity, Classroom, list[str]]:
    """Schedule the exam. Returns the activity, its room and the group names, or raises."""
    lock_schedule(db)
    subject = next(
        (s for s in professor_subjects(db, professor) if s["name"] == subject_name), None
    )
    if subject is None:
        raise Refused(400, Reason("notYourSubject"))
    allowed = {group["id"]: group["name"] for group in subject["groups"]}
    chosen = list(dict.fromkeys(str(group_id) for group_id in group_ids))
    if not chosen:
        raise Refused(400, Reason("noGroup"))
    if any(group_id not in allowed for group_id in chosen):
        raise Refused(400, Reason("groupNotInSubject"))
    if exam_date < today:
        raise Refused(400, Reason("examDatePast"))
    try:
        start, end = session_window(start_time, end_time)
    except ValueError as exc:
        raise Refused(400, exc.args[0]) from exc
    room = db.get(Classroom, classroom_id)
    if room is None:
        raise Refused(404, Reason("roomNotFound"))
    if not room.is_bookable:
        raise Refused(400, Reason("roomNotBookable"))

    groups = [(uuid.UUID(group_id), allowed[group_id]) for group_id in chosen]
    if not all_in_exam_session(db, exam_date, [group_id for group_id, _ in groups]):
        raise Refused(400, Reason("notExamSessionDate"))
    if get_period_type_for_date(db, exam_date, room.faculty_id) == AcademicPeriodType.HOLIDAY:
        raise Refused(400, Reason("roomOnHoliday"))
    reasons = slot_clashes(db, exam_date, start, end, professor.id, groups, room.id)
    group_ids = [group_id for group_id, _ in groups]
    placement = Placement(
        priority=Priority.EXAM,
        day=exam_date,
        start=start,
        end=end,
        room_id=room.id,
        professor_id=professor.id,
        group_ids=frozenset(group_ids),
    )

    def apply(session: Session) -> Activity:
        return write_exam(
            session, professor, user, subject_name, group_ids, exam_date, start, end, room.id
        )

    try:
        exam = settle(db, placement, reasons, apply, options)
    except IntegrityError:
        db.rollback()
        raise Refused(409, Reason("justScheduled")) from None
    db.refresh(exam)
    return exam, room, sorted(name for _, name in groups)
