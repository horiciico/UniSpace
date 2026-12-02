"""The dry-run bump search (D-037), on hand-built snapshots: no database.

D is Monday 2026-12-07. Modules: 08:00-09:30, 09:40-11:10, 11:20-12:50, 13:00-14:30,
14:40-16:10, 16:20-17:50, 18:00-19:30, 19:40-21:10.
"""

import uuid
from datetime import date, datetime, time, timedelta

import pytest

from app.bump_engine import (
    BUSY,
    CUTOFF,
    OUTRANKED,
    UNRESOLVABLE,
    Item,
    Placement,
    Room,
    Slot,
    Snapshot,
    resolve,
)
from app.models import AcademicPeriodType, Priority
from app.planning import LOCAL_TZ

D = date(2026, 12, 7)
NEXT = D + timedelta(days=1)
NOW = datetime(2026, 12, 1, 8, 0, tzinfo=LOCAL_TZ)
SATURDAY = date(2026, 12, 12)
FAC = uuid.uuid4()
OTHER = uuid.uuid4()
PROF = uuid.uuid4()
GROUP = uuid.uuid4()
GROUP_2 = uuid.uuid4()

M1 = (time(8, 0), time(9, 30))
M2 = (time(9, 40), time(11, 10))
M3 = (time(11, 20), time(12, 50))
ALL_DAY = (time(8, 0), time(21, 10))


def room(name: str, capacity: int = 100, faculty=FAC, projector: bool = False, boards=()) -> Room:
    return Room(
        uuid.uuid5(uuid.NAMESPACE_DNS, name),
        name,
        faculty,
        capacity,
        projector,
        frozenset(boards),
    )


def item(
    where: Room,
    priority: Priority = Priority.STUDENT,
    at=M2,
    day: date = D,
    seats: int | None = 10,
    projector: bool = False,
    boards=(),
    professor=None,
    groups=(),
    exam_days=None,
) -> Item:
    is_activity = priority in (Priority.EXAM, Priority.COURSE)
    if priority == Priority.EXAM and exam_days is None:
        exam_days = {day}
    return Item(
        kind="activity" if is_activity else "booking",
        id=uuid.uuid4(),
        priority=priority,
        day=day,
        start=at[0],
        end=at[1],
        room_id=where.id,
        faculty_id=where.faculty_id,
        seats=seats,
        projector=projector,
        boards=frozenset(boards),
        professor_id=professor,
        group_ids=frozenset(groups),
        exam_days=frozenset(exam_days or ()),
    )


def placement(
    where: Room, priority: Priority = Priority.COURSE, at=M2, day: date = D, **kw
) -> Placement:
    return Placement(priority=priority, day=day, start=at[0], end=at[1], room_id=where.id, **kw)


def run(rooms, items, place: Placement, pending=(), calendar=None, now: datetime = NOW):
    snapshot = Snapshot(list(rooms), list(items), list(pending), dict(calendar or {}))
    return resolve(snapshot, place, now)


def moved(plan) -> dict:
    """item id -> (room id, day, start, end) it goes to."""
    return {m.item.id: (m.new.room_id, m.new.day, m.new.start, m.new.end) for m in plan.moves}


def to(where: Room, at=M2, day: date = D) -> tuple:
    return (where.id, day, at[0], at[1])


# --- single hop, cascade, whole duration ---------------------------------------------------


def test_a_course_bumps_a_booking_to_a_free_room_at_the_same_time() -> None:
    r1, r2 = room("R1"), room("R2")
    booking = item(r1)

    plan = run([r1, r2], [booking], placement(r1))

    assert plan.resolvable and plan.blocking_reason is None
    assert moved(plan) == {booking.id: to(r2)}
    assert plan.moves[0].old == Slot(r1.id, D, *M2)
    assert plan.cancellations == []


def test_an_exam_bumps_a_booking_on_the_half_hour_grid() -> None:
    r1, r2 = room("R1"), room("R2")
    slot = (time(10, 30), time(12, 0))
    booking = item(r1, at=slot)
    session = {(FAC, D): AcademicPeriodType.EXAM_SESSION}

    plan = run([r1, r2], [booking], placement(r1, Priority.EXAM, at=slot), calendar=session)

    assert moved(plan) == {booking.id: to(r2, slot)}


def test_a_cascade_runs_course_exam_organization_student() -> None:
    r1, r2, r3, r4 = room("R1", 100), room("R2", 100), room("R3", 50), room("R4", 10)
    exam = item(r1, Priority.EXAM, seats=100)
    org = item(r2, Priority.STUDENT_ORG, seats=50)
    student = item(r3, Priority.STUDENT, seats=10)

    plan = run([r1, r2, r3, r4], [exam, org, student], placement(r1))

    assert plan.resolvable
    assert moved(plan) == {exam.id: to(r2), org.id: to(r3), student.id: to(r4)}


def test_a_partial_overlap_moves_the_whole_booking() -> None:
    r1, r2, r3 = room("R1"), room("R2"), room("R3")
    four_modules = (time(8, 0), time(14, 30))
    booking = item(r1, at=four_modules)
    # R2 is free during the course but not for the booking's whole length.
    later = item(r2, at=(time(13, 0), time(14, 30)))

    plan = run([r1, r2, r3], [booking, later], placement(r1, at=M2))

    assert moved(plan) == {booking.id: to(r3, four_modules)}


# --- cutoff and priority -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("hour", "minute", "reason"),
    [(6, 0, None), (6, 1, CUTOFF), (8, 30, CUTOFF)],
)
def test_nothing_starting_in_less_than_two_hours_is_bumped(hour, minute, reason) -> None:
    r1, r2 = room("R1"), room("R2")
    booking = item(r1, at=M1)
    now = datetime(2026, 12, 7, hour, minute, tzinfo=LOCAL_TZ)

    plan = run([r1, r2], [booking], placement(r1, at=M1), now=now)

    assert plan.blocking_reason == reason
    assert plan.resolvable is (reason is None)
    assert bool(plan.moves) is (reason is None)


def test_a_replacement_does_not_bump_something_starting_soon() -> None:
    r1, r2, r3 = room("R1"), room("R2"), room("R3", faculty=OTHER)
    org = item(r1, Priority.STUDENT_ORG, at=M2)
    soon = item(r2, Priority.STUDENT, at=(time(8, 0), time(11, 10)))
    now = datetime(2026, 12, 7, 7, 0, tzinfo=LOCAL_TZ)  # `soon` starts in one hour

    plan = run([r1, r2, r3], [org, soon], placement(r1), now=now)

    assert moved(plan) == {org.id: to(r3)}


def test_a_nearest_slot_is_at_least_two_hours_from_now() -> None:
    r1 = room("R1")
    booking = item(r1, at=M2)
    now = datetime(2026, 12, 7, 7, 30, tzinfo=LOCAL_TZ)  # 08:00 is too soon, 11:20 is not

    plan = run([r1], [booking], placement(r1), now=now)

    assert moved(plan) == {booking.id: to(r1, M3)}


@pytest.mark.parametrize(
    ("initiator", "occupant"),
    [
        (Priority.COURSE, Priority.COURSE),
        (Priority.EXAM, Priority.COURSE),
        (Priority.FACULTY_EVENT, Priority.EXAM),
        (Priority.STUDENT_ORG, Priority.STUDENT_ORG),
        (Priority.STUDENT, Priority.STUDENT),
    ],
)
def test_equal_or_higher_priority_blocks(initiator, occupant) -> None:
    r1, r2 = room("R1"), room("R2")

    plan = run([r1, r2], [item(r1, occupant)], placement(r1, initiator))

    assert not plan.resolvable and plan.blocking_reason == OUTRANKED
    assert plan.moves == [] and plan.cancellations == []


# --- all or nothing, and the student exception ---------------------------------------------


@pytest.mark.parametrize("level", [Priority.EXAM, Priority.FACULTY_EVENT, Priority.STUDENT_ORG])
def test_one_item_without_a_replacement_blocks_the_whole_plan(level) -> None:
    r1, r2 = room("R1"), room("R2")
    movable = item(r1, Priority.STUDENT, at=M1)
    stuck = item(r1, level, at=M2, seats=500)

    plan = run([r1, r2], [movable, stuck], placement(r1, at=(M1[0], M2[1])))

    assert not plan.resolvable and plan.blocking_reason == UNRESOLVABLE
    assert plan.moves == [] and plan.cancellations == [] and plan.pending_rejections == []


def test_a_student_booking_without_a_replacement_is_cancelled() -> None:
    r1, r2 = room("R1"), room("R2")
    movable = item(r1, Priority.STUDENT_ORG, at=M1)
    stuck = item(r1, Priority.STUDENT, at=M2, seats=500)

    plan = run([r1, r2], [movable, stuck], placement(r1, at=(M1[0], M2[1])))

    assert plan.resolvable
    assert moved(plan) == {movable.id: to(r2, M1)}
    assert [c.item.id for c in plan.cancellations] == [stuck.id]


def test_a_same_time_room_that_costs_a_cancellation_beats_a_later_free_slot() -> None:
    r1, r2 = room("R1"), room("R2")
    org = item(r1, Priority.STUDENT_ORG, seats=100)
    student = item(r2, Priority.STUDENT, seats=500)  # nowhere else to go

    plan = run([r1, r2], [org, student], placement(r1))

    assert moved(plan) == {org.id: to(r2)}
    assert [c.item.id for c in plan.cancellations] == [student.id]


# --- search order --------------------------------------------------------------------------


def test_the_same_time_tiers_are_tried_in_order() -> None:
    target = room("T")
    same_free, same_busy = room("A"), room("B")
    other_free, other_busy = room("C", faculty=OTHER), room("E", faculty=OTHER)
    rooms = [target, same_free, same_busy, other_free, other_busy]
    event = item(target, Priority.FACULTY_EVENT)
    lower = [item(same_busy), item(other_busy)]

    def chosen(items) -> uuid.UUID:
        return moved(run(rooms, [event, *items], placement(target)))[event.id][0]

    assert chosen(lower) == same_free.id
    taken = [item(same_free, Priority.COURSE)]
    assert chosen(lower + taken) == same_busy.id
    taken.append(item(same_busy, Priority.COURSE))
    assert chosen([lower[1], *taken]) == other_free.id
    taken.append(item(other_free, Priority.COURSE))
    assert chosen([lower[1], *taken]) == other_busy.id


def test_ties_go_to_the_smallest_room_that_fits() -> None:
    r1, big, small, tiny = room("R1"), room("R2", 200), room("R3", 30), room("R4", 5)
    booking = item(r1, seats=20)

    plan = run([r1, big, small, tiny], [booking], placement(r1))

    assert moved(plan) == {booking.id: to(small)}


def test_a_required_projector_is_respected() -> None:
    r1, plain, beamer = room("R1"), room("R2", 20), room("R3", 90, projector=True)
    booking = item(r1, projector=True)

    plan = run([r1, plain, beamer], [booking], placement(r1))

    assert moved(plan) == {booking.id: to(beamer)}


def test_every_required_board_must_be_in_the_replacement() -> None:
    both = {"whiteboard", "smartboard"}
    r1 = room("R1", boards=both)
    # The smaller rooms are tried first; only the last one has both boards.
    one_only = room("R2", 20, boards={"whiteboard"})
    other_one = room("R3", 30, boards={"smartboard"})
    both_and_more = room("R4", 90, boards={"whiteboard", "smartboard", "blackboard"})
    booking = item(r1, boards=both)

    plan = run([r1, one_only, other_one, both_and_more], [booking], placement(r1))

    assert moved(plan) == {booking.id: to(both_and_more)}


def test_a_room_with_unknown_boards_is_not_offered_when_a_board_is_required() -> None:
    r1 = room("R1", boards={"whiteboard"})
    unknown = room("R2", 20)  # boards not specified
    known = room("R3", 90, boards={"whiteboard"})
    booking = item(r1, boards={"whiteboard"})

    plan = run([r1, unknown, known], [booking], placement(r1))

    assert moved(plan) == {booking.id: to(known)}


def test_without_a_required_board_any_room_will_do() -> None:
    r1 = room("R1", boards={"whiteboard"})
    bare = room("R2", 20)
    booking = item(r1)  # nothing required

    plan = run([r1, bare], [booking], placement(r1))

    assert moved(plan) == {booking.id: to(bare)}


def test_a_dead_end_backtracks_to_the_next_room() -> None:
    r1 = room("R1")
    first = room("R2", 100, projector=True)
    second = room("R3", 120)
    event = item(r1, Priority.FACULTY_EVENT, seats=100)
    stuck = item(first, Priority.STUDENT_ORG, projector=True)  # only `first` has a projector
    movable = item(second, Priority.STUDENT_ORG, seats=100)
    spare = room("R4", 110, faculty=OTHER)
    # `stuck` has no other hour either: `first` is taken for the rest of both days.
    full = [item(first, Priority.COURSE, at=at) for at in [M1, (M3[0], ALL_DAY[1])]]
    full.append(item(first, Priority.COURSE, at=ALL_DAY, day=NEXT))
    # R2 is tried first (smaller) and fails for `stuck`; R3 works.
    plan = run([r1, first, second, spare], [event, stuck, movable, *full], placement(r1))

    assert moved(plan) == {event.id: to(second), movable.id: to(spare)}


def test_no_item_is_moved_twice() -> None:
    r1, r2, r3 = room("R1"), room("R2"), room("R3")
    items = [
        item(r1, Priority.FACULTY_EVENT),
        item(r2, Priority.STUDENT_ORG),
        item(r3, Priority.STUDENT),
    ]

    plan = run([r1, r2, r3], items, placement(r1))

    keys = [m.item.id for m in plan.moves] + [c.item.id for c in plan.cancellations]
    assert plan.resolvable and len(keys) == len(set(keys)) == 3
    targets = [(m.new.room_id, m.new.day, m.new.start) for m in plan.moves]
    assert len(targets) == len(set(targets))


# --- nearest slot --------------------------------------------------------------------------


def test_the_nearest_free_slot_prefers_the_original_room() -> None:
    r1, r2 = room("R1"), room("R2")
    booking = item(r1)
    busy = item(r2, Priority.COURSE)

    plan = run([r1, r2], [booking, busy], placement(r1))

    # 08:00 and 11:20 are equally far from 09:40: the original room, then the earlier one.
    assert moved(plan) == {booking.id: to(r1, M1)}


def test_without_a_slot_on_the_day_the_next_day_is_used() -> None:
    r1 = room("R1")
    booking = item(r1)
    rest_of_day = [item(r1, Priority.COURSE, at=at) for at in [M1, (time(11, 20), time(21, 10))]]

    plan = run([r1], [booking, *rest_of_day], placement(r1))

    assert moved(plan) == {booking.id: to(r1, M1, NEXT)}


def test_nothing_is_searched_two_days_later() -> None:
    r1 = room("R1")
    booking = item(r1)
    full = [item(r1, Priority.COURSE, at=at) for at in [M1, (time(11, 20), time(21, 10))]]
    full.append(item(r1, Priority.COURSE, at=ALL_DAY, day=NEXT))

    plan = run([r1], [booking, *full], placement(r1))

    assert plan.resolvable and plan.moves == []
    assert [c.item.id for c in plan.cancellations] == [booking.id]


# --- calendar and weekends -----------------------------------------------------------------


def test_a_holiday_is_skipped() -> None:
    r1 = room("R1")
    booking = item(r1)
    full = [item(r1, Priority.COURSE, at=at) for at in [M1, (time(11, 20), time(21, 10))]]

    plan = run(
        [r1], [booking, *full], placement(r1), calendar={(FAC, NEXT): AcademicPeriodType.HOLIDAY}
    )

    assert plan.moves == [] and len(plan.cancellations) == 1


def test_a_module_booking_moves_into_a_session_day_with_the_same_length() -> None:
    r1 = room("R1")
    booking = item(r1)
    full = [item(r1, Priority.COURSE, at=at) for at in [M1, (time(11, 20), time(21, 10))]]

    plan = run(
        [r1],
        [booking, *full],
        placement(r1),
        calendar={(FAC, NEXT): AcademicPeriodType.EXAM_SESSION},
    )

    assert moved(plan) == {booking.id: to(r1, (time(8, 0), time(9, 30)), NEXT)}


def test_an_exam_moves_only_to_a_day_of_its_groups_session() -> None:
    r1 = room("R1")
    slot = (time(10, 0), time(12, 0))
    only_today = item(r1, Priority.EXAM, at=slot, groups=[GROUP])
    both_days = item(r1, Priority.EXAM, at=slot, groups=[GROUP], exam_days={D, NEXT})
    full = item(r1, Priority.COURSE, at=(time(12, 0), time(22, 0)))
    morning = item(r1, Priority.COURSE, at=(time(8, 0), time(10, 0)))
    initiator = placement(r1, at=slot)

    assert run([r1], [only_today, full, morning], initiator).blocking_reason == UNRESOLVABLE
    plan = run([r1], [both_days, full, morning], initiator)
    assert moved(plan) == {both_days.id: to(r1, (time(8, 0), time(10, 0)), NEXT)}


def test_an_exam_on_a_weekend_can_change_room_but_not_time() -> None:
    r1, r2 = room("R1"), room("R2")
    exam = item(r1, Priority.EXAM, day=SATURDAY)
    initiator = placement(r1, day=SATURDAY)

    assert moved(run([r1, r2], [exam], initiator)) == {exam.id: to(r2, M2, SATURDAY)}
    assert run([r1], [exam], initiator).blocking_reason == UNRESOLVABLE


def test_only_bookings_are_moved_onto_a_weekend() -> None:
    friday = SATURDAY - timedelta(days=1)
    r1 = room("R1")
    full = [item(r1, Priority.COURSE, at=at, day=friday) for at in [M1, (M3[0], time(22, 0))]]
    exam = item(r1, Priority.EXAM, day=friday, exam_days={friday, SATURDAY})
    org = item(r1, Priority.STUDENT_ORG, day=friday)
    initiator = placement(r1, day=friday)

    assert run([r1], [exam, *full], initiator).blocking_reason == UNRESOLVABLE
    assert moved(run([r1], [org, *full], initiator)) == {org.id: to(r1, M1, SATURDAY)}


# --- groups, professor, self-overlap -------------------------------------------------------


def test_a_professor_may_move_a_class_beside_their_own_class_in_the_same_room() -> None:
    r1 = room("R1")
    own = item(r1, Priority.COURSE, professor=PROF, groups=[GROUP_2])

    plan = run([r1], [own], placement(r1, professor_id=PROF, group_ids=frozenset({GROUP})))

    assert plan.resolvable and plan.moves == [] and plan.cancellations == []


def test_the_self_overlap_needs_free_groups() -> None:
    r1 = room("R1")
    own = item(r1, Priority.COURSE, professor=PROF, groups=[GROUP])

    plan = run([r1], [own], placement(r1, professor_id=PROF, group_ids=frozenset({GROUP})))

    assert plan.blocking_reason == BUSY


def test_the_professor_being_busy_elsewhere_with_a_class_is_allowed_for_a_class_move() -> None:
    r1, r2 = room("R1"), room("R2")
    own = item(r2, Priority.COURSE, professor=PROF, groups=[GROUP_2])

    plan = run([r1, r2], [own], placement(r1, professor_id=PROF, group_ids=frozenset({GROUP})))

    assert plan.resolvable


def test_another_professors_class_in_the_room_blocks() -> None:
    r1 = room("R1")
    other = item(r1, Priority.COURSE, professor=uuid.uuid4())

    plan = run([r1], [other], placement(r1, professor_id=PROF))

    assert plan.blocking_reason == OUTRANKED


def test_an_exam_cannot_be_placed_while_its_professor_has_a_class() -> None:
    r1, r2 = room("R1"), room("R2")
    own = item(r2, Priority.COURSE, professor=PROF)

    plan = run([r1, r2], [own], placement(r1, Priority.EXAM, professor_id=PROF))

    assert plan.blocking_reason == BUSY


@pytest.mark.parametrize("level", [Priority.COURSE, Priority.EXAM])
def test_a_group_busy_in_another_room_blocks_even_when_it_ranks_lower(level) -> None:
    r1, r2 = room("R1"), room("R2")
    elsewhere = item(r2, Priority.EXAM, groups=[GROUP])

    plan = run([r1, r2], [elsewhere], placement(r1, level, group_ids=frozenset({GROUP})))

    assert plan.blocking_reason == BUSY


def test_a_bumped_exam_needs_its_groups_free_of_the_new_class_too() -> None:
    r1, r2 = room("R1"), room("R2")
    exam = item(r1, Priority.EXAM, groups=[GROUP])
    initiator = placement(r1, group_ids=frozenset({GROUP}))

    plan = run([r1, r2], [exam], initiator)

    # R2 is free at 09:40, but the group is in the new class then.
    assert moved(plan) == {exam.id: (r1.id, D, time(8, 0), time(9, 30))}


def test_a_bumped_exam_needs_its_professor_free() -> None:
    r1, r2 = room("R1"), room("R2")
    exam = item(r1, Priority.EXAM, professor=PROF)
    teaching = item(r2, Priority.COURSE, professor=PROF, at=M2)

    plan = run([r1, r2], [exam, teaching], placement(r1))

    assert moved(plan)[exam.id][2] != M2[0]


# --- pending bookings ----------------------------------------------------------------------


def test_pending_bookings_on_the_new_activity_and_on_replacements_are_listed() -> None:
    r1, r2 = room("R1"), room("R2")
    booking = item(r1)
    on_target = item(r1)
    on_replacement = item(r2)
    elsewhere = item(r2, at=M3)

    plan = run([r1, r2], [booking], placement(r1), pending=[on_target, on_replacement, elsewhere])

    assert moved(plan) == {booking.id: to(r2)}
    assert {p.id for p in plan.pending_rejections} == {on_target.id, on_replacement.id}


def test_pending_bookings_do_not_block_a_replacement() -> None:
    r1, r2 = room("R1"), room("R2")
    booking = item(r1)

    plan = run([r1, r2], [booking], placement(r1), pending=[item(r2, Priority.FACULTY_EVENT)])

    assert moved(plan) == {booking.id: to(r2)}
