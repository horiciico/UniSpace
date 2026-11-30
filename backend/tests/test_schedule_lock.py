"""Every write that checks for a clash holds the schedule lock while it checks, so two requests at
once cannot both pass (D-030). Seen from a second connection, which cannot take the lock.

DB tests: they need PostgreSQL (compose `db`); see conftest.py.
"""

from datetime import time

import pytest
from sqlalchemy import func, select

from app import exams, moves
from app.db import engine
from app.models import Role
from app.planning import SCHEDULE_LOCK
from app.routers import admin_bookings, bookings
from tests.test_academic_calendar_faculty import make_room
from tests.test_admin_bookings import booking
from tests.test_admin_bookings import make_client as admin_client
from tests.test_admin_bookings import sign_in as admin_sign_in
from tests.test_professor_exams import body as exam_body
from tests.test_professor_exams import (
    client_signed_in,  # noqa: F401
    fixed_today,  # noqa: F401
    reset_overrides,  # noqa: F401
    world,  # noqa: F401
)
from tests.test_professor_move import move, move_body


def lock_is_held() -> bool:
    with engine.connect() as other, other.begin():
        return not other.scalar(select(func.pg_try_advisory_xact_lock(SCHEDULE_LOCK)))


def watch(monkeypatch: pytest.MonkeyPatch, module, name: str) -> list[bool]:
    """Records, at each call of the module's clash check, whether the lock was held."""
    seen: list[bool] = []
    check = getattr(module, name)

    def probe(*args, **kwargs):
        seen.append(lock_is_held())
        return check(*args, **kwargs)

    monkeypatch.setattr(module, name, probe)
    return seen


def test_scheduling_an_exam_holds_the_lock(
    world,  # noqa: F811
    client_signed_in,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen = watch(monkeypatch, exams, "slot_clashes")

    response = client_signed_in.post("/api/professors/me/exams", json=exam_body(world))

    assert response.status_code == 201, response.text
    assert seen == [True]


def test_moving_a_class_holds_the_lock(
    world,  # noqa: F811
    client_signed_in,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen = watch(monkeypatch, moves, "slot_clashes")

    response = move(client_signed_in, world["os_course"], move_body(world["room_b"]))

    assert response.status_code == 200, response.text
    assert seen == [True]


def test_creating_a_booking_holds_the_lock(db, monkeypatch: pytest.MonkeyPatch) -> None:
    room = make_room(db, None)
    room.is_bookable = True
    db.flush()
    client = admin_client(db)
    admin_sign_in(db, client, monkeypatch, "sub-lk-a", "lk.a@ulbsibiu.ro", Role.ADMIN)
    seen = watch(monkeypatch, bookings, "clash")

    response = client.post(
        "/api/bookings",
        json={
            "classroom_id": str(room.id),
            "specific_date": "2027-03-02",
            "start_time": "08:00",
            "end_time": "09:30",
            "title": "Lock",
        },
    )

    assert response.status_code == 201, response.text
    assert seen == [True]


def test_approving_a_booking_holds_the_lock(db, monkeypatch: pytest.MonkeyPatch) -> None:
    client = admin_client(db)
    user = admin_sign_in(db, client, monkeypatch, "sub-lk", "lk@ulbsibiu.ro")
    admin = admin_client(db)
    admin_sign_in(db, admin, monkeypatch, "sub-lk-b", "lk.b@ulbsibiu.ro", Role.ADMIN)
    row = booking(db, user, make_room(db, None), start_time=time(8, 0), end_time=time(9, 30))
    seen = watch(monkeypatch, admin_bookings, "clash")

    response = admin.post(f"/api/admin/bookings/{row.id}/decision", json={"decision": "approve"})

    assert response.status_code == 200, response.text
    assert seen == [True]
