"""Cancelling (D-037 rule 7): an owner cancels their booking (DELETE /api/bookings/{id}), and a
professor cancels a future exam of theirs (POST /api/professors/me/exams/{id}/cancel). Who is
emailed afterwards.

Nothing is sent: `send` is replaced. The booking clock is the bookings tests' (2026-11-24 12:00);
the exam clock is set per test.
"""

# ruff: noqa: F401, F811  (a test's arguments are the fixtures imported from other test modules)
import uuid
from datetime import datetime

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import email_service
from app.email_service import EmailMessage
from app.models import Activity, Booking, BookingStatus, Role, Status, User
from app.planning import LOCAL_TZ
from tests.test_bookings_api import (
    NOW,
    body,
    fixed_clock,
    make_client,
    reset_overrides,
    sign_in,
    world,
)
from tests.test_professor_exams import EXAM_DAY, fixed_today
from tests.test_professor_exams import body as exam_body
from tests.test_professor_exams import sign_in as sign_in_professor
from tests.test_professor_exams import world as exam_world

EXAM_NOW = datetime(2026, 11, 20, 12, 0, tzinfo=LOCAL_TZ)


@pytest.fixture
def sent(monkeypatch: pytest.MonkeyPatch) -> list[EmailMessage]:
    messages: list[EmailMessage] = []
    monkeypatch.setattr("app.email_service.send", messages.append)
    return messages


def request_booking(db: Session, world: dict, monkeypatch, who: str = "own", **kw):
    client = make_client(db)
    user = sign_in(db, client, monkeypatch, f"sub-{who}", f"{who}.cancel@ulbsibiu.ro")
    created = client.post("/api/bookings", json=body(world, **kw)).json()
    return client, user, db.get(Booking, uuid.UUID(created["id"]))


def approve(db: Session, booking: Booking) -> None:
    booking.status = BookingStatus.APPROVED
    db.commit()


# --- bookings ---------------------------------------------------------------------------------


def test_the_owner_cancels_a_future_approved_booking_and_is_emailed(
    db, world, monkeypatch, sent
) -> None:
    client, user, booking = request_booking(db, world, monkeypatch, title="Chess")
    approve(db, booking)

    response = client.delete(f"/api/bookings/{booking.id}")

    assert response.status_code == 200 and response.json()["status"] == "cancelled"
    [message] = sent
    assert message.to == user.email
    for part in ("Chess", world["room"].name, "14.12.2026", "08:00–09:30"):
        assert part in message.body
    assert "You cancelled your booking." in message.body
    assert "Ai anulat rezervarea." in message.body


def test_the_room_is_free_again_after_the_cancellation(db, world, monkeypatch, sent) -> None:
    client, _, booking = request_booking(db, world, monkeypatch)
    approve(db, booking)
    other = make_client(db)
    sign_in(db, other, monkeypatch, "sub-admin-c", "admin.c@ulbsibiu.ro", role=Role.ADMIN)
    assert other.post("/api/bookings", json=body(world)).status_code == 409

    client.delete(f"/api/bookings/{booking.id}")

    assert other.post("/api/bookings", json=body(world)).status_code == 201


def test_cancelling_a_pending_request_emails_the_owner_too(db, world, monkeypatch, sent) -> None:
    client, user, booking = request_booking(db, world, monkeypatch, title="Chess")

    assert client.delete(f"/api/bookings/{booking.id}").status_code == 200

    [message] = sent
    assert message.to == user.email
    assert "You cancelled your booking request." in message.body
    assert "Ai anulat cererea de rezervare." in message.body


@pytest.mark.parametrize(
    "now",
    [datetime(2026, 12, 14, 8, 0, tzinfo=LOCAL_TZ), datetime(2026, 12, 20, tzinfo=LOCAL_TZ)],
    ids=["starting now", "past"],
)
def test_an_approved_booking_that_has_started_cannot_be_cancelled(
    db, world, monkeypatch, sent, now
) -> None:
    client, _, booking = request_booking(db, world, monkeypatch)
    approve(db, booking)
    monkeypatch.setattr("app.routers.bookings.local_now", lambda: now)

    response = client.delete(f"/api/bookings/{booking.id}")

    assert response.status_code == 409
    assert booking.status == BookingStatus.APPROVED and sent == []


@pytest.mark.parametrize("status", [BookingStatus.REJECTED, BookingStatus.CANCELLED])
def test_a_rejected_or_cancelled_booking_cannot_be_cancelled(
    db, world, monkeypatch, sent, status
) -> None:
    client, _, booking = request_booking(db, world, monkeypatch)
    booking.status = status
    db.commit()

    assert client.delete(f"/api/bookings/{booking.id}").status_code == 409
    assert sent == []


def test_a_failed_email_does_not_undo_the_cancellation(db, world, monkeypatch) -> None:
    client, _, booking = request_booking(db, world, monkeypatch)
    monkeypatch.setattr(email_service.config, "EMAIL_BACKEND", "smtp")

    def refuse(message):
        raise OSError("no mail server")

    monkeypatch.setattr(email_service, "_smtp", refuse)

    assert client.delete(f"/api/bookings/{booking.id}").status_code == 200
    assert booking.status == BookingStatus.CANCELLED


# --- exams ------------------------------------------------------------------------------------


@pytest.fixture
def exam(db: Session, exam_world: dict, monkeypatch, sent):
    """A professor signed in with one scheduled exam for groups 3A and 3B, on EXAM_DAY."""
    monkeypatch.setattr("app.routers.professors.local_now", lambda: EXAM_NOW)
    client = make_client(db)
    sign_in_professor(db, client, monkeypatch, "sub-p", exam_world["email"], Role.PROFESSOR)
    created = client.post("/api/professors/me/exams", json=exam_body(exam_world))
    assert created.status_code == 201
    sent.clear()
    return client, db.get(Activity, uuid.UUID(created.json()["id"]))


def cancel(client, activity_id):
    return client.post(f"/api/professors/me/exams/{activity_id}/cancel")


def student(db: Session, email: str, group_id: uuid.UUID) -> User:
    user = User(email=email, name="S", role=Role.STUDENT, study_formation_id=group_id)
    db.add(user)
    db.commit()
    return user


def code(response) -> str:
    return response.json()["reasons"][0]["code"]


def test_a_professor_cancels_a_future_exam(db, exam_world, exam, sent) -> None:
    client, activity = exam
    student(db, "in.a@ulbsibiu.ro", exam_world["groups"]["3A"].id)
    student(db, "in.b@ulbsibiu.ro", exam_world["groups"]["3B"].id)
    student(db, "in.c@ulbsibiu.ro", exam_world["groups"]["3C"].id)

    response = cancel(client, activity.id)

    assert response.status_code == 200
    assert response.json() == {"id": str(activity.id), "status": "CANCELLED"}
    db.refresh(activity)
    assert activity.status == Status.CANCELLED and activity.is_manually_modified
    assert sorted(message.to for message in sent) == ["in.a@ulbsibiu.ro", "in.b@ulbsibiu.ro"]
    for part in (
        "Sisteme de Operare",
        exam_world["room_b"].name,
        "08.12.2026",
        "08:00–09:30",
        "An exam in your timetable has been cancelled.",
        "Un examen din orarul tău a fost anulat.",
    ):
        assert part in sent[0].body


def test_the_cancelled_exams_slot_is_free_again(exam_world, exam) -> None:
    client, activity = exam
    assert client.post("/api/professors/me/exams", json=exam_body(exam_world)).status_code == 409

    cancel(client, activity.id)

    assert client.post("/api/professors/me/exams", json=exam_body(exam_world)).status_code == 201


def test_cancelling_twice_is_refused(exam, sent) -> None:
    client, activity = exam
    cancel(client, activity.id)
    sent.clear()

    again = cancel(client, activity.id)

    assert again.status_code == 409 and code(again) == "examCancelled"
    assert sent == []


def test_another_professors_exam_cannot_be_cancelled(db, exam) -> None:
    client, activity = exam
    activity.professor_id = uuid.uuid4()
    db.commit()

    response = cancel(client, activity.id)

    assert response.status_code == 403 and code(response) == "notYourExam"
    assert activity.status == Status.APPROVED


def test_only_an_exam_can_be_cancelled(exam_world, exam) -> None:
    client, _ = exam

    response = cancel(client, exam_world["os_course"].id)

    assert response.status_code == 400 and code(response) == "notAnExam"


def test_an_unknown_exam_is_404(exam) -> None:
    client, _ = exam

    response = cancel(client, uuid.uuid4())

    assert response.status_code == 404 and code(response) == "examNotFound"


def test_a_started_exam_cannot_be_cancelled(exam, monkeypatch, sent) -> None:
    client, activity = exam
    started = datetime.fromisoformat(f"{EXAM_DAY}T08:00").replace(tzinfo=LOCAL_TZ)
    monkeypatch.setattr("app.routers.professors.local_now", lambda: started)

    response = cancel(client, activity.id)

    assert response.status_code == 409 and code(response) == "examStarted"
    assert activity.status == Status.APPROVED and sent == []


def test_only_a_linked_professor_cancels_an_exam(db, exam, monkeypatch) -> None:
    _, activity = exam
    outsider = make_client(db)
    sign_in(db, outsider, monkeypatch, "sub-s", "some.student@ulbsibiu.ro")
    assert cancel(outsider, activity.id).status_code == 403

    user = db.scalar(select(User).where(User.email == "some.student@ulbsibiu.ro"))
    user.role = Role.PROFESSOR
    db.commit()
    unlinked = cancel(outsider, activity.id)

    assert unlinked.status_code == 403 and code(unlinked) == "notLinked"
    outsider.cookies.clear()
    assert cancel(outsider, activity.id).status_code == 401
