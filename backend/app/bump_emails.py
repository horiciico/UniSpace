"""Who is emailed after a bump or a professor's move (D-037). Call only once the change is saved.

The messages are queued on the request's BackgroundTasks. Nothing here can fail the request: a
problem while preparing one item's emails is logged with the error's type only (no address, no
title), and the others are still queued. A failed send is logged by email_service.
"""

import logging
import uuid
from collections.abc import Callable
from datetime import date

from fastapi import BackgroundTasks
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.bump_engine import BumpPlan, Item, PlannedMove, Slot
from app.email_service import (
    Where,
    send_announcement_email,
    send_booking_cancelled_email,
    send_bump_cancelled_email,
    send_bump_rejected_email,
    send_exam_cancelled_email,
    send_relocated_email,
    send_timetable_change_email,
)
from app.models import (
    Activity,
    ActivityGroup,
    Announcement,
    AnnouncementGroup,
    Booking,
    BookingStatus,
    BookingSystemReason,
    Classroom,
    Professor,
    Role,
    User,
)

logger = logging.getLogger(__name__)


def queue_bump_emails(db: Session, plan: BumpPlan, background_tasks: BackgroundTasks) -> None:
    """The emails of a committed plan: moved, cancelled and rejected."""
    for move in plan.moves:
        _safely(db, _moved, db, move, background_tasks)
    for cancellation in plan.cancellations:
        _safely(db, _cancelled, db, cancellation.item, background_tasks)
    for item in plan.pending_rejections:
        _safely(db, _rejected, db, item, background_tasks)


def queue_move_emails(
    db: Session,
    activity_id: uuid.UUID,
    original_date: date,
    moved: Activity,
    background_tasks: BackgroundTasks,
) -> None:
    """The students of a class or exam a professor moved. `activity_id` is the one moved from."""
    _safely(db, _professor_move, db, activity_id, original_date, moved, background_tasks)


def queue_announcement_emails(
    db: Session, announcement: Announcement, author: str, background_tasks: BackgroundTasks
) -> None:
    """The students of the groups of an announcement someone posted, each once (D-041)."""
    _safely(db, _announcement, db, announcement, author, background_tasks)


def queue_owner_cancel_email(
    db: Session,
    booking: Booking,
    email: str,
    was_approved: bool,
    background_tasks: BackgroundTasks,
) -> None:
    """To the owner who cancelled their booking or request."""
    _safely(db, _owner_cancelled, db, booking, email, was_approved, background_tasks)


def queue_exam_cancel_emails(
    db: Session, exam: Activity, background_tasks: BackgroundTasks
) -> None:
    """The students of an exam its professor cancelled."""
    _safely(db, _exam_cancelled, db, exam, background_tasks)


def _safely(db: Session, step: Callable, *args) -> None:
    try:
        step(*args)
    except Exception as error:
        db.rollback()  # the change is committed already; this only frees a failed read
        logger.error("An email about a schedule change was not queued (%s).", type(error).__name__)


def _where(db: Session, slot: Slot) -> Where:
    room = db.get(Classroom, slot.room_id)
    assert room is not None
    return Where(room.name, slot.day, slot.start, slot.end)


def _students(db: Session, group_ids) -> list[str]:
    """The students whose study formation is one of the groups (D-022), each once."""
    if not group_ids:
        return []
    return list(
        db.scalars(
            select(User.email)
            .where(User.role == Role.STUDENT, User.study_formation_id.in_(group_ids))
            .order_by(User.email)
        ).all()
    )


def _owner(db: Session, booking_id: uuid.UUID) -> tuple[Booking, str]:
    booking = db.get(Booking, booking_id)
    assert booking is not None
    user = db.get(User, booking.user_id)
    assert user is not None
    return booking, user.email


def _professor_email(db: Session, activity: Activity) -> str | None:
    """The professor of the activity, else the account that scheduled it."""
    if activity.professor_id is not None:
        professor = db.get(Professor, activity.professor_id)
        if professor is not None:
            return professor.email
    user = db.get(User, activity.user_id) if activity.user_id else None
    return user.email if user else None


def _moved(db: Session, move: PlannedMove, background_tasks: BackgroundTasks) -> None:
    old, new = _where(db, move.old), _where(db, move.new)
    if move.item.kind == "booking":
        booking, email = _owner(db, move.item.id)
        background_tasks.add_task(send_relocated_email, email, booking.title, old, new, True)
        return
    activity = db.get(Activity, move.item.id)
    assert activity is not None
    professor = _professor_email(db, activity)
    if professor is not None:
        background_tasks.add_task(send_relocated_email, professor, activity.name, old, new, False)
    for email in _students(db, move.item.group_ids):
        background_tasks.add_task(send_timetable_change_email, email, activity.name, old, new)


def _cancelled(db: Session, item: Item, background_tasks: BackgroundTasks) -> None:
    booking, email = _owner(db, item.id)
    background_tasks.add_task(
        send_bump_cancelled_email, email, booking.title, _where(db, item.slot)
    )


def _rejected(db: Session, item: Item, background_tasks: BackgroundTasks) -> None:
    booking, email = _owner(db, item.id)
    # The commit leaves alone a request its owner cancelled in the meantime.
    if (booking.status, booking.system_reason) != (
        BookingStatus.REJECTED,
        BookingSystemReason.ROOM_TAKEN,
    ):
        return
    background_tasks.add_task(send_bump_rejected_email, email, booking.title, _where(db, item.slot))


def _professor_move(
    db: Session,
    activity_id: uuid.UUID,
    original_date: date,
    moved: Activity,
    background_tasks: BackgroundTasks,
) -> None:
    source = db.get(Activity, activity_id)
    assert source is not None and moved.specific_date is not None
    old = _where(db, Slot(source.classroom_id, original_date, source.start_time, source.end_time))
    new = _where(
        db, Slot(moved.classroom_id, moved.specific_date, moved.start_time, moved.end_time)
    )
    groups = db.scalars(
        select(ActivityGroup.group_id).where(ActivityGroup.activity_id == moved.id)
    ).all()
    for email in _students(db, groups):
        background_tasks.add_task(send_timetable_change_email, email, moved.name, old, new)


def _announcement(
    db: Session, announcement: Announcement, author: str, background_tasks: BackgroundTasks
) -> None:
    groups = db.scalars(
        select(AnnouncementGroup.group_id).where(
            AnnouncementGroup.announcement_id == announcement.id
        )
    ).all()
    for email in _students(db, groups):
        background_tasks.add_task(
            send_announcement_email,
            email,
            announcement.subject_name,
            announcement.title,
            announcement.body,
            announcement.kind.value,
            announcement.event_date,
            author,
        )


def _owner_cancelled(
    db: Session,
    booking: Booking,
    email: str,
    was_approved: bool,
    background_tasks: BackgroundTasks,
) -> None:
    slot = Slot(booking.classroom_id, booking.specific_date, booking.start_time, booking.end_time)
    background_tasks.add_task(
        send_booking_cancelled_email, email, booking.title, _where(db, slot), was_approved
    )


def _exam_cancelled(db: Session, exam: Activity, background_tasks: BackgroundTasks) -> None:
    assert exam.specific_date is not None
    slot = Slot(exam.classroom_id, exam.specific_date, exam.start_time, exam.end_time)
    where = _where(db, slot)
    groups = db.scalars(
        select(ActivityGroup.group_id).where(ActivityGroup.activity_id == exam.id)
    ).all()
    for email in _students(db, groups):
        background_tasks.add_task(send_exam_cancelled_email, email, exam.name, where)
