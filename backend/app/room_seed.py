"""Seeds the admin-managed attributes of rooms (projector, boards, access and equipment notes).

Two sources, both fill-only: a value that already exists is never changed (a difference is only
reported).

- The field inventory (`scripts/rooms_inventory.json`): rooms whose data was collected on site. They
  are matched by room name and faculty, filled where empty, and marked field-verified.
- Random specifications for other rooms: some rooms of every faculty, picked and filled at random
  from a seed. They are not marked verified, so the app shows them as estimated data. Capacity is
  never invented or changed.

The functions here never commit; `scripts/seed_room_attributes.py` decides (dry run by default).
"""

import json
import random
import uuid
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import BoardType, Classroom, Faculty

DEFAULT_INVENTORY = Path(__file__).resolve().parent.parent / "scripts" / "rooms_inventory.json"

# The notes are free text written by an admin (D-012), so they are Romanian, as the university's.
ACCESS_TEXT = {"always_open": "Mereu deschisă", "porter_key": "Cheia la portar"}

BOARD_ORDER = list(BoardType)
INVENTORY_KEYS = {
    "code",
    "faculty",
    "capacity",
    "workstations",
    "has_projector",
    "boards",
    "access_type",
}

# Random boards with their weights (each list is in the canonical order of BoardType).
RANDOM_BOARDS: list[tuple[list[BoardType], int]] = [
    ([BoardType.WHITEBOARD], 3),
    ([BoardType.BLACKBOARD], 2),
    ([BoardType.WHITEBOARD, BoardType.SMARTBOARD], 2),
    ([BoardType.WHITEBOARD, BoardType.BLACKBOARD], 1),
    ([BoardType.SMARTBOARD], 1),
    ([BoardType.NONE], 1),
]
PROJECTOR_SHARE = 0.7
OPEN_SHARE = 0.4
PCS_SHARE = 0.4
PCS_MIN_SEATS = 8
PCS_MAX = 30


@dataclass
class Change:
    """What the seeder would do to one room. `room` is None when an inventory entry is skipped."""

    label: str
    room: Classroom | None = None
    fills: dict[str, Any] = field(default_factory=dict)  # field -> new value (it was empty)
    kept: dict[str, tuple[Any, Any]] = field(default_factory=dict)  # field -> (existing, wanted)
    verify: bool = False
    skipped: str | None = None

    @property
    def changes_something(self) -> bool:
        return bool(self.fills) or (
            self.verify and self.room is not None and not self.room.is_field_verified
        )


def load_inventory(path: Path) -> list[dict]:
    """The inventory file as a list of entries. Raises ValueError for a malformed one."""
    items = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(items, list):
        raise ValueError("the inventory must be a list of rooms")
    for item in items:
        if not isinstance(item, dict) or not set(item) >= INVENTORY_KEYS:
            raise ValueError(f"inventory entry without all of {sorted(INVENTORY_KEYS)}: {item!r}")
        for board in item["boards"]:
            BoardType(board)  # ValueError for an unknown kind
        if item["access_type"] is not None and item["access_type"] not in ACCESS_TEXT:
            raise ValueError(f"unknown access_type {item['access_type']!r} for {item['code']}")
    return items


def fill_empty(room: Classroom, wanted: dict[str, Any]) -> tuple[dict, dict]:
    """Splits `wanted` into what fills an empty field and what differs from an existing value."""
    fills: dict[str, Any] = {}
    kept: dict[str, tuple[Any, Any]] = {}
    for name, value in wanted.items():
        current = getattr(room, name)
        if current is None:
            fills[name] = value
        elif current != value:
            kept[name] = (current, value)
    return fills, kept


def inventory_changes(db: Session, inventory: list[dict]) -> list[Change]:
    """One Change per inventory entry, matched by room name (and checked against the faculty)."""
    rows = db.execute(
        select(Classroom, Faculty.name)
        .outerjoin(Faculty, Faculty.id == Classroom.faculty_id)
        .where(Classroom.name.in_([item["code"] for item in inventory]))
    ).all()
    by_name: dict[str, list[tuple[Classroom, str | None]]] = defaultdict(list)
    for room, faculty_name in rows:
        by_name[room.name].append((room, faculty_name))

    changes = []
    for item in inventory:
        code = item["code"]
        matches = by_name.get(code, [])
        if not matches:
            changes.append(Change(code, skipped="not found in the database"))
            continue
        if len(matches) > 1:
            changes.append(Change(code, skipped="more than one room has this name"))
            continue
        room, room_faculty = matches[0]
        if room_faculty != item["faculty"]:
            changes.append(
                Change(
                    code,
                    skipped=f"faculty differs: the room is in {room_faculty!r}, "
                    f"the inventory says {item['faculty']!r}",
                )
            )
            continue
        wanted: dict[str, Any] = {
            "capacity": item["capacity"],
            "has_projector": item["has_projector"],
            "board_types": [BoardType(board) for board in item["boards"]] or None,
        }
        if item["access_type"]:
            wanted["access_notes"] = ACCESS_TEXT[item["access_type"]]
        if item["workstations"] > 0:
            wanted["equipment_notes"] = f"{item['workstations']} PC-uri"
        wanted = {name: value for name, value in wanted.items() if value is not None}
        fills, kept = fill_empty(room, wanted)
        changes.append(Change(code, room, fills, kept, verify=True))
    return changes


def random_candidates(db: Session, inventory_codes: set[str]) -> list[Classroom]:
    """Rooms the random seeding may pick: a faculty's, not inventoried, not field-verified."""
    stmt = select(Classroom).where(
        Classroom.faculty_id.is_not(None),
        Classroom.is_field_verified.is_(False),
        Classroom.name.not_in(inventory_codes),
    )
    return list(db.scalars(stmt).all())


def pick_rooms(candidates: list[Classroom], count: int, seed: int) -> list[Classroom]:
    """`count` rooms, spread evenly over the faculties (one room of each in turn), at random.
    The same candidates and seed always give the same rooms."""
    rng = random.Random(f"{seed}")
    groups: dict[uuid.UUID | None, list[Classroom]] = defaultdict(list)
    for room in sorted(candidates, key=lambda r: (r.name, str(r.id))):
        groups[room.faculty_id].append(room)
    order = sorted(groups, key=str)
    rng.shuffle(order)
    for faculty_id in order:
        rng.shuffle(groups[faculty_id])
    picked: list[Classroom] = []
    while len(picked) < count and any(groups[faculty_id] for faculty_id in order):
        for faculty_id in order:
            if len(picked) == count:
                break
            if groups[faculty_id]:
                picked.append(groups[faculty_id].pop())
    return picked


def random_specs(room: Classroom, seed: int) -> dict[str, Any]:
    """Random attributes for one room, the same for the same room and seed. Never the capacity."""
    rng = random.Random(f"{seed}/{room.id}")
    boards = rng.choices([kinds for kinds, _ in RANDOM_BOARDS], [w for _, w in RANDOM_BOARDS])[0]
    specs: dict[str, Any] = {
        "has_projector": rng.random() < PROJECTOR_SHARE,
        "board_types": list(boards),
        "access_notes": ACCESS_TEXT["always_open" if rng.random() < OPEN_SHARE else "porter_key"],
    }
    # A PC count only where the seats are known: it cannot be larger than the room.
    if room.capacity is not None and room.capacity >= PCS_MIN_SEATS and rng.random() < PCS_SHARE:
        specs["equipment_notes"] = (
            f"{rng.randint(PCS_MIN_SEATS, min(room.capacity, PCS_MAX))} PC-uri"
        )
    return specs


def random_changes(rooms: list[Classroom], seed: int) -> list[Change]:
    changes = []
    for room in rooms:
        fills, kept = fill_empty(room, random_specs(room, seed))
        changes.append(Change(room.name, room, fills, kept))
    return changes


def apply_changes(changes: list[Change]) -> None:
    """Writes the fills (only into fields that were empty) and the verified flag. No commit."""
    for change in changes:
        if change.room is None:
            continue
        for name, value in change.fills.items():
            setattr(change.room, name, value)
        if change.verify:
            change.room.is_field_verified = True


def _describe(change: Change) -> str:
    if change.skipped:
        return f"  SKIPPED {change.label}: {change.skipped}"
    parts = [f"{name}={_show(value)}" for name, value in change.fills.items()]
    text = f"  {change.label}: " + (", ".join(parts) if parts else "nothing to fill")
    if change.verify and change.room is not None and not change.room.is_field_verified:
        text += " (marked verified)"
    for name, (existing, wanted) in change.kept.items():
        text += f"\n      kept {name}={_show(existing)} (the inventory says {_show(wanted)})"
    return text


def _show(value: Any) -> str:
    if isinstance(value, list):
        return (
            "["
            + ", ".join(item.value if isinstance(item, BoardType) else str(item) for item in value)
            + "]"
        )
    return repr(value)


def run(
    db: Session,
    inventory: list[dict],
    count: int,
    seed: int,
    apply: bool,
    limit_to: set[uuid.UUID] | None = None,
) -> str:
    """Plans (and, with `apply`, writes) the inventory and `count` random rooms. Returns the report.
    `limit_to` narrows the random candidates to these room ids (for tests)."""
    inventory_changes_ = inventory_changes(db, inventory)
    candidates = random_candidates(db, {item["code"] for item in inventory})
    if limit_to is not None:
        candidates = [room for room in candidates if room.id in limit_to]
    random_ = random_changes(pick_rooms(candidates, count, seed), seed)

    lines = [f"Field inventory ({len(inventory_changes_)} rooms):"]
    lines += [_describe(change) for change in inventory_changes_]
    lines.append(f"Random rooms ({len(random_)} picked, seed {seed}):")
    lines += [_describe(change) for change in random_]

    everything = inventory_changes_ + random_
    to_change = sum(change.changes_something for change in everything)
    skipped = sum(change.skipped is not None for change in everything)
    if apply:
        apply_changes(everything)
    verb = "Applied" if apply else "DRY RUN, nothing written (add --apply to write)"
    if to_change == 0:
        lines.append(f"{verb}: nothing to change.")
    else:
        lines.append(f"{verb}: {to_change} rooms changed, {skipped} inventory entries skipped.")
    return "\n".join(lines)
