"""Step 4: load the weekly schedule files into PostgreSQL.

Reads files that were just downloaded (step 3 into a temporary folder), never files left from an
earlier run, and loads them only into the faculty's current planning unit. Writes:
- classrooms: one row per ULBS room id. Capacity is NULL when the ULBS rooms list has none.
- student_groups: one row per ULBS studyFormation id.
- activity_groups: the formations of the row's entries, plus every group or subgroup whose
  ULBS timetable lists one of those entries (D-039), except entries of its own subgroups. A
  group whose timetable could not be read keeps the links it had.
- activities: one row per (room, day, parity, start, end). Every entry that falls in the same
  row becomes that one row. A row is named by its subject; a slot with several subjects is
  named "A / B" (D-034), and one with none "Didactic Activity". Every row has priority 5.

Rules:
- an entry with no room, or an online entry, is not stored
- rows edited by an admin (is_manually_modified) are never changed
- nothing is deleted (D-032): a row of the planning unit that no longer appears in the feed
  is set CANCELLED, and set APPROVED again if it comes back. A file with no class to store
  cancels nothing. Bookings, moves and exams are never written
- a row is the same class only with the same professor (id or name) and study groups (those of
  its entries; groups added from their own timetables do not count); otherwise the old row is
  set CANCELLED and keeps its moves, and a new row is added
- a faculty that would lose (cancel or replace) more than 10% of its imported classes is left
  unchanged unless it was allowed
- a file that cannot be read or loaded is reported and does not stop the other files
- a database error is reported by its class and SQLSTATE only: its text can hold names

Run through the compose profile (it downloads first; also the last step of the full pipeline):
    docker compose --profile etl run --rm etl --step load
    docker compose --profile etl run --rm etl --step load --faculty ing
"""

import argparse
import asyncio
import hashlib
import json
import re
import sys
import tempfile
import uuid
from collections.abc import Callable, Collection
from dataclasses import dataclass, field
from datetime import time
from pathlib import Path

import httpx
from sqlalchemy import delete, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import (
    Activity,
    ActivityException,
    ActivityGroup,
    ActivityType,
    Classroom,
    Faculty,
    Parity,
    PlanningTimeUnit,
    Priority,
    Status,
    StudentGroup,
)
from etl.common import SCHEDULE_BASE_URL, describe_db_error
from etl.schedule.common import TIMEOUT_SECONDS
from etl.schedule.download import (
    DownloadResult,
    download_schedules,
    format_download_summary,
    study_formations,
)

# The path's faculty is ignored by the API; `?faculty=` selects the owning faculty's rooms.
# Owner-less rooms only appear in the list without the parameter, so both are read.
ROOMS_URL = SCHEDULE_BASE_URL + "/api/faculties/ing/rooms"

DAY_NUMBERS = {
    "Monday": 1, "Tuesday": 2, "Wednesday": 3, "Thursday": 4,
    "Friday": 5, "Saturday": 6, "Sunday": 7,  # ISO, Monday = 1 (D-008)
}
PARITY_BY_API = {0: Parity.ALL, 1: Parity.ODD, 2: Parity.EVEN}  # D-014
# Mapped by name: the ULBS ids repeat across names (for example two ids are both "Curs").
ACTIVITY_TYPE_BY_NAME = {
    "Curs": ActivityType.COURSE,
    "Seminar": ActivityType.SEMINAR,
    "Laborator": ActivityType.LAB,
    "Proiect": ActivityType.LAB,
    "Practica": ActivityType.LAB,
    "L.Pr.": ActivityType.LAB,
    "Tutorat": ActivityType.SEMINAR,
    "Facultativ": ActivityType.COURSE,
    "C+S": ActivityType.COURSE,
    "Optional": ActivityType.COURSE,  # decided: blocks the room as an official course
}
# An entry with no activity type at all is stored as a Course and reported as a warning.
MISSING_TYPE_FALLBACK = ActivityType.COURSE
# When one row merges entries of several types, the first type in this order is kept.
TYPE_PRECEDENCE = (ActivityType.COURSE, ActivityType.LAB, ActivityType.SEMINAR)
DIDACTIC_ACTIVITY_NAME = "Didactic Activity"
MAX_LOST_SHARE = 0.10  # D-032
DIDACTIC_PRIORITY = Priority.COURSE  # 5: every planned activity (D-007, answer 6)
ONLINE_PATTERN = re.compile(r"online|meet\.google\.com|zoom\.us|https?://", re.IGNORECASE)
CLASSROOM_NAME_MAX = 50
GROUP_NAME_MAX = 50
PROFESSOR_MAX = 255
ACTIVITY_NAME_MAX = 255


class NotStored(Exception):
    """An entry that is left out on purpose: no room, or an online class."""


class Unparsed(Exception):
    """An entry that cannot be read. Reported with the reason."""


@dataclass(frozen=True)
class Block:
    """One contiguous time block of one ULBS entry, ready to be grouped."""

    item_id: int
    subject: str
    room_id: str
    room_name: str
    room_faculty: str | None
    day: int
    parity: Parity
    start: time
    end: time
    activity_type: ActivityType
    group_id: int | None  # None: the entry has no study group; the row is stored unlinked
    group_name: str
    professor: str | None
    type_missing: bool = False
    professor_id: str | None = None  # ULBS professorId as a lowercase UUID string; None when absent or unreadable


GroupKey = tuple[str, int, Parity, time, time]


def merge_contiguous(pairs: list[tuple[time, time]]) -> list[tuple[time, time]]:
    """Join slots that touch or overlap. A gap starts a new block (the gap is not covered)."""
    merged: list[tuple[time, time]] = []
    for start, end in sorted(pairs):
        if end <= start:
            raise Unparsed(f"time slot ends before it starts ({start}-{end})")
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def read_professor_id(raw: object) -> str | None:
    """The professorId as a lowercase UUID string, or None when it is missing or not a UUID."""
    if not isinstance(raw, str):
        return None
    try:
        return str(uuid.UUID(raw))
    except ValueError:
        return None


def parse_item(item: dict) -> list[Block]:
    """Read one ULBS entry. Raises NotStored or Unparsed; returns one Block per time block."""
    room_id = item.get("roomId")
    room_name = item.get("room") or ""
    if not room_id:
        raise NotStored("no room")
    if ONLINE_PATTERN.search(room_name):
        raise NotStored("online class")

    day = DAY_NUMBERS.get(item.get("day"))
    if day is None:
        raise Unparsed(f"unknown day {item.get('day')!r}")
    parity = PARITY_BY_API.get(item.get("parity"))
    if parity is None:
        raise Unparsed(f"unknown parity {item.get('parity')!r}")
    type_name = (item.get("activityType") or {}).get("name")
    type_missing = type_name is None
    if type_missing:
        activity_type = MISSING_TYPE_FALLBACK
    else:
        activity_type = ACTIVITY_TYPE_BY_NAME.get(type_name)
        if activity_type is None:
            raise Unparsed(f"unknown activity type {type_name!r}")

    slots = item.get("timeSlots") or []
    if not slots:
        raise Unparsed("no time slots")
    pairs: list[tuple[time, time]] = []
    for slot in slots:
        if not slot.get("startTime") or not slot.get("endTime"):
            raise Unparsed("time slot has no start or end time")
        try:
            pairs.append((time.fromisoformat(slot["startTime"]), time.fromisoformat(slot["endTime"])))
        except (TypeError, ValueError):
            raise Unparsed(f"time slot has an unreadable time: {slot.get('startTime')}-{slot.get('endTime')}") from None
    blocks = merge_contiguous(pairs)

    group = item.get("studyFormation") or {}
    group_id = group.get("id") if isinstance(group.get("id"), int) else None
    group_name = (group.get("name") or "")[:GROUP_NAME_MAX]
    professor = item.get("professor") or None
    professor_id = read_professor_id(item.get("professorId"))

    return [
        Block(
            item_id=item.get("id"),
            subject=item.get("subject") or "",
            room_id=room_id,
            room_name=room_name,
            room_faculty=item.get("roomFacultyId"),
            day=day,
            parity=parity,
            start=start,
            end=end,
            activity_type=activity_type,
            group_id=group_id,
            group_name=group_name,
            professor=professor,
            type_missing=type_missing,
            professor_id=professor_id,
        )
        for start, end in blocks
    ]


def group_blocks(blocks: list[Block]) -> dict[GroupKey, list[Block]]:
    """Every block with the same (room, day, parity, start, end) is one activity row."""
    groups: dict[GroupKey, list[Block]] = {}
    for block in blocks:
        key = (block.room_id, block.day, block.parity, block.start, block.end)
        groups.setdefault(key, []).append(block)
    return groups


def external_id_for(key: GroupKey) -> str:
    """A stable id for a group: the same slot gives the same id on every run (40 characters)."""
    room_id, day, parity, start, end = key
    raw = f"{room_id}|{day}|{parity.value}|{start.isoformat()}|{end.isoformat()}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def activity_values(members: list[Block]) -> dict:
    """The stored fields of one activity row, built from the entries it merges."""
    first = min(members, key=lambda b: (b.start, b.item_id or 0))
    with_group = [b for b in members if b.group_id is not None]
    types = {b.activity_type for b in members}
    professors = sorted({b.professor for b in members if b.professor})
    subjects = sorted({b.subject.strip() for b in members if b.subject.strip()})
    # One professor for the whole row, or none: a merged slot with two teachers (or one unknown) has no id.
    professor_ids = {b.professor_id for b in members}
    professor_id = professor_ids.pop() if len(professor_ids) == 1 else None
    # Every study group in the slot, by API id.
    groups = {b.group_id: b.group_name for b in with_group}
    return {
        "name": (" / ".join(subjects))[:ACTIVITY_NAME_MAX] or DIDACTIC_ACTIVITY_NAME,
        "type": next(t for t in TYPE_PRECEDENCE if t in types),
        "priority": DIDACTIC_PRIORITY,
        "room_id": first.room_id,
        "groups": groups,
        "day_of_week": first.day,
        "start_time": first.start,
        "end_time": first.end,
        "parity": first.parity,
        "professor_name": (" / ".join(professors))[:PROFESSOR_MAX] or None,
        "professor_id": professor_id,
    }


# --- ULBS rooms --------------------------------------------------------------------------

@dataclass(frozen=True)
class RoomInfo:
    name: str
    capacity: int | None
    owner: str | None  # the owning faculty code, or None for rooms with no owner


def rooms_from_pages(pages: list[list[dict]]) -> dict[str, RoomInfo]:
    rooms: dict[str, RoomInfo] = {}
    for page in pages:
        for raw in page:
            capacity = raw.get("capacity")
            rooms[raw["id"]] = RoomInfo(
                name=raw.get("name") or "",
                capacity=capacity if isinstance(capacity, int) and capacity > 0 else None,
                owner=raw.get("faculty"),
            )
    return rooms


async def fetch_rooms(client: httpx.AsyncClient, faculty_codes: list[str]) -> dict[str, RoomInfo]:
    """All rooms: the list without a faculty, plus each faculty's list. Any HTTP error aborts."""
    queries: list[dict] = [{}] + [{"faculty": code} for code in faculty_codes]
    pages: list[list[dict]] = []
    for query in queries:
        page, last = 1, 1
        while page <= last:
            response = await client.get(ROOMS_URL, params={**query, "page": page})
            response.raise_for_status()
            body = response.json()
            pages.append(body["data"])
            last = (body.get("pagination") or {}).get("last_page", 1)
            page += 1
    return rooms_from_pages(pages)


# --- Database writes ---------------------------------------------------------------------

@dataclass
class LoadContext:
    """What one run reuses across files: rooms from the API, faculty ids, and rows already upserted."""

    rooms: dict[str, RoomInfo]
    faculty_ids: dict[str, uuid.UUID]
    classroom_ids: dict[str, uuid.UUID] = field(default_factory=dict)
    group_ids: dict[int, uuid.UUID] = field(default_factory=dict)
    allowed: set[str] = field(default_factory=set)  # faculties confirmed to lose over 10%

    def forget_unsaved(self) -> None:
        """After a failed file the rollback removed the rows, so drop the cached ids."""
        self.classroom_ids.clear()
        self.group_ids.clear()


@dataclass
class LoadReport:
    files_loaded: list[str] = field(default_factory=list)
    entries: int = 0
    inserted: int = 0
    updated: int = 0
    unchanged: int = 0
    skipped_manual: int = 0
    cancelled: int = 0  # left the feed: kept, but no longer held
    replaced: int = 0  # another class took the slot: the old row is cancelled
    held: list[dict] = field(default_factory=list)  # faculty, lost, total: nothing was written
    completed: list[str] = field(default_factory=list)  # faculty codes saved
    review: list[dict] = field(default_factory=list)  # replaced classes that have moves
    missing_groups: list[str] = field(default_factory=list)  # groups left with no class
    skipped: list[tuple[str, object, str, str]] = field(default_factory=list)  # left out on purpose
    restored: int = 0  # back in the feed after being cancelled
    empty: list[str] = field(default_factory=list)  # faculty codes whose file had no class to store
    failed: list[str] = field(default_factory=list)  # faculty codes whose file was not loaded
    deduplicated: int = 0
    no_room: int = 0
    unparsed: list[tuple[str, object, str, str]] = field(default_factory=list)  # file, id, subject, reason
    warnings: list[tuple[str, object, str, str]] = field(default_factory=list)  # same shape; stored anyway
    errors: list[str] = field(default_factory=list)
    rooms_stored: int = 0
    rooms_unknown_capacity: int = 0
    rooms_missing_from_api: int = 0
    groups_stored: int = 0
    truncated_names: int = 0


def upsert_classroom(db: Session, ctx: LoadContext, room_id: str, fallback: Block,
                     report: LoadReport) -> uuid.UUID:
    if room_id in ctx.classroom_ids:
        return ctx.classroom_ids[room_id]

    info = ctx.rooms.get(room_id)
    if info is not None:
        name, capacity, owner = info.name, info.capacity, info.owner
    else:
        # Not in the rooms list: take the name and owner from the schedule entry, capacity unknown.
        name, capacity, owner = fallback.room_name, None, fallback.room_faculty
        report.rooms_missing_from_api += 1
    if len(name) > CLASSROOM_NAME_MAX:
        name = name[:CLASSROOM_NAME_MAX]
        report.truncated_names += 1
    faculty_id = ctx.faculty_ids.get(owner) if owner else None

    room = db.scalar(select(Classroom).where(Classroom.external_id == room_id))
    if room is None:
        room = Classroom(external_id=room_id, name=name, capacity=capacity, faculty_id=faculty_id)
        db.add(room)
    else:
        room.name = name
        room.capacity = capacity
        room.faculty_id = faculty_id
    db.flush()

    ctx.classroom_ids[room_id] = room.id
    report.rooms_stored += 1
    if capacity is None:
        report.rooms_unknown_capacity += 1
    return room.id


def upsert_group(db: Session, ctx: LoadContext, api_id: int, name: str, report: LoadReport) -> uuid.UUID:
    if api_id in ctx.group_ids:
        return ctx.group_ids[api_id]
    group = db.scalar(select(StudentGroup).where(StudentGroup.external_id == api_id))
    if group is None:
        group = StudentGroup(external_id=api_id, name=name)
        db.add(group)
    else:
        group.name = name
    db.flush()
    ctx.group_ids[api_id] = group.id
    report.groups_stored += 1
    return group.id


def groups_by_activity(db: Session, unit_id: uuid.UUID) -> dict[uuid.UUID, set[int]]:
    """The study groups (API ids) linked to each activity of the unit."""
    found: dict[uuid.UUID, set[int]] = {}
    for activity_id, api_id in db.execute(
        select(ActivityGroup.activity_id, StudentGroup.external_id)
        .join(StudentGroup, StudentGroup.id == ActivityGroup.group_id)
        .join(Activity, Activity.id == ActivityGroup.activity_id)
        .where(Activity.planning_time_unit_id == unit_id)
    ).all():
        if api_id is not None:  # a group the source does not know cannot match the feed
            found.setdefault(activity_id, set()).add(api_id)
    return found


def same_class(row: Activity, row_groups: set[int], values: dict) -> bool:
    """Same professor (by id or by name, so a new id alone changes nothing) and same groups.

    The row may also be linked to groups that only attend the class (D-039): they are not part
    of what the class is.
    """
    own = set(values["groups"])
    if not (own <= row_groups and row_groups - own <= values["may_attend"]):
        return False
    new_id = values["professor_id"]
    if new_id is not None and row.professor_id is not None and str(row.professor_id) == new_id:
        return True
    return row.professor_name == values["professor_name"]


def retired_id_for(slot_id: str, professor_name: str | None, groups: set[int]) -> str:
    """Where a replaced row is kept, so that the same class can be found when it returns."""
    raw = f"{slot_id}|{professor_name or ''}|{sorted(groups)}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def find_row(db: Session, unit_id: uuid.UUID, external_id: str) -> Activity | None:
    return db.scalar(
        select(Activity).where(
            Activity.planning_time_unit_id == unit_id,
            Activity.external_id == external_id,
        )
    )


def retire(db: Session, row: Activity, row_groups: set[int], faculty_code: str,
           report: LoadReport) -> None:
    """Free the slot for another class: cancel the row, keep it and its moves."""
    if row.status != Status.CANCELLED:
        row.status = Status.CANCELLED
        report.replaced += 1
        moves = db.scalars(
            select(ActivityException.original_date)
            .where(ActivityException.activity_id == row.id)
            .order_by(ActivityException.original_date)
        ).all()
        if moves:
            report.review.append({
                "faculty": faculty_code,
                "room": db.get_one(Classroom, row.classroom_id).name,
                "day": row.day_of_week,
                "start": row.start_time.strftime("%H:%M"),
                "professor": row.professor_name,
                "moves": [day.isoformat() for day in moves],
            })
    row.external_id = retired_id_for(str(row.external_id), row.professor_name, row_groups)
    db.flush()


def upsert_activity(db: Session, unit_id: uuid.UUID, external_id: str, values: dict,
                    classroom_id: uuid.UUID, report: LoadReport,
                    groups_of: dict[uuid.UUID, set[int]], faculty_code: str) -> Activity | None:
    """Insert or update the row. Returns it, or None when an admin edited it (left as it is)."""
    target = {
        "name": values["name"],
        "type": values["type"],
        "priority": values["priority"],
        "classroom_id": classroom_id,
        "day_of_week": values["day_of_week"],
        "start_time": values["start_time"],
        "end_time": values["end_time"],
        "parity": values["parity"],
        "professor_name": values["professor_name"],
        "professor_id": uuid.UUID(values["professor_id"]) if values["professor_id"] else None,
    }
    existing = find_row(db, unit_id, external_id)
    if existing is not None and existing.is_manually_modified:
        report.skipped_manual += 1
        return None
    if existing is not None and not same_class(existing, groups_of.get(existing.id, set()), values):
        retire(db, existing, groups_of.get(existing.id, set()), faculty_code, report)
        existing = None
    if existing is None:  # the class may be one that was replaced earlier and is back
        # A retired id holds the links the row had: with the attending groups, or without them.
        own = set(values["groups"])
        back = None
        for linked in (own | set(values["attending"]), own):
            retired = retired_id_for(external_id, values["professor_name"], linked)
            back = back or find_row(db, unit_id, retired)
        if back is not None and not back.is_manually_modified:
            back.external_id = external_id
            db.flush()
            existing = back
    if existing is None:
        activity = Activity(
            planning_time_unit_id=unit_id,
            external_id=external_id,
            specific_date=None,
            is_manually_modified=False,
            status=Status.APPROVED,
            user_id=None,
            **target,
        )
        db.add(activity)
        db.flush()  # the id is needed to link the groups
        report.inserted += 1
        return activity
    changed = False
    if existing.status == Status.CANCELLED:  # only this loader cancels an imported weekly row
        existing.status = Status.APPROVED
        report.restored += 1
    for name, value in target.items():
        if getattr(existing, name) != value:
            setattr(existing, name, value)
            changed = True
    if changed:
        report.updated += 1
    else:
        report.unchanged += 1
    return existing


def sync_activity_groups(db: Session, activity_id: uuid.UUID, group_ids: list[uuid.UUID]) -> None:
    """Make the activity's group links exactly these groups (replaces the old links)."""
    db.execute(delete(ActivityGroup).where(ActivityGroup.activity_id == activity_id))
    for group_id in sorted(set(group_ids), key=str):
        db.add(ActivityGroup(activity_id=activity_id, group_id=group_id))
    db.flush()


def live_rows(db: Session, unit_id: uuid.UUID) -> list[Activity]:
    """The imported weekly rows of the unit that are on and that no admin edited."""
    return list(db.scalars(
        select(Activity).where(
            Activity.planning_time_unit_id == unit_id,
            Activity.external_id.is_not(None),
            Activity.specific_date.is_(None),
            Activity.is_manually_modified.is_(False),
            Activity.status != Status.CANCELLED,
        )
    ).all())


def linked_group_names(db: Session, unit_id: uuid.UUID) -> set[str]:
    return set(db.scalars(
        select(StudentGroup.name)
        .join(ActivityGroup, ActivityGroup.group_id == StudentGroup.id)
        .join(Activity, Activity.id == ActivityGroup.activity_id)
        .where(Activity.planning_time_unit_id == unit_id, Activity.status != Status.CANCELLED)
    ).all())


def cancel_stale(db: Session, unit_id: uuid.UUID, seen: set[str], report: LoadReport) -> None:
    """Cancel the ETL rows of this planning unit that are no longer in the feed (D-032).

    Nothing is deleted. Admin-edited rows and one-off rows are left as they are.
    """
    for row in live_rows(db, unit_id):
        if row.external_id in seen:
            continue
        row.status = Status.CANCELLED
        report.cancelled += 1
    db.flush()


class Attendance:
    """What ULBS's timetables of the file's groups and subgroups say (D-039).

    A file without them (a faculty with no groups) adds nothing: links come from the entries.
    """

    def __init__(self, envelope: dict, blocks: list[Block]) -> None:
        self.names = {b.group_id: b.group_name for b in blocks if b.group_id is not None}
        self.known = "formation_classes" in envelope
        self.lists = {
            int(group): set(entries)
            for group, entries in envelope.get("formation_classes", {}).items()
            if int(group) in self.names
        }
        self.failed = {g for g in envelope.get("formation_failed", []) if g in self.names}
        self.parents: dict[int, int] = {
            formation["id"]: formation["parentId"]
            for formation in study_formations(envelope["schedule"])
            if isinstance(formation.get("parentId"), int)
        }

    def _is_below(self, formation: int | None, group: int) -> bool:
        """Whether `formation` is a subgroup of `group`, however deep."""
        seen: set[int] = set()
        while formation in self.parents and formation not in seen:
            seen.add(formation)
            formation = self.parents[formation]
            if formation == group:
                return True
        return False

    def add_to(self, values: dict, members: list[Block], linked: set[int]) -> None:
        """Add to `values` the groups that attend the row without owning one of its entries."""
        own = set(values["groups"])
        # ULBS's list of a group also holds its subgroups' classes: those are not for all of it.
        attending = {
            g
            for g, listed in self.lists.items()
            if any(b.item_id in listed and not self._is_below(b.group_id, g) for b in members)
        }
        attending |= self.failed & linked  # not read this time: keep what it had
        values["attending"] = {g: self.names[g] for g in attending - own}
        # A stored link that is not the row's own is accepted if that group could only be
        # attending: one that was asked about, or one that is gone from the feed.
        gone = {g for g in linked if g not in self.names}
        values["may_attend"] = set(self.lists) | self.failed | gone if self.known else set()


def load_envelope(db: Session, envelope: dict, ctx: LoadContext, report: LoadReport, source: str) -> None:
    """Load one schedule file. Raises if the file does not match the database; the caller rolls back."""
    faculty_code = envelope["faculty_code"]
    unit_info = envelope["planning_time_unit"]
    unit = db.get(PlanningTimeUnit, uuid.UUID(unit_info["db_id"]))
    if unit is None:
        raise ValueError("planning unit is not in the database; run the sync step first")
    if unit.faculty_id != ctx.faculty_ids.get(faculty_code):
        raise ValueError(f"planning unit belongs to another faculty than {faculty_code!r}")
    if not unit.is_current:
        raise ValueError("planning unit is not current; run the sync step first")

    blocks: list[Block] = []
    for day_items in envelope["schedule"]["data"].values():
        for item in day_items:
            report.entries += 1
            try:
                parsed = parse_item(item)
                blocks.extend(parsed)
                if parsed and parsed[0].type_missing:
                    report.warnings.append((source, item.get("id"), item.get("subject") or "",
                                            "activity type missing: stored as Course"))
            except NotStored as exc:
                report.no_room += 1
                report.skipped.append((source, item.get("id"), item.get("subject") or "", str(exc)))
            except Unparsed as exc:
                report.unparsed.append((source, item.get("id"), item.get("subject") or "", str(exc)))
            except Exception as exc:  # a shape nobody expected loses one entry, not the faculty
                report.unparsed.append((source, item.get("id"), item.get("subject") or "",
                                        f"unreadable entry: {type(exc).__name__}"))

    groups = group_blocks(blocks)
    report.deduplicated += len(blocks) - len(groups)

    stored = {external_id_for(key): activity_values(members) for key, members in groups.items()}
    groups_of = groups_by_activity(db, unit.id)
    live = live_rows(db, unit.id)
    attendance = Attendance(envelope, blocks)
    id_of: dict[str, uuid.UUID] = {
        external_id: activity_id
        for activity_id, external_id in db.execute(
            select(Activity.id, Activity.external_id).where(Activity.planning_time_unit_id == unit.id)
        ).all()
    }
    for key, members in groups.items():
        external_id = external_id_for(key)
        linked_now = groups_of.get(id_of.get(external_id), set())
        attendance.add_to(stored[external_id], members, linked_now)
    for group_id in sorted(attendance.failed):
        report.warnings.append((source, group_id, attendance.names[group_id],
                                "group timetable not read: its earlier classes are kept"))
    lost = sum(
        1 for row in live
        if row.external_id not in stored
        or not same_class(row, groups_of.get(row.id, set()), stored[row.external_id])
    )
    if groups and lost > len(live) * MAX_LOST_SHARE and faculty_code not in ctx.allowed:
        report.held.append({"faculty": faculty_code, "lost": lost, "total": len(live)})
        return  # nothing has been written for this faculty
    names_before = linked_group_names(db, unit.id)

    seen: set[str] = set()
    for key, members in groups.items():
        external_id = external_id_for(key)
        seen.add(external_id)
        values = stored[external_id]
        try:
            with db.begin_nested():
                classroom_id = upsert_classroom(db, ctx, values["room_id"], members[0], report)
                activity = upsert_activity(db, unit.id, external_id, values, classroom_id,
                                           report, groups_of, faculty_code)
                links = {**values["groups"], **values["attending"]}
                if activity is not None:
                    group_ids = [
                        upsert_group(db, ctx, api_id, name, report)
                        for api_id, name in sorted(links.items())
                    ]
                    if groups_of.get(activity.id, set()) != set(links):
                        sync_activity_groups(db, activity.id, group_ids)
                else:  # admin-edited, so not written: say who does not see it
                    missing = set(values["attending"]) - groups_of.get(id_of[external_id], set())
                    if missing:
                        names = ", ".join(sorted(values["attending"][g] for g in missing))
                        report.warnings.append((source, members[0].item_id, values["name"],
                                                f"admin-edited class: not added for {names}"))
        except Exception as exc:  # one bad row must not stop the file
            report.unparsed.append((source, members[0].item_id, members[0].subject,
                                    f"database error: {describe_db_error(exc)}"))

    if groups:
        cancel_stale(db, unit.id, seen, report)
        report.missing_groups += sorted(names_before - linked_group_names(db, unit.id))
    else:  # an empty or unreadable feed must not cancel a whole faculty's timetable
        report.empty.append(faculty_code)
    db.commit()
    report.files_loaded.append(source)
    if groups:
        report.completed.append(faculty_code)


# --- Run ---------------------------------------------------------------------------------

def read_envelopes(schedules_dir: Path, faculty_code: str | None, report: LoadReport) -> list[tuple[str, dict]]:
    envelopes: list[tuple[str, dict]] = []
    for path in sorted(schedules_dir.glob("*.json")):
        try:
            envelope = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            report.errors.append(f"{path.name}: cannot read ({type(exc).__name__}: {exc})")
            report.failed.append(path.name)
            continue
        if faculty_code is not None and envelope.get("faculty_code") != faculty_code:
            continue
        envelopes.append((path.name, envelope))
    return envelopes


async def load_all(faculty_code: str | None, schedules_dir: Path, allowed: Collection[str] = (),
                   done: Callable[[str], None] | None = None) -> LoadReport:
    """`allowed`: faculties that may lose over 10%. `done` is told each faculty as it is saved."""
    report = LoadReport()
    envelopes = read_envelopes(schedules_dir, faculty_code, report)
    if not envelopes:
        return report

    with SessionLocal() as db:
        faculties = db.execute(select(Faculty.id, Faculty.code)).all()
    faculty_ids = {code: fid for fid, code in faculties}

    # Rooms are fetched once, before any write: without them capacities would be wrong.
    async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
        rooms = await fetch_rooms(client, sorted(faculty_ids))

    ctx = LoadContext(rooms=rooms, faculty_ids=faculty_ids, allowed=set(allowed))
    with SessionLocal() as db:
        for source, envelope in envelopes:
            saved = len(report.completed)
            try:
                load_envelope(db, envelope, ctx, report, source)
                if done is not None:
                    for code in report.completed[saved:]:
                        done(code)
            except Exception as exc:
                db.rollback()
                ctx.forget_unsaved()
                report.failed.append(str(envelope.get("faculty_code")))
                if isinstance(exc, SQLAlchemyError):
                    report.errors.append(f"{source}: database error: {describe_db_error(exc)}")
                else:
                    report.errors.append(f"{source}: {type(exc).__name__}: {exc}")
    return report


async def load_fresh(
    faculty_code: str | None = None, allowed: Collection[str] = (),
    done: Callable[[str], None] | None = None,
    step: Callable[[str], None] | None = None,
) -> tuple[list[DownloadResult], LoadReport]:
    """Download the current schedules into a temporary folder and load exactly those files.

    An older file would put an earlier timetable back, so none is read from disk.
    """
    with tempfile.TemporaryDirectory() as folder:
        if step is not None:
            step("schedules")
        downloads = await download_schedules(faculty_code, Path(folder))
        if not downloads:
            return downloads, LoadReport()
        if step is not None:
            step("timetable")
        return downloads, await load_all(faculty_code, Path(folder), allowed, done)


async def run_fresh(
    faculty_code: str | None, allowed: Collection[str] = (),
    done: Callable[[str], None] | None = None,
    step: Callable[[str], None] | None = None,
) -> tuple[list[DownloadResult], LoadReport]:
    """load_fresh for the command line: print what was downloaded and what was loaded."""
    downloads, report = await load_fresh(faculty_code, allowed, done, step)
    if not downloads:
        print(f"No current planning unit found{' for ' + faculty_code if faculty_code else ''}. "
              "Run the sync step first.")
        return downloads, report
    print()
    print(format_download_summary(downloads))
    print()
    print(format_report(report))
    return downloads, report


def format_report(report: LoadReport) -> str:
    lines = [
        f"files loaded: {len(report.files_loaded)}   errors: {len(report.errors)}",
        f"entries read: {report.entries}",
        f"activities: inserted {report.inserted}, updated {report.updated}, unchanged {report.unchanged}, "
        f"skipped (admin-edited) {report.skipped_manual}, cancelled {report.cancelled}, "
        f"restored {report.restored}, replaced {report.replaced}",
        f"deduplicated (entries merged into existing rows): {report.deduplicated}",
        f"not stored, no room or online: {report.no_room}",
        f"classrooms stored: {report.rooms_stored} (unknown capacity: {report.rooms_unknown_capacity}, "
        f"not in the rooms list: {report.rooms_missing_from_api})",
        f"student groups stored: {report.groups_stored}",
        f"names truncated to fit: {report.truncated_names}",
    ]
    for item in report.held:
        lines.append(f"HELD {item['faculty']}: {item['lost']} of {item['total']} classes would be "
                     f"cancelled or replaced; nothing changed. To apply: --allow-cancel {item['faculty']}")
    for item in report.review:
        lines.append(f"check the move: {item['faculty']} {item['room']} day {item['day']} "
                     f"{item['start']}, moved from {', '.join(item['moves'])}")
    for name in report.missing_groups:
        lines.append(f"group with no class left: {name}")
    if report.skipped:
        lines.append("")
        lines.append(f"not stored: {len(report.skipped)}")
        lines.extend(f"  {source} | id {item_id} | {subject} | {reason}"
                     for source, item_id, subject, reason in report.skipped)
    if report.errors:
        lines.append("")
        lines.append("file errors:")
        lines.extend(f"  {error}" for error in report.errors)
    if report.warnings:
        lines.append("")
        lines.append(f"warnings (stored, please check): {len(report.warnings)}")
        for source, item_id, subject, reason in report.warnings:
            lines.append(f"  {source} | id {item_id} | {subject} | {reason}")
    if report.unparsed:
        lines.append("")
        lines.append(f"unparsed entries: {len(report.unparsed)}")
        for source, item_id, subject, reason in report.unparsed:
            lines.append(f"  {source} | id {item_id} | {subject} | {reason}")
    return "\n".join(lines)


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Download the schedules and load them into PostgreSQL")
    parser.add_argument("--faculty", help="only this faculty, e.g. ing")
    return parser.parse_args(argv)


async def _main(argv: list[str] | None = None) -> None:
    args = _parse_args(argv)
    await run_fresh(args.faculty)


if __name__ == "__main__":
    from etl.schedule import cli  # here: the cli imports this module

    sys.exit(cli.main(["--step", "load", *sys.argv[1:]]))
