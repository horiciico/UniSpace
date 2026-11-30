"""The conflict list (D-033): classes, approved bookings and exams that use the same room, professor
or group at the same time.

At least one side is an imported class; pending bookings do not count. Two weekly classes that meet
again and again are one conflict. Nothing is changed: an admin accepts the overlaps that are meant.
An accepted conflict is recognised by a fingerprint of both sides (when, where, who), so it stays
away until one of them changes.
"""

import hashlib
import json
import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from itertools import combinations

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import (
    Activity,
    ActivityException,
    ActivityGroup,
    ActivityType,
    Booking,
    BookingStatus,
    Classroom,
    Faculty,
    ImportConflict,
    PlanningTimeUnit,
    StudentGroup,
)
from app.planning import hhmm, local_today, occurrences

TYPES = ("room", "professor", "group")


@dataclass(frozen=True)
class Side:
    """One thing that takes a room at a time on a date."""

    key: str  # the activity or booking
    kind: str  # "imported", "added", "exam" or "booking"
    official: bool  # an imported weekly class
    weekly: bool  # happens at its own weekly slot (not a one-off and not moved)
    start: time
    end: time
    room_id: uuid.UUID
    room: str
    professor_id: uuid.UUID | None
    professor: str | None
    groups: tuple[tuple[str, str], ...]  # (id, name)
    faculty: str | None
    title: str
    parity: str

    def shown(self) -> dict:
        return {
            "kind": self.kind,
            "title": self.title,
            "professor": self.professor,
            "groups": [name for _, name in self.groups],
            "faculty": self.faculty,
            "room": self.room,
            "start": hhmm(self.start),
            "end": hhmm(self.end),
        }

    def signature(self) -> list:
        """What an acceptance depends on. A new title alone changes nothing."""
        return [
            self.key,
            hhmm(self.start),
            hhmm(self.end),
            str(self.room_id),
            str(self.professor_id),
            [group_id for group_id, _ in self.groups],
            self.parity,
        ]


def _last_day(db: Session, first: date) -> date:
    ends = [
        db.scalar(select(func.max(PlanningTimeUnit.end_date))),
        db.scalar(select(func.max(Activity.specific_date))),
        db.scalar(
            select(func.max(Booking.specific_date)).where(Booking.status == BookingStatus.APPROVED)
        ),
    ]
    return max([first, *(day for day in ends if day is not None)])


def _sides_by_date(db: Session, first: date) -> dict[date, list[Side]]:
    last = _last_day(db, first)
    groups: dict[uuid.UUID, list[tuple[str, str]]] = defaultdict(list)
    for activity_id, group_id, name in db.execute(
        select(ActivityGroup.activity_id, StudentGroup.id, StudentGroup.name)
        .join(StudentGroup, StudentGroup.id == ActivityGroup.group_id)
        .order_by(StudentGroup.name, StudentGroup.id)
    ).all():
        groups[activity_id].append((str(group_id), name))
    faculties = dict(
        db.execute(
            select(PlanningTimeUnit.id, Faculty.code).join(
                Faculty, Faculty.id == PlanningTimeUnit.faculty_id
            )
        ).all()
    )
    moved = {
        (activity_id, new_date or original)
        for activity_id, original, new_date in db.execute(
            select(
                ActivityException.activity_id,
                ActivityException.original_date,
                ActivityException.new_date,
            )
        ).all()
    }

    days: dict[date, list[Side]] = defaultdict(list)
    for o in occurrences(db, first, last):
        row = o.activity
        official = row.external_id is not None and row.specific_date is None
        if row.external_id is not None:
            kind = "imported"
        else:
            kind = "exam" if row.type == ActivityType.EXAM else "added"
        days[o.day].append(
            Side(
                key=str(row.id),
                kind=kind,
                official=official,
                weekly=row.specific_date is None and (row.id, o.day) not in moved,
                start=o.start_time or row.start_time,
                end=o.end_time or row.end_time,
                room_id=row.classroom_id,
                room=row.classroom.name,
                professor_id=row.professor_id,
                professor=row.professor_name,
                groups=tuple(groups.get(row.id, ())),
                faculty=faculties.get(row.planning_time_unit_id)
                if row.planning_time_unit_id
                else None,
                title=row.name,
                parity=row.parity.value,
            )
        )
    for booking, room in db.execute(
        select(Booking, Classroom)
        .join(Classroom, Classroom.id == Booking.classroom_id)
        .where(Booking.status == BookingStatus.APPROVED, Booking.specific_date >= first)
    ).all():
        days[booking.specific_date].append(
            Side(
                key=str(booking.id),
                kind="booking",
                official=False,
                weekly=False,
                start=booking.start_time,
                end=booking.end_time,
                room_id=room.id,
                room=room.name,
                professor_id=None,
                professor=None,
                groups=(),
                faculty=None,
                title=booking.title,
                parity="ALL",
            )
        )
    return days


def _overlapping_pairs(sides: list[Side]):
    """Pairs that share something and overlap in time, at least one of them imported."""
    shared: dict[tuple, list[Side]] = defaultdict(list)
    for side in sides:
        shared["room", side.room_id].append(side)
        if side.professor_id is not None:
            shared["professor", side.professor_id].append(side)
        for group_id, _ in side.groups:
            shared["group", group_id].append(side)
    seen: set[tuple[str, str, time, time]] = set()
    for together in shared.values():
        for a, b in combinations(sorted(together, key=lambda s: (s.key, s.start)), 2):
            pair = (a.key, b.key, a.start, b.start)
            if pair in seen or a.key == b.key or not (a.official or b.official):
                continue
            if a.start < b.end and b.start < a.end:
                seen.add(pair)
                yield a, b


def _conflict(day: date, a: Side, b: Side) -> dict:
    weekly = a.weekly and b.weekly
    theirs = {group_id for group_id, _ in b.groups}
    groups = [name for group_id, name in a.groups if group_id in theirs]
    professor = a.professor_id is not None and a.professor_id == b.professor_id
    matches = (a.room_id == b.room_id, professor, bool(groups))
    when = [day.isoweekday()] if weekly else [day.isoformat()]
    raw = json.dumps([when, a.signature(), b.signature()])
    return {
        "fingerprint": hashlib.sha1(raw.encode("utf-8")).hexdigest(),
        "types": [name for name, match in zip(TYPES, matches, strict=True) if match],
        "date": None if weekly else day.isoformat(),
        "weekday": day.isoweekday(),
        "start": hhmm(max(a.start, b.start)),
        "end": hhmm(min(a.end, b.end)),
        "parity": (a.parity if a.parity != "ALL" else b.parity) if weekly else "ALL",
        "shared": {
            "room": a.room if matches[0] else None,
            "professor": (a.professor or b.professor) if professor else None,
            "groups": groups,
        },
        "faculties": sorted({f for f in (a.faculty, b.faculty) if f}),
        "first": a.shown(),
        "second": b.shown(),
    }


def _order(item: dict) -> tuple:
    return (
        item["date"] or "",
        item["weekday"],
        item["start"],
        item["first"]["room"],
        item["fingerprint"],
    )


def find_conflicts(db: Session, first: date) -> list[dict]:
    """Every conflict from `first` on: the weekly ones first, then those of a single date."""
    found: dict[str, dict] = {}
    for day, sides in sorted(_sides_by_date(db, first).items()):
        for a, b in _overlapping_pairs(sides):
            item = _conflict(day, a, b)
            found.setdefault(item["fingerprint"], item)
    return sorted(found.values(), key=_order)


def refresh(db: Session, first: date) -> int:
    """Store what overlaps now. Returns how many are not accepted. The caller commits."""
    items = {item["fingerprint"]: item for item in find_conflicts(db, first)}
    stored = {row.fingerprint: row for row in db.scalars(select(ImportConflict)).all()}
    for fingerprint, row in stored.items():
        if fingerprint in items:
            row.data, row.present = items[fingerprint], True
        elif row.accepted_at is None:
            db.delete(row)
        else:  # kept, so that it stays accepted if it comes back unchanged
            row.present = False
    db.add_all(
        ImportConflict(fingerprint=fingerprint, data=item, present=True)
        for fingerprint, item in items.items()
        if fingerprint not in stored
    )
    db.flush()
    return sum(
        1
        for fingerprint in items
        if fingerprint not in stored or stored[fingerprint].accepted_at is None
    )


def check_now() -> int:
    """refresh() from today, in its own transaction: for an import run."""
    with SessionLocal() as db:
        count = refresh(db, local_today())
        db.commit()
    return count


def listing(db: Session) -> dict:
    """The conflicts that wait, and how many of the current ones were accepted."""
    rows = db.scalars(select(ImportConflict).where(ImportConflict.present)).all()
    return {
        "items": sorted((row.data for row in rows if row.accepted_at is None), key=_order),
        "accepted": sum(1 for row in rows if row.accepted_at is not None),
    }


def accept(db: Session, fingerprints: list[str], user_id: uuid.UUID) -> None:
    """Unknown or already accepted fingerprints are left alone. The caller commits."""
    db.execute(
        update(ImportConflict)
        .where(ImportConflict.fingerprint.in_(fingerprints), ImportConflict.accepted_at.is_(None))
        .values(accepted_at=datetime.now(UTC), accepted_by=user_id)
    )
    db.expire_all()
