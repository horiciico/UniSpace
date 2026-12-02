"""Reads what the bump search needs from the database (D-037). Writes nothing.

Occupants come from planning.occurrences (parity, calendar, cancellations and moves, as on the
timetable) and approved bookings. Requirements are the recorded ones, else the current room's
(D-036); a room of unknown capacity gives no minimum.
"""

import uuid
from collections import defaultdict
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.academic_calendar import all_in_exam_session, get_period_type_for_date
from app.bump_engine import BumpPlan, Item, Placement, Room, Snapshot, resolve
from app.models import (
    Activity,
    ActivityGroup,
    BoardType,
    Booking,
    BookingStatus,
    Classroom,
    Priority,
)
from app.planning import occurrences
from app.room_eligibility import eligible_rooms


def _boards(kinds: list[BoardType] | None) -> frozenset[str]:
    """The board kinds as names. "none" is no board, so it adds nothing."""
    return frozenset(kind.value for kind in kinds or [] if kind != BoardType.NONE)


def _requirements(
    row: Activity | Booking, room: Classroom
) -> tuple[int | None, bool, frozenset[str]]:
    """What a replacement needs: the recorded values, else what the current room has (D-036)."""
    seats = row.required_seats if row.required_seats is not None else room.capacity
    projector = (
        row.needs_projector if row.needs_projector is not None else room.has_projector is True
    )
    boards = _boards(row.needs_boards if row.needs_boards is not None else room.board_types)
    return seats, projector, boards


def build_snapshot(db: Session, placement: Placement) -> Snapshot:
    """The placement's day and the next one (a replacement is never later)."""
    days = (placement.day, placement.day + timedelta(days=1))
    classrooms = {room.id: room for room in db.scalars(select(Classroom)).all()}
    rooms = [
        Room(
            r.id, r.name, r.faculty_id, r.capacity, r.has_projector is True, _boards(r.board_types)
        )
        for r in eligible_rooms(db, None, False)
        if r.capacity is not None
    ]

    found = [
        o for o in occurrences(db, days[0], days[1]) if (o.activity.id, o.day) != placement.vacates
    ]
    groups: dict[uuid.UUID, set[uuid.UUID]] = defaultdict(set)
    links = select(ActivityGroup.activity_id, ActivityGroup.group_id).where(
        ActivityGroup.activity_id.in_({o.activity.id for o in found})
    )
    for activity_id, group_id in db.execute(links).all():
        groups[activity_id].add(group_id)

    items: list[Item] = []
    for o in found:
        activity = o.activity
        assert o.start_time is not None and o.end_time is not None
        room = classrooms[activity.classroom_id]
        seats, projector, boards = _requirements(activity, room)
        own_groups = frozenset(groups[activity.id])
        exam_days = (
            frozenset(d for d in days if all_in_exam_session(db, d, list(own_groups)))
            if activity.priority == Priority.EXAM
            else frozenset()
        )
        items.append(
            Item(
                "activity",
                activity.id,
                activity.priority,
                o.day,
                o.start_time,
                o.end_time,
                room.id,
                room.faculty_id,
                seats,
                projector,
                activity.professor_id,
                own_groups,
                exam_days,
                boards,
            )
        )

    pending: list[Item] = []
    bookings = select(Booking).where(
        Booking.specific_date.in_(days),
        Booking.status.in_([BookingStatus.APPROVED, BookingStatus.PENDING]),
    )
    for booking in db.scalars(bookings).all():
        room = classrooms[booking.classroom_id]
        seats, projector, boards = _requirements(booking, room)
        item = Item(
            "booking",
            booking.id,
            booking.priority,
            booking.specific_date,
            booking.start_time,
            booking.end_time,
            room.id,
            room.faculty_id,
            seats,
            projector,
            boards=boards,
        )
        (items if booking.status == BookingStatus.APPROVED else pending).append(item)

    calendar = {
        (faculty_id, day): get_period_type_for_date(db, day, faculty_id)
        for faculty_id in {room.faculty_id for room in classrooms.values()}
        for day in days
    }
    return Snapshot(rooms, items, pending, calendar)


def dry_run(db: Session, placement: Placement, now: datetime) -> BumpPlan:
    """What would happen if the placement were made now. Nothing is changed."""
    return resolve(build_snapshot(db, placement), placement, now)
