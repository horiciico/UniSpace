"""Who is emailed after a bump or a professor's move, and what they are told (D-037).

Nothing is sent: `send` is replaced and the queued background tasks are run by hand. The world is
the snapshot tests' (2031, seat counts no real room has).
"""

# ruff: noqa: F401, F811  (a test's arguments are the fixtures imported from other test modules)
import asyncio
import logging
from datetime import time

import pytest
from fastapi import BackgroundTasks
from sqlalchemy.orm import Session

from app import bump_emails, config, email_service
from app.bump_commit import PlanOutdated, execute_bump_plan
from app.bump_snapshot import dry_run
from app.email_service import EmailMessage
from app.models import (
    AcademicPeriod,
    AcademicPeriodType,
    ActivityType,
    BookingStatus,
    Priority,
    Professor,
    Role,
    StudentGroup,
    User,
)
from tests.test_bump_commit import make_user
from tests.test_bump_snapshot import HUGE, MONDAY, NOW, TUESDAY, booking, course, place, world
from tests.test_professor_move import (
    fixed_today,
    make_client,
    move,
    move_body,
    reset_overrides,
    sign_in,
)
from tests.test_professor_move import world as move_world


@pytest.fixture(autouse=True)
def loggers_enabled(monkeypatch: pytest.MonkeyPatch) -> None:
    # As in test_email_service: the migration fixture's fileConfig disables earlier loggers.
    for module in (email_service, bump_emails):
        monkeypatch.setattr(module.logger, "disabled", False)


@pytest.fixture
def sent(monkeypatch: pytest.MonkeyPatch) -> list[EmailMessage]:
    messages: list[EmailMessage] = []
    monkeypatch.setattr("app.email_service.send", messages.append)
    return messages


def commit(db: Session, placement, apply=lambda session: None) -> None:
    """Preview, commit, then run what was queued, as FastAPI does after the response."""
    db.commit()
    tasks = BackgroundTasks()
    execute_bump_plan(db, placement, dry_run(db, placement, NOW), apply, NOW, tasks)
    asyncio.run(tasks())


def to(sent: list[EmailMessage], user: User) -> list[EmailMessage]:
    return [message for message in sent if message.to == user.email]


def student_in(db: Session, group: StudentGroup) -> User:
    user = make_user(db, Role.STUDENT)
    user.study_formation_id = group.id
    db.flush()
    return user


def test_a_moved_bookings_owner_gets_the_old_and_new_details(db, world, sent) -> None:
    booking(db, world, "a", needs_projector=False, title="Chess")

    commit(db, place(world))

    [message] = to(sent, world["user"])
    for part in (world["a"].name, world["b"].name, "03.03.2031", "09:40–11:10", "Chess"):
        assert part in message.body
    assert "higher-priority activity" in message.body
    assert "already confirmed" in message.body and "cancel it in the app" in message.body
    assert "deja confirmată" in message.body
    assert message.html and world["b"].name in message.html
    assert sent == [message]


def test_a_cancelled_student_is_told_no_alternative_was_free(db, world, sent) -> None:
    booking(db, world, "a", required_seats=HUGE * 10, title="Chess")

    commit(db, place(world))

    [message] = sent
    assert message.to == world["user"].email
    assert "no other suitable room or time was available" in message.body
    assert world["a"].name in message.body and "Chess" in message.body


def test_a_rejected_requests_owner_is_told_the_slot_was_taken(db, world, sent) -> None:
    waiting = make_user(db, Role.STUDENT_ORG)
    booking(db, world, "a", status=BookingStatus.PENDING, user_id=waiting.id)

    commit(db, place(world))

    [message] = sent
    assert message.to == waiting.email
    assert "rejected automatically" in message.body
    assert "higher-priority activity took the slot" in message.body


def test_a_bumped_exam_emails_its_professor_and_its_students(db, world, sent) -> None:
    db.add(
        AcademicPeriod(
            name="session",
            type=AcademicPeriodType.EXAM_SESSION,
            start_date=MONDAY,
            end_date=TUESDAY,
        )
    )
    course(db, world, "b", day_of_week=5)  # ties the group to the faculty
    professor_user = make_user(db, Role.PROFESSOR)
    professor = Professor(name="P", email=professor_user.email, id=professor_user.id)
    db.add(professor)
    course(
        db,
        world,
        "a",
        name="Algebra",
        type=ActivityType.EXAM,
        priority=Priority.EXAM,
        specific_date=MONDAY,
        planning_time_unit_id=None,
        needs_projector=False,
        professor_id=professor.id,
    )
    member = student_in(db, world["group"])
    other_group = StudentGroup(name="elsewhere")
    db.add(other_group)
    db.flush()
    outsider = student_in(db, other_group)

    commit(db, place(world))

    [to_professor] = to(sent, professor_user)
    [to_student] = to(sent, member)
    assert to(sent, outsider) == [] and len(sent) == 2
    for message in (to_professor, to_student):
        assert "Algebra" in message.body
        assert world["a"].name in message.body and world["b"].name in message.body
    assert "move the exam again" in to_professor.body
    assert "cancel it in the app" not in to_professor.body
    assert "has been moved" in to_student.body


def test_a_professors_move_emails_the_students_of_its_groups(
    db, move_world, sent, monkeypatch
) -> None:
    client = make_client(db)
    sign_in(db, client, monkeypatch, "sub-mail", move_world["email"], Role.PROFESSOR)
    member = student_in(db, move_world["group_a"])
    student_in(db, move_world["group_b"])  # not in the class
    db.commit()

    response = move(client, move_world["algebra"], move_body(move_world["room_b"]))

    assert response.status_code == 200, response.text
    [message] = sent
    assert message.to == member.email
    assert "Algebra" in message.body and "has been moved" in message.body
    # Old: Monday 23.11 in room A. New: Tuesday 24.11 in room B.
    for part in ("23.11.2026", "08:00–09:30", move_world["room_a"].name):
        assert part in message.body
    for part in ("24.11.2026", "09:40–11:10", move_world["room_b"].name):
        assert part in message.body


def test_a_rolled_back_or_outdated_commit_sends_nothing(db, world, sent) -> None:
    booking(db, world, "a", needs_projector=False)

    def boom(session):
        raise RuntimeError("boom")

    with pytest.raises(RuntimeError):
        commit(db, place(world), boom)

    preview = dry_run(db, place(world), NOW)
    course(db, world, "a")
    db.commit()
    tasks = BackgroundTasks()
    with pytest.raises(PlanOutdated):
        execute_bump_plan(db, place(world), preview, lambda s: None, NOW, tasks)

    assert sent == [] and tasks.tasks == []


def test_a_failing_mail_server_is_logged_and_the_commit_stays(
    db,
    world,
    monkeypatch,
    caplog,
) -> None:
    row = booking(db, world, "a", needs_projector=False)

    class Broken:
        def __init__(self, *args, **kwargs):
            raise ConnectionError("no server")

    monkeypatch.setattr(config, "EMAIL_BACKEND", "smtp")
    monkeypatch.setattr("smtplib.SMTP", Broken)

    with caplog.at_level(logging.INFO):
        commit(db, place(world))

    db.refresh(row)
    assert row.classroom_id == world["b"].id
    assert "was not sent (ConnectionError)" in caplog.text
    assert world["user"].email not in caplog.text


def test_an_error_while_preparing_emails_is_logged_and_the_commit_stays(
    db,
    world,
    monkeypatch,
    caplog,
    sent,
) -> None:
    moved = booking(db, world, "a", needs_projector=False)
    stuck = booking(
        db, world, "a", start_time=time(8, 0), end_time=time(9, 30), required_seats=HUGE * 10
    )

    def boom(*args, **kwargs):
        raise KeyError(world["user"].email)

    monkeypatch.setattr("app.bump_emails._moved", boom)

    with caplog.at_level(logging.ERROR):
        commit(db, place(world, start=time(8, 0)))

    db.refresh(moved)
    db.refresh(stuck)
    assert moved.classroom_id == world["b"].id and stuck.status == BookingStatus.CANCELLED
    assert "was not queued (KeyError)" in caplog.text
    assert world["user"].email not in caplog.text
    # The other recipients are still emailed.
    assert [message.to for message in sent] == [world["user"].email]
