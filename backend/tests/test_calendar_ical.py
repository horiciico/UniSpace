"""The iCal export and the live feed (C-013, D-040): /api/calendar/*.

The .ics files are parsed back with the icalendar library. The clock is fixed (TODAY). DB tests run
against the rolled-back `db` fixture (PATTERN-005, PATTERN-006). Dates: the planning unit starts
on Monday 2026-10-05, so Monday 2026-12-14 is week 11 (ODD) and 2026-12-21 is week 12 (EVEN).
"""

import uuid
from collections.abc import Iterator
from datetime import date, time

import pytest
from fastapi.testclient import TestClient
from icalendar import Calendar
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import config
from app.auth import oauth
from app.db import get_db
from app.main import app
from app.models import (
    Activity,
    ActivityException,
    ActivityGroup,
    ActivityType,
    Booking,
    BookingStatus,
    Classroom,
    Faculty,
    Parity,
    PlanningTimeUnit,
    PlanningUnitType,
    Priority,
    Professor,
    Role,
    StudentGroup,
    User,
)

HOST = "unispace-ulbs.duckdns.org"
TODAY = date(2026, 12, 14)


@pytest.fixture(autouse=True)
def fixed_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "APP_BASE_URL", f"https://{HOST}")
    monkeypatch.setattr("app.routers.calendar.local_today", lambda: TODAY)


@pytest.fixture(autouse=True)
def reset_overrides() -> Iterator[None]:
    yield
    app.dependency_overrides.clear()


def make_client(db: Session) -> TestClient:
    """A client with its own session cookie, so several users can be signed in at once."""
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app, base_url="https://testserver")


def sign_in(db: Session, client: TestClient, monkeypatch: pytest.MonkeyPatch, email: str) -> User:
    claims = {
        "sub": f"sub-{email}",
        "email": email,
        "email_verified": True,
        "hd": "ulbsibiu.ro",
        "name": "Test",
    }

    async def fake(request):
        return {"userinfo": claims}

    monkeypatch.setattr(oauth.google, "authorize_access_token", fake)
    client.get("/auth/callback", follow_redirects=False)
    user = db.scalar(select(User).where(User.email == email))
    user.role = Role.STUDENT
    db.flush()
    return user


@pytest.fixture
def world(db: Session) -> dict:
    """A faculty, its unit, a group, two rooms and a weekly Monday 10-12 course of the group."""
    tag = uuid.uuid4().hex[:8]
    faculty = Faculty(code=f"i{tag}", name="Facultatea ICS")
    db.add(faculty)
    db.flush()
    unit = PlanningTimeUnit(
        faculty_id=faculty.id,
        external_id=1,
        year=2026,
        name="Semestrul 1",
        type=PlanningUnitType.SEMESTER,
        start_date=date(2026, 10, 5),
        end_date=date(2027, 1, 31),
    )
    group = StudentGroup(name=f"G-{tag}", external_id=int(tag, 16) % 2_000_000_000)
    room = Classroom(
        name=f"A-{tag}",
        capacity=30,
        faculty_id=faculty.id,
        external_id=f"a-{tag}",
        access_notes="Cheia la portar",
        equipment_notes="12 PC-uri",
    )
    other_room = Classroom(
        name=f"B-{tag}", capacity=30, faculty_id=faculty.id, external_id=f"b-{tag}"
    )
    db.add_all([unit, group, room, other_room])
    db.flush()

    def activity(name: str, **kw) -> Activity:
        values = dict(
            name=name,
            type=ActivityType.COURSE,
            priority=Priority.COURSE,
            classroom_id=room.id,
            day_of_week=1,
            start_time=time(10, 0),
            end_time=time(12, 0),
            parity=Parity.ALL,
            planning_time_unit_id=unit.id,
            professor_name="Ion Popescu",
            external_id=f"{name}-{uuid.uuid4().hex[:6]}-{tag}",
        )
        values.update(kw)
        row = Activity(**values)
        db.add(row)
        db.flush()
        db.add(ActivityGroup(activity_id=row.id, group_id=group.id))
        db.flush()
        return row

    return {
        "tag": tag,
        "faculty": faculty,
        "unit": unit,
        "group": group,
        "room": room,
        "other_room": other_room,
        "activity": activity,
    }


@pytest.fixture
def student(db: Session, world: dict, monkeypatch: pytest.MonkeyPatch):
    """A signed-in student of the world's faculty and group, and their client."""
    client = make_client(db)
    user = sign_in(db, client, monkeypatch, f"student-{world['tag']}@ulbsibiu.ro")
    user.faculty_id = world["faculty"].id
    user.study_formation_id = world["group"].id
    db.flush()
    return user, client


def booking(db: Session, user: User, world: dict, **kw) -> Booking:
    values = dict(
        user_id=user.id,
        classroom_id=world["room"].id,
        specific_date=date(2026, 12, 15),
        start_time=time(14, 0),
        end_time=time(16, 0),
        title="Study group",
        status=BookingStatus.APPROVED,
    )
    values.update(kw)
    row = Booking(**values)
    db.add(row)
    db.flush()
    return row


def events(response) -> list:
    assert response.status_code == 200, response.text
    return [c for c in Calendar.from_ical(response.content).walk("VEVENT")]


def export(client: TestClient, start: str, end: str, **params):
    return client.get(
        "/api/calendar/export.ics", params={"start_date": start, "end_date": end, **params}
    )


# ---------- the file ----------


def test_the_download_is_a_calendar_file_with_its_metadata(db, world, student) -> None:
    world["activity"]("Algebra")
    _, client = student

    response = export(client, "2026-12-14", "2026-12-14")

    assert response.headers["content-type"] == "text/calendar; charset=utf-8"
    assert (
        response.headers["content-disposition"] == 'attachment; filename="unispace-timetable.ics"'
    )
    calendar = Calendar.from_ical(response.content)
    assert calendar["VERSION"] == "2.0"
    assert calendar["PRODID"]
    assert calendar["X-WR-CALNAME"] == "UniSpace Timetable"
    assert calendar["X-WR-TIMEZONE"] == "Europe/Bucharest"
    [event] = events(response)
    assert event["SUMMARY"] == "Algebra"
    assert event["LOCATION"] == f"{world['room'].name} (Cheia la portar)"
    description = str(event["DESCRIPTION"])
    assert "Ion Popescu" in description and world["group"].name in description
    assert "12 PC-uri" in description
    assert event["DTSTAMP"] is not None and event["UID"]


def test_times_are_in_bucharest_time_across_the_clock_change(db, world, student) -> None:
    world["activity"]("Algebra")
    _, client = student

    found = events(export(client, "2026-10-19", "2026-11-02"))

    starts = {e["DTSTART"].dt.date(): e["DTSTART"].dt for e in found}
    assert all(str(start.tzinfo) == "Europe/Bucharest" for start in starts.values())
    assert (
        starts[date(2026, 10, 19)].hour == 10
        and starts[date(2026, 10, 19)].utcoffset().total_seconds() == 3 * 3600
    )
    assert (
        starts[date(2026, 11, 2)].hour == 10
        and starts[date(2026, 11, 2)].utcoffset().total_seconds() == 2 * 3600
    )
    assert found[0]["DTEND"].dt.hour == 12


def test_uids_are_stable_and_name_the_class_and_the_day(db, world, student) -> None:
    algebra = world["activity"]("Algebra")
    _, client = student

    first = {str(e["UID"]) for e in events(export(client, "2026-12-14", "2026-12-21"))}
    again = {str(e["UID"]) for e in events(export(client, "2026-12-14", "2026-12-21"))}

    assert first == again
    assert first == {
        f"class-{algebra.id}-2026-12-14@{HOST}",
        f"class-{algebra.id}-2026-12-21@{HOST}",
    }


# ---------- which days and which classes ----------


def test_only_the_days_in_the_range_are_included_and_parity_is_respected(
    db, world, student
) -> None:
    world["activity"]("Odd weeks", parity=Parity.ODD)
    _, client = student

    found = events(export(client, "2026-12-14", "2026-12-28"))

    # 12-21 is an even week, so it is skipped; 12-28 is odd again.
    assert [e["DTSTART"].dt.date() for e in found] == [date(2026, 12, 14), date(2026, 12, 28)]
    assert events(export(client, "2026-12-15", "2026-12-20")) == []


def test_one_off_and_other_groups_classes(db, world, student) -> None:
    world["activity"]("One-off", specific_date=date(2026, 12, 16), day_of_week=3)
    stranger = Activity(
        name="Not mine",
        type=ActivityType.COURSE,
        priority=Priority.COURSE,
        classroom_id=world["room"].id,
        day_of_week=1,
        start_time=time(8, 0),
        end_time=time(10, 0),
        parity=Parity.ALL,
        planning_time_unit_id=world["unit"].id,
        external_id=f"x-{world['tag']}",
    )
    db.add(stranger)
    db.flush()
    _, client = student

    found = events(export(client, "2026-12-14", "2026-12-20"))

    assert [str(e["SUMMARY"]) for e in found] == ["One-off"]


# ---------- the changes ----------


def test_a_cancelled_class_is_left_out_and_a_moved_one_has_its_new_time(db, world, student) -> None:
    algebra = world["activity"]("Algebra")
    db.add_all(
        [
            ActivityException(
                activity_id=algebra.id, original_date=date(2026, 12, 21), is_cancelled=True
            ),
            ActivityException(
                activity_id=algebra.id,
                original_date=date(2026, 12, 28),
                new_date=date(2026, 12, 29),
                new_start_time=time(14, 0),
                new_end_time=time(16, 0),
            ),
        ]
    )
    db.flush()
    _, client = student

    found = events(export(client, "2026-12-14", "2026-12-30"))

    by_day = {e["DTSTART"].dt.date(): e for e in found}
    assert set(by_day) == {date(2026, 12, 14), date(2026, 12, 29)}
    assert by_day[date(2026, 12, 29)]["DTSTART"].dt.hour == 14
    assert by_day[date(2026, 12, 29)]["DTEND"].dt.hour == 16


def test_a_class_moved_to_another_room_shows_that_room(db, world, student) -> None:
    algebra = world["activity"]("Algebra")
    db.add(
        ActivityException(
            activity_id=algebra.id, original_date=date(2026, 12, 14), is_cancelled=True
        )
    )
    world["activity"](
        "Algebra",
        specific_date=date(2026, 12, 14),
        classroom_id=world["other_room"].id,
        start_time=time(12, 0),
        end_time=time(14, 0),
    )
    db.flush()
    _, client = student

    [event] = events(export(client, "2026-12-14", "2026-12-14"))

    assert str(event["LOCATION"]) == world["other_room"].name
    assert event["DTSTART"].dt.hour == 12


# ---------- the user's own bookings ----------


def test_own_approved_bookings_are_included_with_a_prefix(db, world, student) -> None:
    user, client = student
    mine = booking(db, user, world)
    booking(db, user, world, title="Waiting", status=BookingStatus.PENDING)
    booking(db, user, world, title="Cancelled", status=BookingStatus.CANCELLED)
    someone = User(email=f"o-{world['tag']}@ulbsibiu.ro", name="O", role=Role.STUDENT)
    db.add(someone)
    db.flush()
    booking(db, someone, world, title="Not mine")

    found = events(export(client, "2026-12-14", "2026-12-20"))

    [event] = found
    assert str(event["SUMMARY"]) == f"[Booking] Room {world['room'].name} - Study group"
    assert str(event["UID"]) == f"booking-{mine.id}@{HOST}"
    assert str(event["LOCATION"]).startswith(world["room"].name)
    assert event["DTSTART"].dt.hour == 14


def test_bookings_can_be_left_out(db, world, student) -> None:
    user, client = student
    booking(db, user, world)

    assert events(export(client, "2026-12-14", "2026-12-20", include_bookings="false")) == []


# ---------- the request ----------


def test_the_download_needs_a_sign_in_and_a_group_and_a_sane_range(db, world, student) -> None:
    anonymous = make_client(db)
    assert export(anonymous, "2026-12-14", "2026-12-20").status_code == 401

    user, client = student
    assert export(client, "2026-12-20", "2026-12-14").status_code == 400
    assert export(client, "2026-01-01", "2027-06-01").status_code == 400

    user.study_formation_id = None
    db.flush()
    assert export(client, "2026-12-14", "2026-12-20").status_code == 400
    named = export(client, "2026-12-14", "2026-12-20", group_id=str(world["group"].id))
    assert named.status_code == 200
    assert export(client, "2026-12-14", "2026-12-20", group_id=str(uuid.uuid4())).status_code == 404


def test_a_room_can_be_exported_instead_of_the_group(db, world, student) -> None:
    world["activity"]("Algebra")
    _, client = student

    found = events(export(client, "2026-12-14", "2026-12-14", room_id=str(world["other_room"].id)))
    assert found == []
    found = events(export(client, "2026-12-14", "2026-12-14", room_id=str(world["room"].id)))
    assert [str(e["SUMMARY"]) for e in found] == ["Algebra"]


# ---------- the personal link ----------


def test_the_token_is_made_on_first_use_and_then_kept(db, world, student) -> None:
    user, client = student

    first = client.get("/api/calendar/ical-token").json()
    again = client.get("/api/calendar/ical-token").json()

    assert first == again
    assert len(first["token"]) >= 32 and "/" not in first["token"]
    assert first["url"] == f"https://{HOST}/api/calendar/feed/{first['token']}.ics"
    db.refresh(user)
    assert user.ical_token == first["token"]
    assert make_client(db).get("/api/calendar/ical-token").status_code == 401


def test_regenerating_replaces_the_link_and_the_old_one_stops_working(db, world, student) -> None:
    _, client = student
    old = client.get("/api/calendar/ical-token").json()

    new = client.post("/api/calendar/ical-token/regenerate").json()

    assert new["token"] != old["token"]
    anonymous = make_client(db)
    assert anonymous.get(f"/api/calendar/feed/{old['token']}.ics").status_code == 404
    assert anonymous.get(f"/api/calendar/feed/{new['token']}.ics").status_code == 200
    assert make_client(db).post("/api/calendar/ical-token/regenerate").status_code == 401


# ---------- the feed ----------


def test_the_feed_needs_no_sign_in_and_is_not_cached(db, world, student) -> None:
    user, client = student
    world["activity"]("Algebra")
    booking(db, user, world)
    token = client.get("/api/calendar/ical-token").json()["token"]

    response = make_client(db).get(f"/api/calendar/feed/{token}.ics")

    assert response.status_code == 200
    assert response.headers["content-type"] == "text/calendar; charset=utf-8"
    assert response.headers["cache-control"] == "no-cache, must-revalidate"
    assert "content-disposition" not in response.headers
    summaries = {str(e["SUMMARY"]) for e in events(response)}
    assert (
        "Algebra" in summaries and f"[Booking] Room {world['room'].name} - Study group" in summaries
    )


def test_the_feed_window_runs_from_a_week_ago_to_sixty_days_ahead(db, world, student) -> None:
    world["activity"]("Algebra")
    _, client = student
    token = client.get("/api/calendar/ical-token").json()["token"]

    days = {
        e["DTSTART"].dt.date()
        for e in events(make_client(db).get(f"/api/calendar/feed/{token}.ics"))
    }

    assert min(days) == date(2026, 12, 7)  # 7 days before TODAY (a Monday)
    assert max(days) == date(
        2027, 1, 25
    )  # the last Monday within TODAY + 60 days (2027-02-12), inside the unit
    assert date(2026, 11, 30) not in days


def test_an_unknown_token_is_not_found(db, world, student) -> None:
    anonymous = make_client(db)
    assert anonymous.get("/api/calendar/feed/not-a-token.ics").status_code == 404
    assert anonymous.get("/api/calendar/feed/.ics").status_code == 404


# ---------- the current semester (for the page's "Current semester" choice) ----------


def test_the_semester_is_the_unit_of_the_students_faculty_that_covers_today(
    db, world, student
) -> None:
    user, client = student

    found = client.get("/api/calendar/semester").json()

    assert found == {"start_date": "2026-10-05", "end_date": "2027-01-31"}
    user.faculty_id = None
    db.flush()
    assert client.get("/api/calendar/semester").json() == {"start_date": None, "end_date": None}
    assert make_client(db).get("/api/calendar/semester").status_code == 401


def test_there_is_no_semester_when_none_covers_today(db, world, student, monkeypatch) -> None:
    _, client = student
    monkeypatch.setattr("app.routers.calendar.local_today", lambda: date(2027, 6, 1))

    assert client.get("/api/calendar/semester").json() == {"start_date": None, "end_date": None}


# ---------- a professor's own timetable ----------


@pytest.fixture
def professor(db: Session, world: dict, monkeypatch: pytest.MonkeyPatch):
    """A signed-in professor linked to a ULBS professor row, with one class of their own (and the
    world's group class of another teacher), and their client."""
    client = make_client(db)
    email = f"prof-{world['tag']}@ulbsibiu.ro"
    user = sign_in(db, client, monkeypatch, email)
    user.role = Role.PROFESSOR
    row = Professor(id=uuid.uuid4(), name="Ana Ionescu", email=email)
    db.add(row)
    db.flush()
    mine = world["activity"]("Databases", professor_id=row.id, professor_name="Ana Ionescu")
    world["activity"]("Someone else's")
    return user, client, mine


def test_a_professor_downloads_their_own_classes_by_default(db, world, professor) -> None:
    user, client, mine = professor

    found = events(export(client, "2026-12-14", "2026-12-14"))

    assert [str(e["SUMMARY"]) for e in found] == ["Databases"]
    assert str(found[0]["UID"]) == f"class-{mine.id}-2026-12-14@{HOST}"
    assert "Teacher: Ana Ionescu" in str(found[0]["DESCRIPTION"])


def test_a_professors_changes_and_bookings_are_applied_too(db, world, professor) -> None:
    user, client, mine = professor
    db.add(
        ActivityException(activity_id=mine.id, original_date=date(2026, 12, 21), is_cancelled=True)
    )
    booking(db, user, world)

    found = events(export(client, "2026-12-14", "2026-12-22"))

    summaries = sorted(str(e["SUMMARY"]) for e in found)
    assert summaries == sorted(["Databases", f"[Booking] Room {world['room'].name} - Study group"])


def test_a_professor_gets_a_feed_of_their_own_classes(db, world, professor) -> None:
    _, client, _ = professor
    token = client.get("/api/calendar/ical-token").json()["token"]

    summaries = {
        str(e["SUMMARY"]) for e in events(make_client(db).get(f"/api/calendar/feed/{token}.ics"))
    }

    assert summaries == {"Databases"}


def test_a_professor_not_in_the_list_gets_only_their_bookings(
    db, world, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = make_client(db)
    user = sign_in(db, client, monkeypatch, f"nolink-{world['tag']}@ulbsibiu.ro")
    user.role = Role.PROFESSOR
    booking(db, user, world)
    db.flush()

    found = events(export(client, "2026-12-14", "2026-12-20"))

    assert [str(e["SUMMARY"]).startswith("[Booking]") for e in found] == [True]
