"""The guards and helpers of the E2E seed (D-038). Seeding itself runs only on the E2E stack."""

import os
import subprocess
import sys
from datetime import date

import pytest
from fastapi.testclient import TestClient

from app import config
from app.db import get_db
from app.main import app
from app.models import Role, User
from scripts import seed_e2e

URL = "postgresql+psycopg://user:secret@db:5432/"


@pytest.mark.parametrize("name", ["unispace_e2e", "anything_test", "unispace_e2e?sslmode=disable"])
def test_accepts_a_throwaway_database(name) -> None:
    seed_e2e.check_url(URL + name)


@pytest.mark.parametrize("name", ["unispace", "unispace_e2e_old", "test_unispace", "e2e", ""])
def test_refuses_any_other_database_without_naming_the_password(name) -> None:
    with pytest.raises(SystemExit) as refused:
        seed_e2e.check_url(URL + name)

    assert "secret" not in str(refused.value)


@pytest.mark.parametrize(
    "env",
    [
        {"E2E_MODE": "1"},  # no E2E_DATABASE_URL: DATABASE_URL is never used instead
        {"E2E_MODE": "1", "E2E_DATABASE_URL": URL + "unispace"},
        {"E2E_DATABASE_URL": URL + "unispace_e2e"},  # not in E2E mode
    ],
)
def test_main_stops_before_it_touches_anything(monkeypatch, env) -> None:
    for name in ("E2E_MODE", "E2E_DATABASE_URL"):
        monkeypatch.delenv(name, raising=False)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    before = os.environ["DATABASE_URL"]

    with pytest.raises(SystemExit):
        seed_e2e.main([])

    assert os.environ["DATABASE_URL"] == before


@pytest.mark.parametrize("today", [date(2026, 11, 30), date(2026, 12, 3), date(2026, 12, 6)])
def test_the_calendar_is_anchored_to_the_week_of_today(today) -> None:
    weeks = seed_e2e.plan_weeks(today)

    assert weeks == {
        "teaching": date(2026, 11, 30),
        "next": date(2026, 12, 7),
        "exam": date(2026, 12, 14),
        "holiday": date(2026, 12, 21),
        "free": date(2027, 1, 18),
    }


def test_a_minted_cookie_signs_its_user_in(db) -> None:
    user = User(email="cookie@e2e.local", name="Cookie", role=Role.STUDENT_ORG)
    db.add(user)
    db.commit()
    app.dependency_overrides[get_db] = lambda: db
    try:
        client = TestClient(app)
        client.cookies.set("session", seed_e2e.session_cookie(user.id, config.SESSION_SECRET_KEY))

        answer = client.get("/auth/me")
    finally:
        app.dependency_overrides.clear()

    assert answer.status_code == 200
    assert answer.json()["email"] == "cookie@e2e.local"


@pytest.mark.parametrize(("mode", "expected"), [("1", "console"), ("", "smtp")])
def test_e2e_mode_never_sends_real_email(mode, expected) -> None:
    shown = subprocess.run(
        [sys.executable, "-c", "from app import config; print(config.EMAIL_BACKEND)"],
        env={**os.environ, "EMAIL_BACKEND": "smtp", "E2E_MODE": mode},
        capture_output=True,
        text=True,
        check=True,
    )

    assert shown.stdout.strip() == expected
