"""What the bump search reads from the database, and a dry run end to end.

Dates are in 2031 and the seat counts are far above any real room, so rows already in the
database do not take part. Week 1 starts on Monday 2031-03-03.
"""

import uuid
from datetime import date, datetime, time

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.bump_engine import Placement
from app.bump_snapshot import build_snapshot, dry_run
from app.models import (
    AcademicPeriod,
    AcademicPeriodType,
    Activity,
    ActivityException,
    ActivityGroup,
    ActivityType,
    BoardType,
    Booking,
    BookingStatus,
    Classroom,
    Faculty,
    Parity,
    PlanningTimeUnit,
    PlanningUnitType,
    Priority,
    Role,
    Status,
    StudentGroup,
    User,
)
from app.planning import LOCAL_TZ

MONDAY = date(2031, 3, 3)  # week 1, odd
TUESDAY = date(2031, 3, 4)
NOW = datetime(2031, 3, 1, 8, 0, tzinfo=LOCAL_TZ)
HUGE = 100_000


@pytest.fixture
def world(db: Session) -> dict:
    tag = uuid.uuid4().hex[:8]
    faculty = Faculty(code=f"b{tag}", name="Bump")
    user = User(email=f"{tag}@ulbsibiu.ro", name="S", role=Role.STUDENT)
    group = StudentGroup(name=f"G{tag}")
    db.add_all([faculty, user, group])
    db.flush()
    unit = PlanningTimeUnit(
        faculty_id=faculty.id,
        external_id=1,
        year=2030,
        name="S2",
        type=PlanningUnitType.SEMESTER,
        start_date=MONDAY,
        end_date=date(2031, 6, 30),
    )

    def room(name: str, **kw) -> Classroom:
        values: dict = dict(capacity=HUGE, faculty_id=faculty.id)
        values.update(kw)
        return Classroom(name=f"{name}-{tag}", external_id=f"{name}-{tag}", **values)

    rooms = {
        "a": room("a", has_projector=True),
        "b": room("b"),
        "unknown": room("u", capacity=None),
        "closed": room("c", is_bookable=False),
    }
    db.add_all([unit, *rooms.values()])
    db.flush()
    return {"faculty": faculty, "unit": unit, "user": user, "group": group, "tag": tag, **rooms}


def booking(db: Session, world: dict, where: str, **kw) -> Booking:
    values: dict = dict(
        user_id=world["user"].id,
        classroom_id=world[where].id,
        specific_date=MONDAY,
        start_time=time(9, 40),
        end_time=time(11, 10),
        title="t",
        status=BookingStatus.APPROVED,
    )
    values.update(kw)
    row = Booking(**values)
    db.add(row)
    db.flush()
    return row


def course(db: Session, world: dict, where: str, **kw) -> Activity:
    values: dict = dict(
        name="c",
        type=ActivityType.COURSE,
        priority=Priority.COURSE,
        classroom_id=world[where].id,
        day_of_week=1,
        start_time=time(9, 40),
        end_time=time(11, 10),
        parity=Parity.ALL,
        planning_time_unit_id=world["unit"].id,
        external_id=uuid.uuid4().hex[:20],
    )
    values.update(kw)
    row = Activity(**values)
    db.add(row)
    db.flush()
    db.add(ActivityGroup(activity_id=row.id, group_id=world["group"].id))
    db.flush()
    return row


def place(world: dict, where: str = "a", **kw) -> Placement:
    values: dict = dict(
        priority=Priority.COURSE,
        day=MONDAY,
        start=time(9, 40),
        end=time(11, 10),
        room_id=world[where].id,
    )
    values.update(kw)
    return Placement(**values)


def snapshot_ids(db: Session, world: dict, placement: Placement) -> set:
    own = {world[k].id for k in ("a", "b", "unknown", "closed")}
    return {i.id for i in build_snapshot(db, placement).items if i.room_id in own}


def test_unknown_capacity_and_not_bookable_rooms_are_not_candidates(db, world) -> None:
    rooms = {r.id for r in build_snapshot(db, place(world)).rooms}

    assert {world["a"].id, world["b"].id} <= rooms
    assert not {world["unknown"].id, world["closed"].id} & rooms


def test_occupants_follow_parity_cancellations_and_moves(db, world) -> None:
    odd = course(db, world, "a", parity=Parity.ODD)
    even = course(db, world, "a", parity=Parity.EVEN)
    cancelled = course(db, world, "a", status=Status.CANCELLED)
    excepted = course(db, world, "b")
    db.add(ActivityException(activity_id=excepted.id, original_date=MONDAY, is_cancelled=True))
    db.flush()
    approved = booking(db, world, "b")
    gone = booking(db, world, "b", status=BookingStatus.CANCELLED)
    waiting = booking(db, world, "b", status=BookingStatus.PENDING)

    found = snapshot_ids(db, world, place(world))

    assert found == {odd.id, approved.id}
    assert not {even.id, cancelled.id, excepted.id, gone.id, waiting.id} & found
    assert waiting.id in {p.id for p in build_snapshot(db, place(world)).pending}


def test_the_class_being_moved_does_not_occupy_its_old_slot(db, world) -> None:
    mine = course(db, world, "a")

    assert snapshot_ids(db, world, place(world, vacates=(mine.id, MONDAY))) == set()


def test_requirements_are_the_recorded_ones_else_the_current_rooms(db, world) -> None:
    plain = booking(db, world, "a")
    recorded = booking(
        db,
        world,
        "a",
        start_time=time(8, 0),
        end_time=time(9, 30),
        required_seats=12,
        needs_projector=False,
    )
    unknown = booking(db, world, "unknown")

    items = {i.id: i for i in build_snapshot(db, place(world)).items}

    assert (items[plain.id].seats, items[plain.id].projector) == (HUGE, True)
    assert (items[recorded.id].seats, items[recorded.id].projector) == (12, False)
    assert (items[unknown.id].seats, items[unknown.id].projector) == (None, False)


def test_board_requirements_are_the_recorded_ones_else_the_current_rooms(db, world) -> None:
    world["a"].board_types = [BoardType.WHITEBOARD, BoardType.SMARTBOARD]
    world["b"].board_types = [BoardType.NONE]
    plain = booking(db, world, "a")
    recorded = booking(
        db,
        world,
        "a",
        start_time=time(8, 0),
        end_time=time(9, 30),
        needs_boards=[BoardType.BLACKBOARD],
    )
    nothing_needed = booking(
        db, world, "a", start_time=time(11, 20), end_time=time(12, 50), needs_boards=[]
    )
    no_board_room = booking(db, world, "b")
    unknown_boards = booking(db, world, "unknown")
    db.flush()

    snapshot = build_snapshot(db, place(world))
    items = {i.id: i for i in snapshot.items}

    assert items[plain.id].boards == {"whiteboard", "smartboard"}
    assert items[recorded.id].boards == {"blackboard"}
    assert items[nothing_needed.id].boards == frozenset()
    assert items[no_board_room.id].boards == frozenset()  # "none" is no board at all
    assert items[unknown_boards.id].boards == frozenset()
    boards = {room.id: room.boards for room in snapshot.rooms}
    assert boards[world["a"].id] == {"whiteboard", "smartboard"}
    assert boards[world["b"].id] == frozenset()


def test_the_calendar_and_the_exam_days_are_read(db, world) -> None:
    db.add(
        AcademicPeriod(
            name="session",
            type=AcademicPeriodType.EXAM_SESSION,
            start_date=TUESDAY,
            end_date=TUESDAY,
        )
    )
    db.flush()
    course(db, world, "b")  # ties the group to the faculty
    exam = course(
        db,
        world,
        "a",
        type=ActivityType.EXAM,
        priority=Priority.EXAM,
        specific_date=MONDAY,
        planning_time_unit_id=None,
    )

    snapshot = build_snapshot(db, place(world))

    assert snapshot.calendar[world["faculty"].id, TUESDAY] == AcademicPeriodType.EXAM_SESSION
    assert snapshot.calendar[world["faculty"].id, MONDAY] == AcademicPeriodType.TEACHING
    item = next(i for i in snapshot.items if i.id == exam.id)
    assert item.exam_days == {TUESDAY}
    assert item.group_ids == {world["group"].id}


def test_a_dry_run_plans_the_move_and_writes_nothing(db, world) -> None:
    mine = booking(db, world, "a", needs_projector=False)
    waiting = booking(db, world, "a", status=BookingStatus.PENDING)
    db.commit()

    def counts() -> tuple:
        return tuple(
            db.scalar(select(func.count()).select_from(model))
            for model in (Booking, Activity, ActivityException)
        )

    before = counts()
    plan = dry_run(db, place(world), NOW)

    assert plan.resolvable
    assert [(m.item.id, m.new.room_id) for m in plan.moves] == [(mine.id, world["b"].id)]
    assert [p.id for p in plan.pending_rejections] == [waiting.id]
    assert not db.new and not db.dirty and not db.deleted
    assert counts() == before
    db.refresh(mine)
    assert (mine.classroom_id, mine.status) == (world["a"].id, BookingStatus.APPROVED)
