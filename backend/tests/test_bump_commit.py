"""Committing a bump plan: one transaction, re-checked under the lock (D-037).

The world is the snapshot tests': 2031 dates and seat counts no real room has. The db fixture
commits into savepoints, so a rollback inside the commit undoes only what the commit wrote.
"""

import uuid
from datetime import time

import pytest
from fastapi import BackgroundTasks
from sqlalchemy import event, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.bump_commit import PlanOutdated, execute_bump_plan
from app.bump_engine import Placement
from app.bump_snapshot import dry_run
from app.db import engine
from app.exams import write_exam
from app.models import (
    AcademicPeriod,
    AcademicPeriodType,
    Activity,
    ActivityException,
    ActivityType,
    BoardType,
    Booking,
    BookingStatus,
    BookingSystemReason,
    Classroom,
    Priority,
    Professor,
    Role,
    Status,
    User,
)
from app.moves import write_move
from app.routers.admin_bookings import decide_booking
from app.routers.bookings import new_booking
from tests.test_bump_snapshot import (
    HUGE,
    MONDAY,
    NOW,
    TUESDAY,
    booking,
    course,
    place,
    world,  # noqa: F401
)
from tests.test_schedule_lock import lock_is_held

NINE_FORTY, ELEVEN_TEN = time(9, 40), time(11, 10)


def make_user(db: Session, role: Role) -> User:
    user = User(email=f"{uuid.uuid4().hex[:10]}@ulbsibiu.ro", name=role.value, role=role)
    db.add(user)
    db.flush()
    return user


def count(db: Session, model) -> int:
    return db.scalar(select(func.count()).select_from(model))


def run(db: Session, placement: Placement, apply=lambda session: None):
    """Preview, then commit that preview."""
    db.commit()
    plan = dry_run(db, placement, NOW)
    return execute_bump_plan(db, placement, plan, apply, NOW, BackgroundTasks())


def moved_to_b(db: Session, world: dict, row: Booking) -> bool:  # noqa: F811
    db.refresh(row)
    return (row.classroom_id, row.status) == (world["b"].id, BookingStatus.APPROVED)


# --- the four initiator writes -------------------------------------------------------------


def test_an_admin_booking_is_created_with_its_bumps(db, world) -> None:  # noqa: F811
    admin = make_user(db, Role.ADMIN)
    bumped = booking(db, world, "a", needs_projector=False)

    created, plan = run(
        db,
        place(world, priority=Priority.FACULTY_EVENT),
        lambda s: new_booking(s, admin, world["a"].id, MONDAY, NINE_FORTY, ELEVEN_TEN, "Event"),
    )

    assert moved_to_b(db, world, bumped)
    db.refresh(created)
    assert (created.status, created.priority) == (BookingStatus.APPROVED, 3)
    assert [m.item.id for m in plan.moves] == [bumped.id]


def test_an_approval_is_applied_and_not_rejected_by_its_own_commit(db, world) -> None:  # noqa: F811
    admin = make_user(db, Role.ADMIN)
    bumped = booking(db, world, "a", needs_projector=False)
    request = booking(db, world, "a", status=BookingStatus.PENDING, priority=Priority.STUDENT_ORG)

    _, plan = run(
        db,
        place(world, priority=Priority.STUDENT_ORG, booking_id=request.id),
        lambda s: decide_booking(
            s.get(Booking, request.id), admin.id, BookingStatus.APPROVED, None
        ),
    )

    assert moved_to_b(db, world, bumped)
    db.refresh(request)
    assert (request.status, request.system_reason) == (BookingStatus.APPROVED, None)
    assert plan.pending_rejections == []


def test_a_class_move_is_applied_with_its_bumps(db, world) -> None:  # noqa: F811
    user = make_user(db, Role.PROFESSOR)
    mine = course(
        db,
        world,
        "b",
        day_of_week=2,
        required_seats=25,
        needs_projector=True,
        needs_boards=[BoardType.SMARTBOARD],
    )
    bumped = booking(db, world, "a", needs_projector=False)
    group_ids = [world["group"].id]

    moved, _ = run(
        db,
        place(world, group_ids=frozenset(group_ids), vacates=(mine.id, TUESDAY)),
        lambda s: write_move(
            s,
            s.get(Activity, mine.id),
            user,
            TUESDAY,
            MONDAY,
            NINE_FORTY,
            ELEVEN_TEN,
            s.get(Classroom, world["a"].id),
            group_ids,
        ),
    )

    assert moved_to_b(db, world, bumped)
    db.refresh(moved)
    assert (moved.classroom_id, moved.specific_date) == (world["a"].id, MONDAY)
    # The moved class keeps what it requires.
    assert (moved.required_seats, moved.needs_projector) == (25, True)
    assert moved.needs_boards == [BoardType.SMARTBOARD]
    assert db.scalar(
        select(ActivityException.is_cancelled).where(ActivityException.activity_id == mine.id)
    )


def test_an_exam_is_created_with_its_bumps(db, world) -> None:  # noqa: F811
    user = make_user(db, Role.PROFESSOR)
    professor = Professor(id=uuid.uuid4(), name="P", email=user.email)
    db.add(professor)
    db.flush()
    bumped = booking(db, world, "a", needs_projector=False)

    exam, _ = run(
        db,
        place(world, priority=Priority.EXAM, professor_id=professor.id),
        lambda s: write_exam(
            s,
            professor,
            user,
            "Algebra",
            [world["group"].id],
            MONDAY,
            NINE_FORTY,
            ELEVEN_TEN,
            world["a"].id,
        ),
    )

    assert moved_to_b(db, world, bumped)
    db.refresh(exam)
    assert (exam.type, exam.classroom_id) == (ActivityType.EXAM, world["a"].id)


# --- what a bumped item becomes ------------------------------------------------------------


def test_a_moved_booking_keeps_its_original_requirement(db, world) -> None:  # noqa: F811
    plain = booking(db, world, "a", needs_projector=False)
    no_seats = booking(db, world, "unknown")

    run(db, place(world))
    run(db, place(world, "unknown"))

    db.refresh(plain)
    db.refresh(no_seats)
    assert (plain.required_seats, plain.needs_projector) == (HUGE, False)
    # No seat figure at all: 1, so the new room's capacity does not become the requirement.
    assert (no_seats.required_seats, no_seats.needs_projector) == (1, False)


def test_a_moved_booking_keeps_the_boards_it_needed(db, world) -> None:  # noqa: F811
    world["a"].board_types = [BoardType.WHITEBOARD]
    world["b"].board_types = [BoardType.WHITEBOARD, BoardType.SMARTBOARD]
    needing = booking(db, world, "a", needs_projector=False)
    bare = booking(db, world, "unknown")

    run(db, place(world))
    run(db, place(world, "unknown"))

    db.refresh(needing)
    db.refresh(bare)
    # Moved into a room with more boards, it still needs only its own: the whiteboard.
    assert needing.classroom_id == world["b"].id
    assert needing.needs_boards == [BoardType.WHITEBOARD]
    assert bare.needs_boards == []


def test_a_moved_exam_is_updated_in_place(db, world) -> None:  # noqa: F811
    db.add(
        AcademicPeriod(
            name="session",
            type=AcademicPeriodType.EXAM_SESSION,
            start_date=MONDAY,
            end_date=TUESDAY,
        )
    )
    course(db, world, "b", day_of_week=5)  # ties the group to the faculty
    exam = course(
        db,
        world,
        "a",
        type=ActivityType.EXAM,
        priority=Priority.EXAM,
        specific_date=MONDAY,
        planning_time_unit_id=None,
        needs_projector=False,
    )
    before = count(db, Activity)

    run(db, place(world))

    db.refresh(exam)
    assert (exam.classroom_id, exam.specific_date, exam.day_of_week) == (world["b"].id, MONDAY, 1)
    assert (exam.start_time, exam.end_time) == (NINE_FORTY, ELEVEN_TEN)
    assert (exam.status, exam.is_manually_modified) == (Status.APPROVED, True)
    assert (exam.required_seats, exam.needs_projector) == (HUGE, False)
    assert count(db, Activity) == before


def test_students_without_a_slot_are_cancelled_and_pending_rejected(db, world) -> None:  # noqa: F811
    stuck = booking(db, world, "a", required_seats=HUGE * 10, decision_message="old")
    waiting = booking(db, world, "a", status=BookingStatus.PENDING)

    run(db, place(world))

    db.refresh(stuck)
    db.refresh(waiting)
    assert (stuck.status, stuck.system_reason) == (
        BookingStatus.CANCELLED,
        BookingSystemReason.NO_REPLACEMENT,
    )
    assert (waiting.status, waiting.system_reason) == (
        BookingStatus.REJECTED,
        BookingSystemReason.ROOM_TAKEN,
    )
    for row in (stuck, waiting):
        assert row.decision_message is None and row.decided_by_id is None
        assert row.decided_at is not None


# --- atomicity -----------------------------------------------------------------------------


@pytest.fixture
def mixed(db, world) -> tuple:  # noqa: F811
    """One booking that moves, one that is cancelled, one pending that is rejected."""
    movable = booking(db, world, "a", needs_projector=False)
    stuck = booking(
        db, world, "a", start_time=time(8, 0), end_time=time(9, 30), required_seats=HUGE * 10
    )
    waiting = booking(db, world, "a", status=BookingStatus.PENDING)
    return movable, stuck, waiting


def assert_nothing_written(db, world, rows: tuple, bookings_before: int) -> None:  # noqa: F811
    for row in rows:
        db.refresh(row)
        assert row.classroom_id == world["a"].id and row.system_reason is None
    assert [row.status for row in rows] == [
        BookingStatus.APPROVED,
        BookingStatus.APPROVED,
        BookingStatus.PENDING,
    ]
    assert rows[0].required_seats is None
    assert count(db, Booking) == bookings_before


@pytest.mark.parametrize("failure", ["raises", "breaks a constraint"])
def test_a_failing_initiator_write_leaves_nothing_behind(db, world, mixed, failure) -> None:  # noqa: F811
    before = count(db, Booking)
    user = make_user(db, Role.ADMIN)

    def apply(session: Session) -> None:
        new_booking(session, user, world["a"].id, MONDAY, NINE_FORTY, ELEVEN_TEN, "Event")
        if failure == "raises":
            raise RuntimeError("boom")
        new_booking(session, user, world["a"].id, MONDAY, ELEVEN_TEN, NINE_FORTY, "Reversed")

    expected = RuntimeError if failure == "raises" else IntegrityError
    with pytest.raises(expected):
        run(db, place(world, start=time(8, 0)), apply)

    assert_nothing_written(db, world, mixed, before)


def test_a_failure_after_the_moves_leaves_nothing_behind(db, world, mixed, monkeypatch) -> None:  # noqa: F811
    before = count(db, Booking)

    def boom(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr("app.bump_commit._reject_pending", boom)
    with pytest.raises(RuntimeError):
        run(db, place(world, start=time(8, 0)))

    assert_nothing_written(db, world, mixed, before)


# --- re-validation and locks ---------------------------------------------------------------


def test_a_changed_plan_writes_nothing_and_returns_the_new_one(db, world) -> None:  # noqa: F811
    first = booking(db, world, "a", needs_projector=False)
    db.commit()
    placement = place(world, start=time(8, 0))
    preview = dry_run(db, placement, NOW)
    late = booking(
        db, world, "a", start_time=time(8, 0), end_time=time(9, 30), needs_projector=False
    )
    db.commit()
    called: list = []

    with pytest.raises(PlanOutdated) as outdated:
        execute_bump_plan(db, placement, preview, called.append, NOW, BackgroundTasks())

    assert {m.item.id for m in outdated.value.plan.moves} == {first.id, late.id}
    db.refresh(first)
    assert called == [] and first.classroom_id == world["a"].id


def test_a_plan_that_became_blocked_writes_nothing(db, world) -> None:  # noqa: F811
    first = booking(db, world, "a", needs_projector=False)
    db.commit()
    preview = dry_run(db, place(world), NOW)
    course(db, world, "a")
    db.commit()

    with pytest.raises(PlanOutdated) as outdated:
        execute_bump_plan(db, place(world), preview, lambda s: None, NOW, BackgroundTasks())

    assert outdated.value.plan.resolvable is False
    db.refresh(first)
    assert first.classroom_id == world["a"].id


def test_a_new_pending_request_does_not_invalidate_the_preview(db, world) -> None:  # noqa: F811
    booking(db, world, "a", needs_projector=False)
    db.commit()
    preview = dry_run(db, place(world), NOW)
    late = booking(db, world, "a", status=BookingStatus.PENDING)
    db.commit()

    execute_bump_plan(db, place(world), preview, lambda s: None, NOW, BackgroundTasks())

    db.refresh(late)
    assert late.status == BookingStatus.REJECTED


def test_the_lock_is_held_and_the_rows_are_locked(db, world) -> None:  # noqa: F811
    booking(db, world, "a", needs_projector=False)
    statements: list[str] = []
    seen: list[bool] = []

    def record(conn, cursor, statement, *args) -> None:
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", record)
    try:
        run(db, place(world), lambda s: seen.append(lock_is_held()))
    finally:
        event.remove(engine, "before_cursor_execute", record)

    assert seen == [True]
    assert any("FROM bookings" in sql and "FOR UPDATE" in sql for sql in statements)
