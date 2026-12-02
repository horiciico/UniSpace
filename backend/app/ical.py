"""The timetable as an iCalendar file (C-013): one VEVENT per class day and per booking.

Every occurrence is written out for its own date (no RRULE), so odd and even weeks, holidays and
one-off changes need no special handling: `occurrences()` already applies them (Q-017). A class
that does not happen (cancelled, or its week cancelled) is left out; a moved one has its new day and
time. Times are Europe/Bucharest. The UIDs are stable, so a calendar app updates an event it has.
Names, rooms and titles are stored text and are written as they are (D-012).
"""

import uuid
from datetime import UTC, date, datetime, time

from icalendar import Calendar, Event
from sqlalchemy import ColumnElement, select
from sqlalchemy.orm import Session

from app import config
from app.models import (
    Activity,
    ActivityGroup,
    Booking,
    BookingStatus,
    Classroom,
    PlanningTimeUnit,
    StudentGroup,
)
from app.planning import LOCAL_TZ, Occurrence, occurrences
from app.routers.schedule import activity_items

CALENDAR_NAME = "UniSpace Timetable"


def _host() -> str:
    """The public host of the site, from APP_BASE_URL: the part after the UID's @."""
    base = config.APP_BASE_URL.split("://", 1)[-1]
    return base.split("/", 1)[0]


def feed_url(token: str) -> str:
    return f"{config.APP_BASE_URL.rstrip('/')}/api/calendar/feed/{token}.ics"


def _local(day: date, at: time) -> datetime:
    return datetime.combine(day, at, tzinfo=LOCAL_TZ)


def _location(room: Classroom) -> str:
    return f"{room.name} ({room.access_notes})" if room.access_notes else room.name


def _room_lines(room: Classroom) -> list[str]:
    lines = []
    if room.access_notes:
        lines.append(f"Access: {room.access_notes}")
    if room.equipment_notes:
        lines.append(f"Equipment: {room.equipment_notes}")
    return lines


def _unit_for_day(units: list[PlanningTimeUnit], day: date) -> uuid.UUID | None:
    """The faculty's unit a day is drawn from: the latest-starting one that covers it."""
    covering = [u for u in units if u.start_date <= day <= u.end_date]
    return max(covering, key=lambda u: u.start_date).id if covering else None


def _group_conditions(group_id: uuid.UUID) -> list[ColumnElement[bool]]:
    return [
        Activity.id.in_(select(ActivityGroup.activity_id).where(ActivityGroup.group_id == group_id))
    ]


def timetable_occurrences(
    db: Session,
    first: date,
    last: date,
    group_id: uuid.UUID | None,
    room_id: uuid.UUID | None,
    faculty_id: uuid.UUID | None,
    professor_id: uuid.UUID | None = None,
) -> list[Occurrence]:
    """A group's, a room's or a professor's classes between first and last, as the timetable
    shows them.

    A group's weekly classes come only from its faculty's planning unit of each day, as in the
    weekly timetable; a room, being shared, shows the classes of every unit, and a professor's
    timetable does too (as in C-009). One-offs always show.
    """
    if room_id is not None:
        found = occurrences(db, first, last, Activity.classroom_id == room_id)
    elif professor_id is not None:
        return occurrences(db, first, last, Activity.professor_id == professor_id)
    elif group_id is not None:
        found = occurrences(db, first, last, *_group_conditions(group_id))
    else:
        return []
    if room_id is None and faculty_id is not None:
        units = list(
            db.scalars(
                select(PlanningTimeUnit).where(
                    PlanningTimeUnit.faculty_id == faculty_id,
                    PlanningTimeUnit.start_date <= last,
                    PlanningTimeUnit.end_date >= first,
                )
            )
        )
        found = [
            o
            for o in found
            if o.activity.specific_date is not None or o.unit_id == _unit_for_day(units, o.day)
        ]
    return found


def build_calendar(
    db: Session,
    first: date,
    last: date,
    *,
    group_id: uuid.UUID | None = None,
    room_id: uuid.UUID | None = None,
    professor_id: uuid.UUID | None = None,
    faculty_id: uuid.UUID | None = None,
    user_id: uuid.UUID | None = None,
    include_bookings: bool = True,
    now: datetime | None = None,
) -> bytes:
    """The .ics file: the classes of the group, room or professor, and the user's own approved
    bookings."""
    stamp = now or datetime.now(UTC)
    host = _host()
    calendar = Calendar()
    calendar.add("prodid", "-//UniSpace//Timetable//EN")
    calendar.add("version", "2.0")
    calendar.add("calscale", "GREGORIAN")
    calendar.add("x-wr-calname", CALENDAR_NAME)
    calendar.add("x-wr-timezone", "Europe/Bucharest")

    found = timetable_occurrences(db, first, last, group_id, room_id, faculty_id, professor_id)
    info = {(i["id"], i["date"]): i for i in activity_items(db, found)}
    for o in sorted(found, key=lambda o: (o.day, o.start_time, o.activity.name)):
        assert o.start_time is not None and o.end_time is not None
        activity = o.activity
        item = info[(str(activity.id), o.day.isoformat())]
        lines = [f"Type: {activity.type.value}"]
        if activity.professor_name:
            lines.append(f"Teacher: {activity.professor_name}")
        if item["groups"]:
            lines.append("Group: " + ", ".join(item["groups"]))
        lines += _room_lines(activity.classroom)

        event = Event()
        event.add("uid", f"class-{activity.id}-{o.day.isoformat()}@{host}")
        event.add("dtstamp", stamp)
        event.add("dtstart", _local(o.day, o.start_time))
        event.add("dtend", _local(o.day, o.end_time))
        event.add("summary", activity.name)
        event.add("location", _location(activity.classroom))
        event.add("description", "\n".join(lines))
        calendar.add_component(event)

    if include_bookings and user_id is not None:
        rows = db.execute(
            select(Booking, Classroom)
            .join(Classroom, Classroom.id == Booking.classroom_id)
            .where(
                Booking.user_id == user_id,
                Booking.status == BookingStatus.APPROVED,
                Booking.specific_date.between(first, last),
            )
            .order_by(Booking.specific_date, Booking.start_time)
        ).all()
        for booking, room in rows:
            event = Event()
            event.add("uid", f"booking-{booking.id}@{host}")
            event.add("dtstamp", stamp)
            event.add("dtstart", _local(booking.specific_date, booking.start_time))
            event.add("dtend", _local(booking.specific_date, booking.end_time))
            event.add("summary", f"[Booking] Room {room.name} - {booking.title}")
            event.add("location", _location(room))
            event.add("description", "\n".join([f"Booking: {booking.title}", *_room_lines(room)]))
            calendar.add_component(event)

    calendar.add_missing_timezones()
    return calendar.to_ical()


def group_exists(db: Session, group_id: uuid.UUID) -> bool:
    return db.get(StudentGroup, group_id) is not None
