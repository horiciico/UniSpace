import uuid
from datetime import date, datetime, time

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.academic_calendar import get_period_type_for_date
from app.auth import get_current_user
from app.bump_api import BumpFields, BumpOptions, check_plan, settle
from app.bump_emails import queue_owner_cancel_email
from app.bump_engine import Placement
from app.db import get_db
from app.models import (
    Activity,
    Booking,
    BookingStatus,
    Classroom,
    Faculty,
    Priority,
    Role,
    User,
    booking_priority,
)
from app.planning import (
    LOCAL_TZ,
    hhmm,
    local_now,
    lock_schedule,
    occurrences,
    validate_booking_times,
)

router = APIRouter(prefix="/api/bookings", tags=["bookings"])


class BookingIn(BumpFields):
    classroom_id: uuid.UUID
    specific_date: date
    start_time: time
    end_time: time
    title: str

    @field_validator("title")
    @classmethod
    def title_is_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("title must not be empty")
        if len(value) > 255:
            raise ValueError("title must be at most 255 characters")
        return value

    @field_validator("start_time", "end_time")
    @classmethod
    def local_time_only(cls, value: time) -> time:
        if value.tzinfo is not None:
            raise ValueError("a time is local, without a time zone")
        return value


def _overlaps(start: time, end: time, other_start: time, other_end: time) -> bool:
    return start < other_end and other_start < end


def approved_busy(db: Session, day: date) -> list[tuple[uuid.UUID, time, time]]:
    """(room, start, end) of every approved booking on a day. Pending bookings do not block."""
    rows = db.execute(
        select(Booking.classroom_id, Booking.start_time, Booking.end_time).where(
            Booking.specific_date == day, Booking.status == BookingStatus.APPROVED
        )
    ).all()
    return [(room_id, start, end) for room_id, start, end in rows]


def clash(db: Session, room_id: uuid.UUID, day: date, start: time, end: time) -> str | None:
    """Why a room is taken from start to end on a day, or None.

    Recurring activities count on their weeks and parity, and as they really happen (the shared
    occurrences helper: cancelled ones do not, a moved one counts at its new time, Q-017).
    Approved bookings count; pending ones do not.
    """
    for occurrence in occurrences(db, day, day, Activity.classroom_id == room_id):
        assert occurrence.start_time is not None and occurrence.end_time is not None
        if _overlaps(start, end, occurrence.start_time, occurrence.end_time):
            return (
                f"The room is taken from {hhmm(occurrence.start_time)} "
                f"to {hhmm(occurrence.end_time)} by {occurrence.activity.name}."
            )
    for room, busy_start, busy_end in approved_busy(db, day):
        if room == room_id and _overlaps(start, end, busy_start, busy_end):
            return (
                f"The room is taken from {hhmm(busy_start)} to {hhmm(busy_end)} "
                "by an approved booking."
            )
    return None


def booking_out(booking: Booking, room_name: str, faculty_name: str | None) -> dict:
    return {
        "id": str(booking.id),
        "classroom_id": str(booking.classroom_id),
        "room_name": room_name,
        "faculty_name": faculty_name,  # null when unowned; the frontend shows "Campus" (D-012)
        "specific_date": booking.specific_date.isoformat(),
        "start_time": hhmm(booking.start_time),
        "end_time": hhmm(booking.end_time),
        "title": booking.title,
        "status": booking.status.value,
        "created_at": booking.created_at.isoformat() if booking.created_at else None,
        "decided_at": booking.decided_at.isoformat() if booking.decided_at else None,
        "system_reason": booking.system_reason.value if booking.system_reason else None,
        "decision_message": booking.decision_message,  # the admin's message, if any (issue #23)
    }


def _faculty_name(db: Session, room: Classroom) -> str | None:
    faculty = db.get(Faculty, room.faculty_id) if room.faculty_id else None
    return faculty.name if faculty else None


def new_booking(
    db: Session,
    user: User,
    classroom_id: uuid.UUID,
    day: date,
    start: time,
    end: time,
    title: str,
) -> Booking:
    """Add the user's booking without committing. An admin's is approved at once (D-023)."""
    booking = Booking(
        user_id=user.id,
        classroom_id=classroom_id,
        specific_date=day,
        start_time=start,
        end_time=end,
        title=title,
        priority=booking_priority(user.role),
        status=BookingStatus.APPROVED if user.role == Role.ADMIN else BookingStatus.PENDING,
    )
    db.add(booking)
    db.flush()
    return booking


@router.post("", status_code=201)
def create_booking(
    body: BookingIn,
    background_tasks: BackgroundTasks,
    dry_run: bool = False,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """A booking request. Admins' bookings are approved at once; others wait for an admin.

    An admin's booking and an organization's request outrank students' (D-037): `dry_run` previews
    what would move, and `allow_bump` with the preview's `plan_token` confirms it. An organization's
    request stays pending, and nothing moves until an admin approves it.
    """
    room = db.get(Classroom, body.classroom_id)
    if room is None:
        raise HTTPException(404, "Room not found.")
    if not room.is_bookable:
        raise HTTPException(400, "This room cannot be booked.")
    try:
        period_type = get_period_type_for_date(db, body.specific_date, room.faculty_id)
        start, end = validate_booking_times(period_type, body.start_time, body.end_time)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    options = BumpOptions.of(body, dry_run, local_now(), background_tasks)
    if datetime.combine(body.specific_date, start, tzinfo=LOCAL_TZ) <= options.now:
        raise HTTPException(400, "That time has already passed.")
    lock_schedule(db)
    reason = clash(db, room.id, body.specific_date, start, end)
    reasons = [reason] if reason is not None else []
    level = booking_priority(user.role)
    placement = Placement(level, body.specific_date, start, end, room.id)

    def apply(session: Session) -> Booking:
        return new_booking(session, user, room.id, body.specific_date, start, end, body.title)

    if user.role == Role.ADMIN:
        booking = settle(db, placement, reasons, apply, options)
    else:
        # Previews, and an organization's request over a lower level. A student's request cannot
        # outrank anything, so a taken slot is refused as it is.
        if dry_run or (reasons and level >= Priority.STUDENT_ORG):
            check_plan(db, placement, reasons, options)
        elif reasons:
            raise HTTPException(409, reason)
        booking = apply(db)
        db.commit()
    db.refresh(booking)
    return booking_out(booking, room.name, _faculty_name(db, room))


@router.get("/my")
def my_bookings(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[dict]:
    """Your bookings: upcoming ones first (earliest date and start, newest created first on a tie),
    then the past ones, most recent first."""
    rows = db.execute(
        select(Booking, Classroom.name, Faculty.name)
        .join(Classroom, Classroom.id == Booking.classroom_id)
        .outerjoin(Faculty, Faculty.id == Classroom.faculty_id)
        .where(Booking.user_id == user.id)
    ).all()
    today = local_now().date()
    upcoming = [row for row in rows if row[0].specific_date >= today]
    past = [row for row in rows if row[0].specific_date < today]
    upcoming.sort(key=lambda row: row[0].created_at or datetime.min, reverse=True)
    upcoming.sort(key=lambda row: (row[0].specific_date, row[0].start_time))
    past.sort(key=lambda row: (row[0].specific_date, row[0].start_time), reverse=True)
    return [
        booking_out(booking, room_name, faculty_name)
        for booking, room_name, faculty_name in upcoming + past
    ]


@router.delete("/{booking_id}")
def cancel_booking(
    booking_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """Cancel your own pending request, or your approved booking that has not started yet (D-037).
    The row is kept with status cancelled, and you are emailed."""
    lock_schedule(db)  # a bump may be moving this booking right now
    booking = db.get(Booking, booking_id)
    if booking is None:
        raise HTTPException(404, "Booking not found.")
    if booking.user_id != user.id:
        raise HTTPException(403, "You can only cancel your own bookings.")
    if booking.status not in (BookingStatus.PENDING, BookingStatus.APPROVED):
        raise HTTPException(409, "Only a pending or approved booking can be cancelled.")
    was_approved = booking.status == BookingStatus.APPROVED
    starts = datetime.combine(booking.specific_date, booking.start_time, tzinfo=LOCAL_TZ)
    if was_approved and starts <= local_now():
        raise HTTPException(409, "Only a booking that has not started yet can be cancelled.")
    booking.status = BookingStatus.CANCELLED
    db.commit()
    queue_owner_cancel_email(db, booking, user.email, was_approved, background_tasks)
    room = db.get(Classroom, booking.classroom_id)
    assert room is not None
    return booking_out(booking, room.name, _faculty_name(db, room))
