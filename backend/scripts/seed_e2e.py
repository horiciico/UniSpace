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
from datetime import UTC, date, datetime, time, timedelta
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


# --- scenarios: extra rows a spec asks for, on top of the base dataset ---------------------------
# All happen on the Wednesday of week 2 ("D"). Rows are written directly: they set the scene.


def _day(weeks: dict[str, date]) -> date:
    return weeks["next"] + timedelta(days=2)


def _activity(db, key, name, kind, room, day, start, end, **more):
    from app import models as m

    priority = m.Priority.EXAM if kind == "EXAM" else m.Priority.COURSE
    db.add(
        m.Activity(
            id=uid(key),
            name=name,
            type=m.ActivityType(kind),
            priority=priority,
            classroom_id=uid("room-" + room),
            day_of_week=day.isoweekday(),
            specific_date=day,
            start_time=start,
            end_time=end,
            **more,
        )
    )
    db.flush()
    return str(uid(key))


def _booking(db, key, title, room, day, start, end, approved=True):
    from app import models as m

    db.add(
        m.Booking(
            id=uid(key),
            user_id=uid("user-student"),
            classroom_id=uid("room-" + room),
            specific_date=day,
            start_time=start,
            end_time=end,
            title=title,
            status=m.BookingStatus.APPROVED if approved else m.BookingStatus.PENDING,
            priority=m.Priority.STUDENT,
        )
    )
    db.flush()
    return str(uid(key))


def _faculty_b_exam(db, weeks) -> str:
    """Faculty B is in its exam session in week 2 while A teaches (D-028), and its exam is held in
    a room of A: the only way a class move can meet an exam."""
    from app import models as m

    db.add(
        m.AcademicPeriod(
            name="Sesiune B E2E",
            faculty_id=uid("fb"),
            type=m.AcademicPeriodType.EXAM_SESSION,
            start_date=weeks["next"],
            end_date=weeks["next"] + timedelta(6),
        )
    )
    exam = _activity(
        db,
        "exam-b",
        "Examen B",
        "EXAM",
        "A102",
        _day(weeks),
        time(10),
        time(11),
        professor_id=uid("prof-b"),
        professor_name="Prof B E2E",
    )
    db.add(m.ActivityGroup(activity_id=uid("exam-b"), group_id=uid("group-E2E-B1")))
    return exam


def _fill(db, room, day, *spans) -> None:
    """Classes that cannot be bumped, with no professor or group to be busy."""
    for start, end in spans:
        _activity(db, f"fill-{room}-{day}-{start}", "Ocupat", "COURSE", room, day, start, end)


WHOLE_DAY = (time(8), time(22))


def cascade(db, weeks) -> dict:
    """The exam can only go to B201, where a student booking sits and can move to another time."""
    day = _day(weeks)
    _fill(db, "A103", day, (time(10), time(11)))
    return {
        "date": day.isoformat(),
        "exam": _faculty_b_exam(db, weeks),
        "booking": _booking(db, "b201", "Club de dezbateri", "B201", day, time(10), time(11)),
    }


def cascade_full(db, weeks) -> dict:
    """As cascade, but the student booking has no other room or time, so it is cancelled."""
    day, after = _day(weeks), _day(weeks) + timedelta(1)
    data = {"date": day.isoformat(), "exam": _faculty_b_exam(db, weeks)}
    _fill(db, "A103", day, WHOLE_DAY)
    # Around the class that moves into A102, 09:40 to 11:10.
    _fill(db, "A102", day, (time(8), time(9, 30)), (time(11, 20), time(22)))
    _fill(db, "B201", day, (time(8), time(10)), (time(11), time(22)))
    for room in ("A102", "A103", "B201"):
        _fill(db, room, after, WHOLE_DAY)
    data["booking"] = _booking(db, "b201", "Club de dezbateri", "B201", day, time(10), time(11))
    return data


def unresolvable(db, weeks) -> dict:
    """Every room the exam could use is taken, that day and the next."""
    day, after = _day(weeks), _day(weeks) + timedelta(1)
    exam = _faculty_b_exam(db, weeks)
    _fill(db, "A103", day, WHOLE_DAY)
    _fill(db, "B201", day, WHOLE_DAY)
    _fill(db, "A102", day, (time(8), time(9, 30)), (time(11, 20), time(22)))
    for room in ("A102", "A103", "B201"):
        _fill(db, room, after, WHOLE_DAY)
    return {"date": day.isoformat(), "exam": exam}


def student_booking(db, weeks) -> dict:
    """An approved student booking on D, 08:00 to 09:30, in A103."""
    day = _day(weeks)
    return {
        "date": day.isoformat(),
        "booking": _booking(db, "a103", "Seara de film", "A103", day, time(8), time(9, 30)),
    }


def pending_booking(db, weeks) -> dict:
    """A student's request on D, 08:00 to 09:30, in A103, waiting for the admin."""
    day = _day(weeks)
    booking = _booking(
        db, "a103", "Seara de film", "A103", day, time(8), time(9, 30), approved=False
    )
    return {"date": day.isoformat(), "booking": booking}


def new_student(db, weeks) -> dict:
    """The student has just signed in for the first time: no faculty and no group (D-022)."""
    from app import models as m

    student = db.get(m.User, uid("user-student"))
    student.faculty_id = None
    student.study_formation_id = None
    return {}


def _exam_week_day(weeks: dict[str, date]) -> date:
    return weeks["exam"] + timedelta(days=2)


def own_exam(db, weeks) -> dict:
    """The professor's exam for A1, on the Wednesday of the exam session."""
    from app import models as m

    day = _exam_week_day(weeks)
    exam = _activity(
        db,
        "own-exam",
        "Algoritmi",
        "EXAM",
        "A103",
        day,
        time(10),
        time(13),
        professor_id=uid("prof"),
        professor_name="Prof E2E",
    )
    db.add(m.ActivityGroup(activity_id=uid("own-exam"), group_id=uid("group-E2E-A1")))
    return {"date": day.isoformat(), "exam": exam}


def exam_over_booking(db, weeks) -> dict:
    """A student booking in A103 during the exam session, where an exam can bump it."""
    day = _exam_week_day(weeks)
    return {
        "date": day.isoformat(),
        "booking": _booking(db, "a103", "Seara de film", "A103", day, time(10), time(11)),
    }


def etl(db, weeks) -> dict:
    """What an import leaves behind, without running one (it would call the university): two pairs
    of imported classes in the same room on Saturday, the real conflict check, and a report."""
    from app import conflicts
    from app import models as m
    from app.planning import local_today
    from etl.summary import summarize

    for key, name, room, start, end in (
        ("sat-1", "Fizica", "A101", time(9, 40), time(11, 10)),
        ("sat-2", "Chimie", "A101", time(9, 40), time(11, 10)),
        ("sat-3", "Istorie", "A102", time(13), time(14, 30)),
        ("sat-4", "Geografie", "A102", time(13), time(14, 30)),
    ):
        db.add(
            m.Activity(
                id=uid(key),
                name=name,
                type=m.ActivityType.COURSE,
                priority=m.Priority.COURSE,
                classroom_id=uid("room-" + room),
                day_of_week=6,
                start_time=start,
                end_time=end,
                planning_time_unit_id=uid("unit-fa"),
                external_id=key,
            )
        )
    db.flush()
    found = conflicts.refresh(db, local_today())
    report = summarize(conflicts=found)
    report["schedule"] = {
        "inserted": 4,
        "updated": 2,
        "unchanged": 7,
        "restored": 0,
        "cancelled": 1,
        "replaced": 0,
        "kept_edited": 0,
        "unread_entries": 0,
        "not_stored": 0,
    }
    db.add(
        m.ImportRun(
            source="panel",
            status="done",
            finished_at=datetime.now(UTC),
            completed=["fa", "fb"],
            result=report,
        )
    )
    return {"conflicts": str(found)}


SCENARIOS = {
    "base": lambda db, weeks: {},
    "cascade": cascade,
    "cascade_full": cascade_full,
    "unresolvable": unresolvable,
    "student_booking": student_booking,
    "pending_booking": pending_booking,
    "new_student": new_student,
    "own_exam": own_exam,
    "exam_over_booking": exam_over_booking,
    "etl": etl,
}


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
        data["scenario"] = SCENARIOS[args.scenario](db, weeks)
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
