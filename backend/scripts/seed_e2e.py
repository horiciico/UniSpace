"""Resets and seeds the end-to-end test database (D-038). Run inside the E2E stack:

    docker compose -f docker-compose.e2e.yml exec -T backend python scripts/seed_e2e.py

It uses only E2E_DATABASE_URL, refuses a database whose name does not end in _e2e or _test, and
needs E2E_MODE=1. It migrates, empties every table and loads a fixed dataset whose dates start at
the week of today. The last line it prints is JSON: the dates, ids and session cookies of the tests.
"""

import argparse
import base64
import json
import os
import sys
import uuid
from datetime import date, time, timedelta
from pathlib import Path
from urllib.parse import urlsplit

from itsdangerous import TimestampSigner

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

ADMIN_EMAIL = "admin@e2e.local"
PROFESSOR_EMAIL = "prof@e2e.local"


def check_url(url: str) -> None:
    """Stops unless the database is a throwaway one. The message never holds the password."""
    name = urlsplit(url).path.rsplit("/", 1)[-1]
    if not name.endswith(("_e2e", "_test")):
        raise SystemExit(f"Refusing the database {name!r}: its name must end in _e2e or _test.")


def plan_weeks(today: date) -> dict[str, date]:
    """The Mondays the tests use. Weeks 1 and 2 teach, 3 is the exam session, 4 a holiday."""
    monday = today - timedelta(days=today.weekday())
    offsets = {"teaching": 0, "next": 1, "exam": 2, "holiday": 3, "free": 7}
    return {name: monday + timedelta(weeks=weeks) for name, weeks in offsets.items()}


def session_cookie(user_id: uuid.UUID, secret: str) -> str:
    """The `session` cookie the app signs at sign-in (Starlette's SessionMiddleware)."""
    data = base64.b64encode(json.dumps({"user_id": str(user_id)}).encode("utf-8"))
    return TimestampSigner(secret).sign(data).decode("utf-8")


def uid(name: str) -> uuid.UUID:
    """A fixed id, so cookies and tests keep working across resets."""
    return uuid.uuid5(uuid.NAMESPACE_URL, "unispace-e2e/" + name)


def seed(db, weeks: dict[str, date]) -> dict:
    """The base dataset. Returns the ids the tests need, by name."""
    from app import models as m

    def add(row):
        db.add(row)
        db.flush()
        return row

    faculties = {
        key: add(m.Faculty(id=uid(key), code=key, name=name))
        for key, name in (("fa", "Facultatea A (E2E)"), ("fb", "Facultatea B (E2E)"))
    }
    units = {
        key: add(
            m.PlanningTimeUnit(
                id=uid("unit-" + key),
                faculty_id=faculty.id,
                external_id=number,
                year=weeks["teaching"].year,
                name="Semestru E2E",
                type=m.PlanningUnitType.SEMESTER,
                start_date=weeks["teaching"],
                end_date=weeks["teaching"] + timedelta(weeks=20),
                is_current=True,
            )
        )
        for number, (key, faculty) in enumerate(faculties.items(), start=1)
    }
    rooms = {
        name: add(
            m.Classroom(
                id=uid("room-" + name),
                name=name,
                faculty_id=faculties[faculty].id,
                capacity=capacity,
                has_projector=projector,
                is_bookable=bookable,
            )
        )
        for name, faculty, capacity, projector, bookable in (
            ("A101", "fa", 30, False, True),
            ("A102", "fa", 60, True, True),
            ("A103", "fa", 100, True, True),
            ("fara sala", "fa", None, None, False),
            ("B201", "fb", 60, True, True),
        )
    }
    groups = {
        name: add(m.StudentGroup(id=uid("group-" + name), name=name))
        for name in ("E2E-A1", "E2E-A2", "E2E-B1")
    }
    professors = {
        key: add(m.Professor(id=uid(key), name=name, email=email))
        for key, name, email in (
            ("prof", "Prof E2E", PROFESSOR_EMAIL),
            ("prof-b", "Prof B E2E", "profb@e2e.local"),
        )
    }
    users = {
        key: add(m.User(id=uid("user-" + key), email=email, name=name, role=role, **more))
        for key, email, name, role, more in (
            ("admin", ADMIN_EMAIL, "Admin E2E", m.Role.ADMIN, {}),
            (
                "professor",
                PROFESSOR_EMAIL,
                "Prof E2E",
                m.Role.PROFESSOR,
                {"professor_id": professors["prof"].id},
            ),
            ("student_org", "org@e2e.local", "Org E2E", m.Role.STUDENT_ORG, {}),
            (
                "student",
                "student@e2e.local",
                "Student E2E",
                m.Role.STUDENT,
                {
                    "faculty_id": faculties["fa"].id,
                    "study_formation_id": groups["E2E-A1"].id,
                },
            ),
        )
    }
    for name, kind, first, last in (
        ("Predare E2E", m.AcademicPeriodType.TEACHING, weeks["teaching"], weeks["next"]),
        ("Sesiune E2E", m.AcademicPeriodType.EXAM_SESSION, weeks["exam"], weeks["exam"]),
        ("Vacanta E2E", m.AcademicPeriodType.HOLIDAY, weeks["holiday"], weeks["holiday"]),
    ):
        add(m.AcademicPeriod(name=name, type=kind, start_date=first, end_date=last + timedelta(6)))

    # (key, subject, faculty, professor, group, room, weekday, start, end)
    classes = (
        ("algo-a1", "Algoritmi", "fa", "prof", "E2E-A1", "A101", 1, time(8), time(9, 30)),
        ("algo-a2", "Algoritmi", "fa", "prof", "E2E-A2", "A102", 2, time(9, 40), time(11, 10)),
        # Gives Faculty B a study formation; late on Friday, out of the way of the tests.
        ("drept-b1", "Drept", "fb", "prof-b", "E2E-B1", "B201", 5, time(19, 40), time(21, 10)),
    )
    for key, subject, faculty, professor, group, room, weekday, start, end in classes:
        add(
            m.Activity(
                id=uid(key),
                name=subject,
                type=m.ActivityType.COURSE,
                priority=m.Priority.COURSE,
                classroom_id=rooms[room].id,
                day_of_week=weekday,
                start_time=start,
                end_time=end,
                parity=m.Parity.ALL,
                professor_id=professors[professor].id,
                professor_name=professors[professor].name,
                planning_time_unit_id=units[faculty].id,
                external_id=key,
            )
        )
        add(m.ActivityGroup(activity_id=uid(key), group_id=groups[group].id))

    def ids(rows: dict) -> dict:
        return {key: str(row.id) for key, row in rows.items()}

    return {
        "faculties": ids(faculties),
        "rooms": ids(rooms),
        "groups": ids(groups),
        "users": ids(users),
        "classes": {row[0]: str(uid(row[0])) for row in classes},
    }


# Extra rows a spec asks for, on top of the base dataset.
SCENARIOS = {"base": lambda db, weeks, ids: None}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", choices=sorted(SCENARIOS), default="base")
    args = parser.parse_args(argv)
    url = os.environ.get("E2E_DATABASE_URL", "")
    if os.environ.get("E2E_MODE") != "1":
        raise SystemExit("Set E2E_MODE=1: this script empties a database.")
    check_url(url)
    # Before any import of the app: its engine and Alembic read DATABASE_URL.
    os.environ["DATABASE_URL"] = url

    from alembic.config import Config
    from sqlalchemy import text
    from sqlalchemy.orm import Session

    from alembic import command
    from app import config
    from app.db import Base, engine
    from app.planning import local_today

    check_url(engine.url.render_as_string(hide_password=True))
    os.chdir(BACKEND)
    command.upgrade(Config("alembic.ini"), "head")
    weeks = plan_weeks(local_today())
    with Session(engine) as db:
        tables = ", ".join(f'"{table.name}"' for table in Base.metadata.sorted_tables)
        db.execute(text(f"TRUNCATE TABLE {tables} RESTART IDENTITY CASCADE"))
        data = seed(db, weeks)
        SCENARIOS[args.scenario](db, weeks, data)
        db.commit()
    data["today"] = local_today().isoformat()
    data["weeks"] = {name: day.isoformat() for name, day in weeks.items()}
    data["cookies"] = {
        role: session_cookie(uuid.UUID(user_id), config.SESSION_SECRET_KEY)
        for role, user_id in data["users"].items()
    }
    print(json.dumps(data))


if __name__ == "__main__":
    main()
