"""The cascading availability of a day for a professor and groups.

Endpoint: GET /api/professors/me/availability.

Modules are the university's 90-minute modules (planning.MODULES). A module is unavailable when the
professor or any requested group has an occurrence in it (planning.occurrences: parity, exceptions,
cancellations, moves). `exclude_activity_id` drops that activity's occurrence on `date` only.
Free classrooms: bookable rooms with no occurrence and no approved booking in the module.

Week 7 (2026-11-16, Monday) is ODD; 2026-11-23 (Monday) is EVEN. The unit starts 2026-10-05.
"""

import uuid
from collections.abc import Iterator
from datetime import date, time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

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
    Status,
    StudentGroup,
    User,
)
from app.planning import MODULES, hhmm

MON = "2026-11-16"  # Monday, week 7 (ODD)
MON_EVEN = "2026-11-23"  # Monday, week 8 (EVEN)
TUE = "2026-11-17"

# Module start/end times as the API prints them.
M0 = (time(8, 0), time(9, 30))
M1 = (time(9, 40), time(11, 10))
M2 = (time(11, 20), time(12, 50))


@pytest.fixture(autouse=True)
def reset_overrides() -> Iterator[None]:
    yield
    app.dependency_overrides.clear()


def make_client(db: Session) -> TestClient:
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app, base_url="https://testserver")


def sign_in(
    db: Session,
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    sub: str,
    email: str,
    role: Role,
) -> User:
    claims = {
        "sub": sub,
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
    user.role = role
    db.flush()
    return user


@pytest.fixture
def world(db: Session) -> dict:
    tag = uuid.uuid4().hex[:8]
    faculty = Faculty(code=f"v{tag}", name="Facultatea de Test")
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
    db.add(unit)
    db.flush()

    def room(label: str, **kw) -> Classroom:
        values = dict(
            name=f"{label}-{tag}",
            capacity=30,
            faculty_id=faculty.id,
            external_id=f"{label}-{tag}",
            is_bookable=True,
        )
        values.update(kw)
        return Classroom(**values)

    room_a = room("A")
    room_b = room("B")
    room_off = room("OFF", is_bookable=False)
    db.add_all([room_a, room_b, room_off])
    db.flush()

    group_a = StudentGroup(name=f"GA-{tag}", external_id=int(tag, 16) % 2_000_000_000)
    group_b = StudentGroup(name=f"GB-{tag}", external_id=(int(tag, 16) + 1) % 2_000_000_000)
    db.add_all([group_a, group_b])
    db.flush()

    ulbs_id = uuid.uuid4()
    email = f"prof.{tag}@ulbsibiu.ro"
    db.add(Professor(id=ulbs_id, name=f"Prof {tag}", email=email))
    db.flush()

    def weekly(
        name: str,
        span: tuple[time, time],
        *,
        professor: uuid.UUID | None = None,
        room: Classroom = room_a,
        parity: Parity = Parity.ALL,
        groups: tuple[StudentGroup, ...] = (),
        status: Status = Status.APPROVED,
    ) -> Activity:
        activity = Activity(
            name=name,
            type=ActivityType.COURSE,
            priority=Priority.COURSE,
            classroom_id=room.id,
            day_of_week=1,
            start_time=span[0],
            end_time=span[1],
            parity=parity,
            planning_time_unit_id=unit.id,
            external_id=f"{name}-{tag}-{uuid.uuid4().hex[:6]}",
            professor_id=professor or uuid.uuid4(),
            professor_name=f"Someone {tag}",
            status=status,
        )
        db.add(activity)
        db.flush()
        for group in groups:
            db.add(ActivityGroup(activity_id=activity.id, group_id=group.id))
        db.flush()
        return activity

    def one_off(
        name: str,
        on: date,
        span: tuple[time, time],
        *,
        professor: uuid.UUID | None = None,
        room: Classroom = room_a,
    ) -> Activity:
        activity = Activity(
            name=name,
            type=ActivityType.EXAM,
            priority=Priority.EXAM,
            classroom_id=room.id,
            day_of_week=on.isoweekday(),
            start_time=span[0],
            end_time=span[1],
            parity=Parity.ALL,
            specific_date=on,
            professor_id=professor or uuid.uuid4(),
            professor_name=f"Someone {tag}",
        )
        db.add(activity)
        db.flush()
        return activity

    return {
        "faculty": faculty,
        "email": email,
        "ulbs_id": ulbs_id,
        "room_a": room_a,
        "room_b": room_b,
        "room_off": room_off,
        "group_a": group_a,
        "group_b": group_b,
        "other": uuid.uuid4(),
        "weekly": weekly,
        "one_off": one_off,
        "db": db,
    }


def get_day(client: TestClient, day: str, **params) -> dict:
    response = client.get("/api/professors/me/availability", params={"date": day, **params})
    assert response.status_code == 200, response.text
    return response.json()


def module_at(body: dict, start: time) -> dict:
    return next(m for m in body["modules"] if m["start_time"] == hhmm(start))


def room_ids(module: dict) -> set[str]:
    return {room["id"] for room in module["free_classrooms"]}


def signed_in_professor(db, client, monkeypatch, world) -> None:
    sign_in(db, client, monkeypatch, "sub-1", world["email"], Role.PROFESSOR)


# --- the grid -------------------------------------------------------------------------------


def test_the_day_has_the_eight_planning_modules(db, world, monkeypatch) -> None:
    client = make_client(db)
    signed_in_professor(db, client, monkeypatch, world)

    body = get_day(client, MON)

    assert body["date"] == MON
    assert [(m["start_time"], m["end_time"]) for m in body["modules"]] == [
        (hhmm(start), hhmm(end)) for start, end in MODULES
    ]
    assert body["modules"][0]["start_time"] == "08:00"
    assert body["modules"][-1]["end_time"] == "21:10"


def test_an_empty_day_has_every_module_available_and_every_room_free(
    db, world, monkeypatch
) -> None:
    client = make_client(db)
    signed_in_professor(db, client, monkeypatch, world)

    body = get_day(client, MON)

    for module in body["modules"]:
        assert module["available"] is True
        assert module["conflict_reason"] is None
        assert {world["room_a"].id, world["room_b"].id} <= {
            uuid.UUID(room_id) for room_id in room_ids(module)
        }


# --- the professor and the groups -----------------------------------------------------------


def test_the_professors_own_class_makes_its_module_unavailable(db, world, monkeypatch) -> None:
    client = make_client(db)
    world["weekly"]("Algebra", M0, professor=world["ulbs_id"])
    signed_in_professor(db, client, monkeypatch, world)

    body = get_day(client, MON)

    busy = module_at(body, M0[0])
    assert busy["available"] is False
    assert "Algebra" in busy["conflict_reason"]
    assert "Professor" in busy["conflict_reason"]
    assert module_at(body, M1[0])["available"] is True


def test_another_professors_class_does_not_block_me(db, world, monkeypatch) -> None:
    client = make_client(db)
    world["weekly"]("Other lecture", M0, professor=world["other"])
    signed_in_professor(db, client, monkeypatch, world)

    assert module_at(get_day(client, MON), M0[0])["available"] is True


def test_a_busy_group_makes_the_module_unavailable_and_names_the_group(
    db, world, monkeypatch
) -> None:
    client = make_client(db)
    world["weekly"]("Lecture", M1, professor=world["other"], groups=(world["group_a"],))
    signed_in_professor(db, client, monkeypatch, world)

    body = get_day(client, MON, group_ids=[str(world["group_a"].id)])

    busy = module_at(body, M1[0])
    assert busy["available"] is False
    assert world["group_a"].name in busy["conflict_reason"]
    assert module_at(body, M0[0])["available"] is True


def test_a_group_that_is_not_busy_does_not_block(db, world, monkeypatch) -> None:
    client = make_client(db)
    world["weekly"]("Lecture", M1, professor=world["other"], groups=(world["group_a"],))
    signed_in_professor(db, client, monkeypatch, world)

    body = get_day(client, MON, group_ids=[str(world["group_b"].id)])

    assert module_at(body, M1[0])["available"] is True


def test_any_requested_busy_group_blocks_the_module(db, world, monkeypatch) -> None:
    client = make_client(db)
    world["weekly"]("Lecture", M1, professor=world["other"], groups=(world["group_a"],))
    signed_in_professor(db, client, monkeypatch, world)

    body = get_day(
        client,
        MON,
        group_ids=[str(world["group_b"].id), str(world["group_a"].id)],
    )

    busy = module_at(body, M1[0])
    assert busy["available"] is False
    assert world["group_a"].name in busy["conflict_reason"]
    assert world["group_b"].name not in busy["conflict_reason"]


def test_an_unknown_group_is_404(db, world, monkeypatch) -> None:
    client = make_client(db)
    signed_in_professor(db, client, monkeypatch, world)

    response = client.get(
        "/api/professors/me/availability",
        params={"date": MON, "group_ids": [str(uuid.uuid4())]},
    )

    assert response.status_code == 404


# --- parity, one-offs, exceptions, exclusion ------------------------------------------------


def test_parity_is_respected(db, world, monkeypatch) -> None:
    client = make_client(db)
    world["weekly"]("Odd course", M0, professor=world["ulbs_id"], parity=Parity.ODD)
    signed_in_professor(db, client, monkeypatch, world)

    assert module_at(get_day(client, MON), M0[0])["available"] is False
    assert module_at(get_day(client, MON_EVEN), M0[0])["available"] is True


def test_a_one_off_blocks_only_its_date(db, world, monkeypatch) -> None:
    client = make_client(db)
    world["one_off"]("Colocviu", date(2026, 11, 16), M0, professor=world["ulbs_id"])
    signed_in_professor(db, client, monkeypatch, world)

    assert module_at(get_day(client, MON), M0[0])["available"] is False
    assert module_at(get_day(client, MON_EVEN), M0[0])["available"] is True


def test_a_cancelled_occurrence_does_not_block(db, world, monkeypatch) -> None:
    client = make_client(db)
    activity = world["weekly"]("Cancelled", M0, professor=world["ulbs_id"])
    db.add(
        ActivityException(
            activity_id=activity.id, original_date=date(2026, 11, 16), is_cancelled=True
        )
    )
    db.flush()
    signed_in_professor(db, client, monkeypatch, world)

    assert module_at(get_day(client, MON), M0[0])["available"] is True


def test_a_class_moved_away_frees_its_old_module_and_busies_the_new_one(
    db, world, monkeypatch
) -> None:
    client = make_client(db)
    activity = world["weekly"]("Moved", M0, professor=world["ulbs_id"])
    db.add(
        ActivityException(
            activity_id=activity.id,
            original_date=date(2026, 11, 16),
            new_date=date(2026, 11, 17),
            new_start_time=M1[0],
            new_end_time=M1[1],
        )
    )
    db.flush()
    signed_in_professor(db, client, monkeypatch, world)

    assert module_at(get_day(client, MON), M0[0])["available"] is True
    moved_to = module_at(get_day(client, TUE), M1[0])
    assert moved_to["available"] is False
    assert "Moved" in moved_to["conflict_reason"]


def test_exclude_activity_id_ignores_its_own_occurrence_for_professor_and_group(
    db, world, monkeypatch
) -> None:
    client = make_client(db)
    mine = world["weekly"]("Mine", M0, professor=world["ulbs_id"], groups=(world["group_a"],))
    signed_in_professor(db, client, monkeypatch, world)
    group = [str(world["group_a"].id)]

    before = get_day(client, MON, group_ids=group)
    after = get_day(client, MON, group_ids=group, exclude_activity_id=str(mine.id))

    assert module_at(before, M0[0])["available"] is False
    assert module_at(after, M0[0])["available"] is True


def test_exclude_applies_only_to_the_requested_date(db, world, monkeypatch) -> None:
    client = make_client(db)
    mine = world["weekly"]("Weekly", M0, professor=world["ulbs_id"])
    signed_in_professor(db, client, monkeypatch, world)

    excluded_day = get_day(client, MON, exclude_activity_id=str(mine.id))
    other_day = get_day(client, MON_EVEN)

    assert module_at(excluded_day, M0[0])["available"] is True
    # Excluding it on MON does not touch its occurrence on MON_EVEN, which is still busy.
    assert module_at(other_day, M0[0])["available"] is False


# --- free classrooms ------------------------------------------------------------------------


def test_a_room_in_use_is_not_free_in_its_module_only(db, world, monkeypatch) -> None:
    client = make_client(db)
    world["weekly"]("Lab", M0, professor=world["other"], room=world["room_a"])
    signed_in_professor(db, client, monkeypatch, world)

    body = get_day(client, MON)

    room_a = str(world["room_a"].id)
    assert room_a not in room_ids(module_at(body, M0[0]))
    assert room_a in room_ids(module_at(body, M1[0]))
    assert str(world["room_b"].id) in room_ids(module_at(body, M0[0]))


def test_an_approved_booking_takes_a_room_and_a_pending_one_does_not(
    db, world, monkeypatch
) -> None:
    client = make_client(db)
    student = User(email=f"s.{uuid.uuid4().hex[:8]}@ulbsibiu.ro", name="Student", role=Role.STUDENT)
    db.add(student)
    db.flush()
    db.add_all(
        [
            Booking(
                user_id=student.id,
                classroom_id=world["room_b"].id,
                specific_date=date(2026, 11, 16),
                start_time=M2[0],
                end_time=M2[1],
                title="Approved",
                status=BookingStatus.APPROVED,
            ),
            Booking(
                user_id=student.id,
                classroom_id=world["room_a"].id,
                specific_date=date(2026, 11, 16),
                start_time=M2[0],
                end_time=M2[1],
                title="Pending",
                status=BookingStatus.PENDING,
            ),
        ]
    )
    db.flush()
    signed_in_professor(db, client, monkeypatch, world)

    module = module_at(get_day(client, MON), M2[0])

    assert str(world["room_b"].id) not in room_ids(module)
    assert str(world["room_a"].id) in room_ids(module)


def test_rooms_that_are_not_bookable_are_never_listed(db, world, monkeypatch) -> None:
    client = make_client(db)
    signed_in_professor(db, client, monkeypatch, world)

    body = get_day(client, MON)

    for module in body["modules"]:
        assert str(world["room_off"].id) not in room_ids(module)


def test_a_cancelled_occurrence_frees_its_room(db, world, monkeypatch) -> None:
    client = make_client(db)
    activity = world["weekly"]("Cancelled", M0, professor=world["other"], room=world["room_a"])
    db.add(
        ActivityException(
            activity_id=activity.id, original_date=date(2026, 11, 16), is_cancelled=True
        )
    )
    db.flush()
    signed_in_professor(db, client, monkeypatch, world)

    assert str(world["room_a"].id) in room_ids(module_at(get_day(client, MON), M0[0]))


def test_excluding_an_activity_frees_its_room(db, world, monkeypatch) -> None:
    client = make_client(db)
    mine = world["weekly"]("Mine", M0, professor=world["ulbs_id"], room=world["room_a"])
    signed_in_professor(db, client, monkeypatch, world)

    before = get_day(client, MON)
    after = get_day(client, MON, exclude_activity_id=str(mine.id))

    assert str(world["room_a"].id) not in room_ids(module_at(before, M0[0]))
    assert str(world["room_a"].id) in room_ids(module_at(after, M0[0]))


def test_a_free_room_has_the_room_fields(db, world, monkeypatch) -> None:
    client = make_client(db)
    signed_in_professor(db, client, monkeypatch, world)

    room = module_at(get_day(client, MON), M0[0])["free_classrooms"][0]

    assert set(room) == {
        "id",
        "name",
        "capacity",
        "has_projector",
        "is_field_verified",
        "faculty_id",
        "faculty_name",
    }


# --- who may ask ---------------------------------------------------------------------------


def test_a_student_is_refused(db, world, monkeypatch) -> None:
    client = make_client(db)
    sign_in(db, client, monkeypatch, "sub-2", world["email"], Role.STUDENT)

    assert client.get("/api/professors/me/availability", params={"date": MON}).status_code == 403


def test_a_professor_with_no_row_is_refused(db, world, monkeypatch) -> None:
    client = make_client(db)
    sign_in(db, client, monkeypatch, "sub-3", "nobody.linked@ulbsibiu.ro", Role.PROFESSOR)

    assert client.get("/api/professors/me/availability", params={"date": MON}).status_code == 403


def test_it_needs_a_sign_in(db, world) -> None:
    client = make_client(db)

    assert client.get("/api/professors/me/availability", params={"date": MON}).status_code == 401


def test_a_missing_date_is_422(db, world, monkeypatch) -> None:
    client = make_client(db)
    signed_in_professor(db, client, monkeypatch, world)

    assert client.get("/api/professors/me/availability").status_code == 422


def test_each_free_room_says_which_faculty_owns_it(db, world, monkeypatch) -> None:
    client = make_client(db)
    campus = Classroom(name=f"Campus-{uuid.uuid4().hex[:6]}", capacity=12, is_bookable=True)
    db.add(campus)
    db.flush()
    signed_in_professor(db, client, monkeypatch, world)

    rooms = {r["id"]: r for r in module_at(get_day(client, MON), M0[0])["free_classrooms"]}

    owned = rooms[str(world["room_a"].id)]
    assert owned["faculty_id"] == str(world["faculty"].id)
    assert owned["faculty_name"] == "Facultatea de Test"
    campus_room = rooms[str(campus.id)]
    assert campus_room["faculty_id"] is None
    assert campus_room["faculty_name"] is None


# --- an arbitrary interval (exams, PR 2): GET /api/professors/me/availability/interval -------


def get_interval(client: TestClient, day: str, start: str, end: str, **params) -> dict:
    response = client.get(
        "/api/professors/me/availability/interval",
        params={"date": day, "start_time": start, "end_time": end, **params},
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_an_interval_off_the_module_grid_is_checked_by_overlap(db, world, monkeypatch) -> None:
    client = make_client(db)
    world["weekly"]("Algebra", (time(16, 20), time(17, 50)), professor=world["ulbs_id"])
    signed_in_professor(db, client, monkeypatch, world)

    body = get_interval(client, MON, "14:30", "19:30")

    assert body["start_time"] == "14:30" and body["end_time"] == "19:30"
    assert body["available"] is False
    assert "Algebra" in body["conflict_reason"]
    free = {room["id"] for room in body["free_classrooms"]}
    assert str(world["room_a"].id) not in free
    assert str(world["room_b"].id) in free


def test_a_partial_overlap_takes_the_room(db, world, monkeypatch) -> None:
    client = make_client(db)
    world["weekly"]("Lab", M1, professor=world["other"], room=world["room_b"])
    signed_in_professor(db, client, monkeypatch, world)

    body = get_interval(client, MON, "08:30", "09:50")

    assert body["available"] is True
    assert str(world["room_b"].id) not in {r["id"] for r in body["free_classrooms"]}


def test_an_interval_that_only_touches_a_class_is_free(db, world, monkeypatch) -> None:
    client = make_client(db)
    world["weekly"]("Algebra", M0, professor=world["ulbs_id"])
    signed_in_professor(db, client, monkeypatch, world)

    body = get_interval(client, MON, "09:30", "11:00")

    assert body["available"] is True
    assert body["conflict_reason"] is None


def test_a_busy_group_is_named_for_the_interval(db, world, monkeypatch) -> None:
    client = make_client(db)
    world["weekly"](
        "Lecture", (time(13, 0), time(14, 30)), professor=world["other"], groups=(world["group_a"],)
    )
    signed_in_professor(db, client, monkeypatch, world)

    body = get_interval(client, MON, "14:00", "15:00", group_ids=[str(world["group_a"].id)])

    assert body["available"] is False
    assert world["group_a"].name in body["conflict_reason"]


def test_excluding_the_activity_frees_the_interval(db, world, monkeypatch) -> None:
    client = make_client(db)
    mine = world["weekly"]("Mine", M0, professor=world["ulbs_id"])
    signed_in_professor(db, client, monkeypatch, world)

    body = get_interval(client, MON, "08:00", "09:30", exclude_activity_id=str(mine.id))

    assert body["available"] is True


def test_an_approved_booking_takes_the_room_for_the_interval(db, world, monkeypatch) -> None:
    client = make_client(db)
    student = User(email=f"i.{uuid.uuid4().hex[:8]}@ulbsibiu.ro", name="S", role=Role.STUDENT)
    db.add(student)
    db.flush()
    db.add(
        Booking(
            user_id=student.id,
            classroom_id=world["room_b"].id,
            specific_date=date(2026, 11, 16),
            start_time=time(14, 0),
            end_time=time(15, 0),
            title="Approved",
            status=BookingStatus.APPROVED,
        )
    )
    db.flush()
    signed_in_professor(db, client, monkeypatch, world)

    body = get_interval(client, MON, "14:30", "16:00")

    assert str(world["room_b"].id) not in {r["id"] for r in body["free_classrooms"]}


def test_an_interval_must_end_after_it_starts(db, world, monkeypatch) -> None:
    client = make_client(db)
    signed_in_professor(db, client, monkeypatch, world)

    response = client.get(
        "/api/professors/me/availability/interval",
        params={"date": MON, "start_time": "14:30", "end_time": "14:30"},
    )

    assert response.status_code == 400


def test_the_interval_needs_a_date_and_both_times(db, world, monkeypatch) -> None:
    client = make_client(db)
    signed_in_professor(db, client, monkeypatch, world)

    assert (
        client.get(
            "/api/professors/me/availability/interval", params={"date": MON, "start_time": "08:00"}
        ).status_code
        == 422
    )


def test_the_interval_is_for_professors_only(db, world, monkeypatch) -> None:
    client = make_client(db)
    sign_in(db, client, monkeypatch, "sub-6", world["email"], Role.STUDENT)

    assert (
        client.get(
            "/api/professors/me/availability/interval",
            params={"date": MON, "start_time": "08:00", "end_time": "09:30"},
        ).status_code
        == 403
    )
    assert (
        make_client(db)
        .get(
            "/api/professors/me/availability/interval",
            params={"date": MON, "start_time": "08:00", "end_time": "09:30"},
        )
        .status_code
        == 401
    )


# --- rooms a bump could take (D-037) --------------------------------------------------------


def bumpable_ids(entry: dict) -> set[str]:
    return {room["id"] for room in entry["bumpable_classrooms"]}


def book(db: Session, room: Classroom, span) -> None:
    user = User(email=f"s.{uuid.uuid4().hex[:8]}@ulbsibiu.ro", name="S", role=Role.STUDENT)
    db.add(user)
    db.flush()
    db.add(
        Booking(
            user_id=user.id,
            classroom_id=room.id,
            specific_date=date(2026, 11, 16),
            start_time=span[0],
            end_time=span[1],
            title="t",
            status=BookingStatus.APPROVED,
        )
    )
    db.flush()


def test_a_class_move_lists_the_rooms_taken_only_by_lower_levels(db, world, monkeypatch) -> None:
    client = make_client(db)
    moved = world["weekly"]("Algebra", M0, professor=world["ulbs_id"])
    world["one_off"]("Exam", date(2026, 11, 16), M2, room=world["room_b"])  # level 4
    book(db, world["room_a"], M2)  # level 1
    world["weekly"]("Other course", M1, room=world["room_b"])  # level 5, equal
    book(db, world["room_a"], M1)
    signed_in_professor(db, client, monkeypatch, world)

    body = get_day(client, MON, exclude_activity_id=str(moved.id))

    a, b = str(world["room_a"].id), str(world["room_b"].id)
    taken = module_at(body, M2[0])
    assert {a, b} <= bumpable_ids(taken)
    assert not {a, b} & room_ids(taken)
    module = module_at(body, M1[0])
    assert a in bumpable_ids(module) and b not in bumpable_ids(module) | room_ids(module)


def test_a_room_with_one_equal_occupant_is_not_bumpable(db, world, monkeypatch) -> None:
    client = make_client(db)
    moved = world["one_off"]("My exam", date(2026, 11, 17), M0, professor=world["ulbs_id"])
    world["one_off"]("Other exam", date(2026, 11, 16), M1, room=world["room_b"])
    book(db, world["room_b"], M1)
    signed_in_professor(db, client, monkeypatch, world)

    module = module_at(get_day(client, MON, exclude_activity_id=str(moved.id)), M1[0])

    assert str(world["room_b"].id) not in bumpable_ids(module)


def test_without_a_moved_activity_nothing_is_bumpable(db, world, monkeypatch) -> None:
    client = make_client(db)
    book(db, world["room_b"], M2)
    signed_in_professor(db, client, monkeypatch, world)

    assert module_at(get_day(client, MON), M2[0])["bumpable_classrooms"] == []


def own_class_beside(world: dict, group: str) -> Activity:
    """The moved course, with another course of the same professor on M1 in room b."""
    moved = world["weekly"]("Algebra", M0, professor=world["ulbs_id"])
    world["weekly"](
        "Own class",
        M1,
        professor=world["ulbs_id"],
        room=world["room_b"],
        groups=(world[group],),
    )
    return moved


@pytest.mark.parametrize("busy_group, available", [("group_b", True), ("group_a", False)])
def test_a_class_move_is_blocked_by_busy_groups_not_by_the_professors_own_classes(
    db, world, monkeypatch, busy_group, available
) -> None:
    client = make_client(db)
    moved = own_class_beside(world, busy_group)
    signed_in_professor(db, client, monkeypatch, world)

    body = get_day(
        client, MON, exclude_activity_id=str(moved.id), group_ids=[str(world["group_a"].id)]
    )

    module = module_at(body, M1[0])
    assert module["available"] is available
    # Their own class's room can be picked too (they sit side by side).
    assert str(world["room_b"].id) in room_ids(module)


def test_an_exam_move_is_still_blocked_by_the_professors_class(db, world, monkeypatch) -> None:
    client = make_client(db)
    moved = world["one_off"]("My exam", date(2026, 11, 17), M0, professor=world["ulbs_id"])
    world["weekly"]("Own class", M1, professor=world["ulbs_id"])
    signed_in_professor(db, client, monkeypatch, world)

    module = module_at(get_day(client, MON, exclude_activity_id=str(moved.id)), M1[0])

    assert module["available"] is False


def test_the_interval_lists_the_rooms_an_exam_could_bump(db, world, monkeypatch) -> None:
    client = make_client(db)
    book(db, world["room_b"], M2)
    world["one_off"]("Other exam", date(2026, 11, 16), M2, room=world["room_a"])
    signed_in_professor(db, client, monkeypatch, world)

    body = get_interval(client, MON, "11:00", "13:00")

    ours = {str(world["room_a"].id), str(world["room_b"].id)}
    assert bumpable_ids(body) & ours == {str(world["room_b"].id)}
