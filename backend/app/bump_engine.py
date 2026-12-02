"""Dry run of the priority bump (D-037): what has to move so a new activity can take a slot.

Pure logic on a Snapshot (bump_snapshot builds it); nothing is read or written here.

1. The target room: anything there of equal or higher priority blocks, and so does anything lower
   that starts in less than 2 hours. A professor's own classes do not count against their class
   move (self-overlap). The new activity's groups and professor must be free elsewhere.
2. Each bumped item, highest priority first:
   a. the same time: a free room of its faculty, a lower-priority room of its faculty, a free
      room elsewhere, a lower-priority room elsewhere (backtracking when the chain fails);
   b. else the nearest free slot on the same day or the next;
   c. else a student booking is cancelled, and anything else makes the plan unresolvable.
An item keeps its length and moves at most once. Placements made earlier in a chain are not
revisited when a later sibling fails.
"""

import uuid
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from datetime import date, datetime, time, timedelta

from app.models import AcademicPeriodType, Priority
from app.planning import EXAM_DAY_END, EXAM_DAY_START, LOCAL_TZ, MODULES

CUTOFF_SECONDS = 2 * 60 * 60

CUTOFF = "2h cutoff"
OUTRANKED = "occupied by equal or higher priority"
BUSY = "professor or group busy"
UNRESOLVABLE = "unresolvable EXAM/FACULTY_EVENT/STUDENT_ORG"


@dataclass(frozen=True)
class Room:
    """A room that can be a replacement: bookable, with a known capacity (D-036)."""

    id: uuid.UUID
    name: str
    faculty_id: uuid.UUID | None  # None = campus, its own "faculty" for the search order
    capacity: int
    has_projector: bool
    boards: frozenset[str] = frozenset()  # board kinds ('none' is no board); empty = unknown


@dataclass(frozen=True)
class Slot:
    room_id: uuid.UUID
    day: date
    start: time
    end: time


@dataclass(frozen=True)
class Item:
    """Something that holds a room on a date: an approved booking or an activity occurrence.
    Pending bookings use the same shape."""

    kind: str  # "activity" or "booking"
    id: uuid.UUID
    priority: int
    day: date
    start: time
    end: time
    room_id: uuid.UUID
    faculty_id: uuid.UUID | None  # of its room
    seats: int | None = None  # required in a replacement; None = no minimum
    projector: bool = False
    professor_id: uuid.UUID | None = None
    group_ids: frozenset[uuid.UUID] = frozenset()
    exam_days: frozenset[date] = frozenset()  # exams: the days in every group's exam session
    boards: frozenset[str] = frozenset()  # board kinds the replacement must all have

    @property
    def key(self) -> tuple[str, uuid.UUID, date]:
        return self.kind, self.id, self.day

    @property
    def slot(self) -> Slot:
        return Slot(self.room_id, self.day, self.start, self.end)


@dataclass(frozen=True)
class Placement:
    """The new or moved activity. `vacates` is the (activity id, date) it moves away from."""

    priority: int
    day: date
    start: time
    end: time
    room_id: uuid.UUID
    professor_id: uuid.UUID | None = None
    group_ids: frozenset[uuid.UUID] = frozenset()
    vacates: tuple[uuid.UUID, date] | None = None
    booking_id: uuid.UUID | None = None  # the pending request being approved


@dataclass(frozen=True)
class Snapshot:
    """What the search needs for the placement's day and the next one."""

    rooms: list[Room]
    items: list[Item]
    pending: list[Item]
    # (faculty id, day) -> period type; a missing pair is TEACHING.
    calendar: dict[tuple[uuid.UUID | None, date], AcademicPeriodType]


@dataclass(frozen=True)
class PlannedMove:
    item: Item
    new: Slot

    @property
    def old(self) -> Slot:
        return self.item.slot


@dataclass(frozen=True)
class PlannedCancellation:
    item: Item


@dataclass(frozen=True)
class BumpPlan:
    resolvable: bool
    blocking_reason: str | None = None
    moves: list[PlannedMove] = field(default_factory=list)
    cancellations: list[PlannedCancellation] = field(default_factory=list)
    # Pending bookings the commit rejects. The initiator is not shown these.
    pending_rejections: list[Item] = field(default_factory=list)


@dataclass(frozen=True)
class _State:
    """One point of the search. Immutable, so backtracking is keeping the older one."""

    displaced: frozenset[tuple[str, uuid.UUID, date]]
    moves: tuple[PlannedMove, ...] = ()
    cancellations: tuple[PlannedCancellation, ...] = ()


@dataclass(frozen=True)
class _Hold:
    """A room taken during the search. item is None when it can no longer be bumped (the new
    activity itself, or an item already moved)."""

    slot: Slot
    item: Item | None
    professor_id: uuid.UUID | None
    group_ids: frozenset[uuid.UUID]


def _minutes(value: time) -> int:
    return value.hour * 60 + value.minute


def _clock(minutes: int) -> time:
    return time(minutes // 60, minutes % 60)


def _overlaps(start: time, end: time, other_start: time, other_end: time) -> bool:
    return start < other_end and other_start < end


def _shares_people(item: Item, hold: _Hold) -> bool:
    same_professor = item.professor_id is not None and item.professor_id == hold.professor_id
    return same_professor or bool(item.group_ids & hold.group_ids)


class _Search:
    def __init__(self, snapshot: Snapshot, placement: Placement, now: datetime) -> None:
        self.snapshot = snapshot
        self.placement = placement
        self.now = now
        self.rooms = sorted(snapshot.rooms, key=lambda r: (r.capacity, r.name, str(r.id)))
        self.by_day: dict[date, list[Item]] = defaultdict(list)
        for item in snapshot.items:
            self.by_day[item.day].append(item)

    # --- the new activity ------------------------------------------------------------------

    def run(self) -> BumpPlan:
        new = self.placement
        on_day = self.by_day[new.day]
        overlapping = [i for i in on_day if _overlaps(new.start, new.end, i.start, i.end)]
        displaced = [i for i in overlapping if i.room_id == new.room_id and not self._own_class(i)]
        if any(i.priority >= new.priority for i in displaced):
            return BumpPlan(False, OUTRANKED)
        if any(self._too_soon(i.day, i.start) for i in displaced):
            return BumpPlan(False, CUTOFF)
        keys = {i.key for i in displaced}
        for other in overlapping:
            if other.key in keys:
                continue
            same_professor = (
                new.professor_id is not None
                and other.professor_id == new.professor_id
                # Self-overlap: a class move may sit beside the professor's other classes.
                and not (new.priority == Priority.COURSE and other.priority == Priority.COURSE)
            )
            if same_professor or new.group_ids & other.group_ids:
                return BumpPlan(False, BUSY)

        state = self._place_all(displaced, _State(frozenset(keys)))
        if state is None:
            return BumpPlan(False, UNRESOLVABLE)
        taken = [Slot(new.room_id, new.day, new.start, new.end)]
        taken += [move.new for move in state.moves]
        return BumpPlan(
            True,
            None,
            list(state.moves),
            list(state.cancellations),
            [
                p
                for p in self.snapshot.pending
                if p.id != new.booking_id
                and any(
                    p.room_id == s.room_id
                    and p.day == s.day
                    and _overlaps(p.start, p.end, s.start, s.end)
                    for s in taken
                )
            ],
        )

    def _own_class(self, item: Item) -> bool:
        new = self.placement
        return (
            new.priority == Priority.COURSE
            and new.professor_id is not None
            and item.priority == Priority.COURSE
            and item.professor_id == new.professor_id
        )

    # --- the bumped items ------------------------------------------------------------------

    def _place_all(self, items: Iterable[Item], state: _State) -> _State | None:
        """The items are already marked displaced; give each a replacement, or None."""
        for item in sorted(items, key=lambda i: (-i.priority, i.start, str(i.id))):
            placed = self._place(item, state)
            if placed is None:
                return None
            state = placed
        return state

    def _place(self, item: Item, state: _State) -> _State | None:
        result = self._same_time(item, state)
        if result is not None:
            return result
        slot = self._nearest(item, state)
        if slot is not None:
            return replace(state, moves=(*state.moves, PlannedMove(item, slot)))
        if item.priority == Priority.STUDENT:
            return replace(state, cancellations=(*state.cancellations, PlannedCancellation(item)))
        return None

    def _same_time(self, item: Item, state: _State) -> _State | None:
        holds = self._holds(state, item.day)
        if not self._people_free(item, holds, item.start, item.end):
            return None
        by_room = self._by_room(holds)
        # same faculty free, same faculty lower, other free, other lower
        tiers: list[list[tuple[Room, list[Item]]]] = [[], [], [], []]
        for room in self._fitting(item):
            if not self._keeps_time(item, room):
                continue
            there = [
                h
                for h in by_room.get(room.id, [])
                if _overlaps(item.start, item.end, h.slot.start, h.slot.end)
            ]
            other = 0 if room.faculty_id == item.faculty_id else 2
            if not there:
                tiers[other].append((room, []))
                continue
            lower = [
                h.item
                for h in there
                if h.item is not None
                and h.item.priority < item.priority
                and not self._too_soon(h.item.day, h.item.start)
            ]
            if len(lower) == len(there):
                tiers[other + 1].append((room, lower))

        for tier in tiers:
            for room, occupants in tier:
                move = PlannedMove(item, Slot(room.id, item.day, item.start, item.end))
                attempt = replace(
                    state,
                    displaced=state.displaced | {o.key for o in occupants},
                    moves=(*state.moves, move),
                )
                result = self._place_all(occupants, attempt)
                if result is not None:
                    return result
        return None

    def _nearest(self, item: Item, state: _State) -> Slot | None:
        """The free slot closest in time on the item's day or the next. Ties: its own room, its
        faculty, the smallest room, the earlier start."""
        original = datetime.combine(item.day, item.start)
        best: tuple | None = None
        found: Slot | None = None
        for day in (item.day, item.day + timedelta(days=1)):
            # Only bookings are moved onto a weekend.
            if item.priority == Priority.EXAM and day.isoweekday() >= 6:
                continue
            holds = self._holds(state, day)
            by_room = self._by_room(holds)
            for room in self._fitting(item):
                for start, end in self._slots(item, room, day):
                    if day == item.day and start == item.start:
                        continue  # the same time was already tried
                    if self._too_soon(day, start):
                        continue
                    rank = (
                        abs(datetime.combine(day, start) - original),
                        room.id != item.room_id,
                        room.faculty_id != item.faculty_id,
                        room.capacity,
                        room.name,
                        day,
                        start,
                    )
                    if best is not None and rank >= best:
                        continue
                    if any(
                        _overlaps(start, end, h.slot.start, h.slot.end)
                        for h in by_room.get(room.id, [])
                    ) or not self._people_free(item, holds, start, end):
                        continue
                    best, found = rank, Slot(room.id, day, start, end)
        return found

    # --- what is taken, what is allowed ----------------------------------------------------

    def _holds(self, state: _State, day: date) -> list[_Hold]:
        holds = [
            _Hold(i.slot, i, i.professor_id, i.group_ids)
            for i in self.by_day.get(day, [])
            if i.key not in state.displaced
        ]
        holds += [
            _Hold(m.new, None, m.item.professor_id, m.item.group_ids)
            for m in state.moves
            if m.new.day == day
        ]
        new = self.placement
        if new.day == day:
            slot = Slot(new.room_id, new.day, new.start, new.end)
            holds.append(_Hold(slot, None, new.professor_id, new.group_ids))
        return holds

    @staticmethod
    def _by_room(holds: list[_Hold]) -> dict[uuid.UUID, list[_Hold]]:
        by_room: dict[uuid.UUID, list[_Hold]] = defaultdict(list)
        for hold in holds:
            by_room[hold.slot.room_id].append(hold)
        return by_room

    @staticmethod
    def _people_free(item: Item, holds: list[_Hold], start: time, end: time) -> bool:
        """Whether the item's professor and groups have nothing else then (bookings have none)."""
        return not any(
            _overlaps(start, end, h.slot.start, h.slot.end) and _shares_people(item, h)
            for h in holds
        )

    def _fitting(self, item: Item) -> list[Room]:
        return [
            room
            for room in self.rooms
            if (item.seats is None or room.capacity >= item.seats)
            and (not item.projector or room.has_projector)
            and item.boards <= room.boards
        ]

    def _keeps_time(self, item: Item, room: Room) -> bool:
        """Whether the room's calendar takes the item at its own day and times. An exam keeps its
        times as they are (a moved one is on modules); only the day has to suit it."""
        if item.priority != Priority.EXAM:
            return (item.start, item.end) in self._slots(item, room, item.day)
        holiday = self._period(room, item.day) == AcademicPeriodType.HOLIDAY
        return item.day in item.exam_days and not holiday

    def _period(self, room: Room, day: date) -> AcademicPeriodType:
        return self.snapshot.calendar.get((room.faculty_id, day), AcademicPeriodType.TEACHING)

    def _slots(self, item: Item, room: Room, day: date) -> list[tuple[time, time]]:
        """Where the item, keeping its length, may start and end in the room on the day: modules
        in teaching weeks, half hours in an exam session and for exams (D-030), none on a
        holiday. An exam also needs a day of its groups' session."""
        period = self._period(room, day)
        if period == AcademicPeriodType.HOLIDAY:
            return []
        is_exam = item.priority == Priority.EXAM
        if is_exam and day not in item.exam_days:
            return []
        length = _minutes(item.end) - _minutes(item.start)
        if is_exam or period == AcademicPeriodType.EXAM_SESSION:
            if length < 60 or length % 30:
                return []
            last = _minutes(EXAM_DAY_END) - length
            return [
                (_clock(m), _clock(m + length))
                for m in range(_minutes(EXAM_DAY_START), last + 1, 30)
            ]
        return [
            (start, end)
            for start, _ in MODULES
            for _, end in MODULES
            if _minutes(end) - _minutes(start) == length
        ]

    def _too_soon(self, day: date, start: time) -> bool:
        begins = datetime.combine(day, start, tzinfo=LOCAL_TZ)
        return begins.timestamp() - self.now.timestamp() < CUTOFF_SECONDS


def resolve(snapshot: Snapshot, placement: Placement, now: datetime) -> BumpPlan:
    """The plan for putting `placement` where it asks, as of `now` (aware)."""
    return _Search(snapshot, placement, now).run()
