"""The conflict list (D-033): what overlaps what, what stays accepted, and who may see it."""

import uuid
from collections.abc import Iterator
from datetime import date, time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app import conflicts, planning
from app.auth import get_current_user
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
    Role,
    Status,
    StudentGroup,
    User,
)

MONDAY = date(2026, 12, 7)
URL = "/api/admin/data-import/conflicts"


class World:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.tag = uuid.uuid4().hex[:8]
        self.faculty = Faculty(code=f"i{self.tag}", name="Facultatea de Test")
        db.add(self.faculty)
        db.flush()
        self.unit = PlanningTimeUnit(
            faculty_id=self.faculty.id,
            external_id=1,
            year=2026,
            name="Semestrul 1",
            type=PlanningUnitType.SEMESTER,
            start_date=date(2026, 10, 5),
            end_date=date(2027, 1, 31),
        )
        self.room, self.other, self.third = (
            Classroom(
                name=f"{letter}-{self.tag}",
                capacity=30,
                faculty_id=self.faculty.id,
                external_id=f"{self.tag}{letter}",
            )
            for letter in "RST"
        )
        self.group = StudentGroup(
            name=f"G-{self.tag}", external_id=int(self.tag, 16) % 2_000_000_000
        )
        self.user = User(email=f"{self.tag}@ulbsibiu.ro", name="U", role=Role.STUDENT)
        db.add_all([self.unit, self.room, self.other, self.third, self.group, self.user])
        db.flush()
        self.professor = uuid.uuid4()

    def activity(self, name: str, room: Classroom, start: time, group=False, **kw) -> Activity:
        values = dict(
            name=name,
            type=ActivityType.COURSE,
            priority=Priority.COURSE,
            classroom_id=room.id,
            day_of_week=1,
            start_time=start,
            end_time=time(start.hour + 1, 30),
            parity=Parity.ALL,
            status=Status.APPROVED,
        )
        values.update(kw)
        row = Activity(**values)
        self.db.add(row)
        self.db.flush()
        if group:
            self.db.add(ActivityGroup(activity_id=row.id, group_id=self.group.id))
            self.db.flush()
        return row

    def imported(self, name: str, room: Classroom, start: time, **kw) -> Activity:
        kw.setdefault("planning_time_unit_id", self.unit.id)
        kw.setdefault("external_id", uuid.uuid4().hex)
        return self.activity(name, room, start, **kw)

    def booking(self, day: date, status: BookingStatus = BookingStatus.APPROVED) -> Booking:
        row = Booking(
            user_id=self.user.id,
            classroom_id=self.room.id,
            specific_date=day,
            start_time=time(9, 0),
            end_time=time(10, 0),
            title="Club",
            status=status,
        )
        self.db.add(row)
        self.db.flush()
        return row

    def mine(self, items: list[dict]) -> list[dict]:
        """Only this world's conflicts: the database may hold a real timetable."""
        rooms = {self.room.name, self.other.name, self.third.name}
        return [c for c in items if {c["first"]["room"], c["second"]["room"]} <= rooms]

    def found(self) -> list[dict]:
        return self.mine(conflicts.find_conflicts(self.db, MONDAY))

    def listed(self) -> dict:
        conflicts.refresh(self.db, MONDAY)
        answer = conflicts.listing(self.db)
        return {**answer, "items": self.mine(answer["items"])}


@pytest.fixture
def world(db: Session) -> World:
    return World(db)


def test_two_weekly_classes_in_one_room_are_one_conflict(world: World) -> None:
    world.imported("Algebra", world.room, time(8, 0), professor_name="Ana", group=True)
    world.imported("Physics", world.room, time(9, 0), professor_name="Dan")

    found = world.found()

    assert len(found) == 1
    item = found[0]
    assert (item["date"], item["weekday"], item["start"], item["end"], item["parity"]) == (
        None,
        1,
        "09:00",
        "09:30",
        "ALL",
    )
    assert item["types"] == ["room"]
    assert item["shared"] == {"room": world.room.name, "professor": None, "groups": []}
    assert item["faculties"] == [world.faculty.code]
    assert sorted((s["title"], s["kind"]) for s in (item["first"], item["second"])) == [
        ("Algebra", "imported"),
        ("Physics", "imported"),
    ]
    side = next(s for s in (item["first"], item["second"]) if s["title"] == "Algebra")
    assert side == {
        "kind": "imported",
        "title": "Algebra",
        "professor": "Ana",
        "groups": [world.group.name],
        "faculty": world.faculty.code,
        "room": world.room.name,
        "start": "08:00",
        "end": "09:30",
    }


def test_the_professor_and_the_group_are_shared_things_too(world: World) -> None:
    shared = {"professor_id": world.professor, "professor_name": "Ana", "group": True}
    world.imported("Algebra", world.room, time(8, 0), **shared)
    world.activity("Extra", world.other, time(9, 0), **shared, planning_time_unit_id=world.unit.id)

    [item] = world.found()

    assert item["types"] == ["professor", "group"]
    assert item["shared"] == {"room": None, "professor": "Ana", "groups": [world.group.name]}
    assert {item["first"]["kind"], item["second"]["kind"]} == {"imported", "added"}


@pytest.mark.parametrize(
    "change",
    [{"parity": Parity.EVEN}, {"day_of_week": 2}, {"status": Status.CANCELLED}],
)
def test_classes_that_never_meet_are_not_listed(world: World, change: dict) -> None:
    world.imported("Algebra", world.room, time(8, 0), parity=Parity.ODD)
    world.imported("Physics", world.room, time(8, 0), **change)

    assert world.found() == []


def test_back_to_back_classes_are_not_listed(world: World) -> None:
    world.imported("Algebra", world.room, time(8, 0))
    world.imported("Physics", world.room, time(9, 30))

    assert world.found() == []


def test_two_classes_added_here_are_not_an_import_conflict(world: World) -> None:
    world.activity("One", world.room, time(8, 0), planning_time_unit_id=world.unit.id)
    world.activity("Two", world.room, time(8, 0), planning_time_unit_id=world.unit.id)

    assert world.found() == []


def test_a_booking_over_an_imported_class_is_listed(world: World) -> None:
    world.imported("Imported", world.room, time(8, 0))
    world.booking(MONDAY)

    [item] = world.found()

    assert (item["date"], item["start"], item["end"], item["types"]) == (
        "2026-12-07",
        "09:00",
        "09:30",
        ["room"],
    )
    booking = next(s for s in (item["first"], item["second"]) if s["kind"] == "booking")
    assert (booking["title"], booking["start"], booking["end"]) == ("Club", "09:00", "10:00")


def test_past_pending_and_other_day_bookings_are_not_listed(world: World) -> None:
    world.imported("Imported", world.room, time(8, 0))
    world.booking(date(2026, 11, 30))  # before the first day asked for
    world.booking(MONDAY, BookingStatus.PENDING)
    world.booking(date(2026, 12, 8))  # a Tuesday: the class is on Mondays

    assert world.found() == []


def test_an_exam_clashes_by_professor_or_group_in_another_room(world: World) -> None:
    world.imported("Imported", world.room, time(8, 0), professor_id=world.professor, group=True)
    world.activity(
        "Algebra",
        world.other,
        time(9, 0),
        type=ActivityType.EXAM,
        specific_date=MONDAY,
        professor_id=world.professor,
        group=True,
    )

    [item] = world.found()

    assert item["types"] == ["professor", "group"]
    assert item["date"] == "2026-12-07"
    assert {item["first"]["kind"], item["second"]["kind"]} == {"imported", "exam"}


def test_a_class_added_for_one_day_is_listed_and_a_cancelled_one_is_not(world: World) -> None:
    world.imported("Imported", world.room, time(8, 0))
    world.activity("Moved", world.room, time(9, 0), specific_date=MONDAY)
    world.activity("Old", world.room, time(8, 0), specific_date=MONDAY, status=Status.CANCELLED)

    [item] = world.found()

    assert sorted((item["first"]["title"], item["second"]["title"])) == ["Imported", "Moved"]


def test_a_moved_occurrence_clashes_on_its_new_date_only(world: World) -> None:
    world.imported("Algebra", world.room, time(8, 0))
    tuesday = world.imported("Physics", world.other, time(8, 0), day_of_week=2)
    moved = world.imported("Chemistry", world.room, time(8, 0), day_of_week=3)
    world.db.add(
        ActivityException(
            activity_id=moved.id,
            original_date=date(2026, 12, 9),
            new_date=date(2026, 12, 14),
            is_cancelled=False,
        )
    )
    world.db.flush()
    assert tuesday.id != moved.id

    [item] = world.found()

    assert item["date"] == "2026-12-14"


def test_an_accepted_conflict_stays_away_until_a_class_changes(world: World) -> None:
    world.imported("Algebra", world.room, time(8, 0))
    physics = world.imported("Physics", world.room, time(8, 0))
    [item] = world.listed()["items"]
    before = world.listed()["accepted"]

    conflicts.accept(world.db, [item["fingerprint"], "unknown"], world.user.id)

    again = world.listed()
    assert again["items"] == []
    assert again["accepted"] == before + 1

    physics.start_time = time(9, 0)
    physics.end_time = time(10, 30)
    world.db.flush()

    changed = world.listed()
    assert len(changed["items"]) == 1
    assert changed["accepted"] == before


def test_an_accepted_conflict_that_comes_back_unchanged_stays_accepted(world: World) -> None:
    world.imported("Algebra", world.room, time(8, 0))
    physics = world.imported("Physics", world.room, time(8, 0))
    [item] = world.listed()["items"]
    conflicts.accept(world.db, [item["fingerprint"]], world.user.id)

    physics.status = Status.CANCELLED
    world.db.flush()
    world.listed()
    physics.status = Status.APPROVED
    world.db.flush()

    assert world.listed()["items"] == []


def test_a_conflict_that_is_gone_leaves_the_list(world: World) -> None:
    world.imported("Algebra", world.room, time(8, 0))
    physics = world.imported("Physics", world.room, time(8, 0))
    assert len(world.listed()["items"]) == 1

    physics.status = Status.CANCELLED
    world.db.flush()

    assert world.listed()["items"] == []


# --- The endpoint --------------------------------------------------------------------------


@pytest.fixture
def client(db: Session) -> Iterator:
    def make(role: Role | None, user_id: uuid.UUID | None = None) -> TestClient:
        app.dependency_overrides[get_db] = lambda: db
        if role is not None:
            user = User(id=user_id, email="x@ulbsibiu.ro", name="X", role=role)
            app.dependency_overrides[get_current_user] = lambda: user
        return TestClient(app)

    yield make
    app.dependency_overrides.clear()


@pytest.mark.parametrize("role", [Role.STUDENT, Role.PROFESSOR])
def test_only_an_admin_may_see_or_accept(client, role: Role) -> None:
    assert client(role).get(URL).status_code == 403
    assert client(role).post(f"{URL}/accept", json={"fingerprints": ["a"]}).status_code == 403


def test_the_admin_lists_and_accepts(world: World, client) -> None:
    world.imported("Algebra", world.room, time(8, 0))
    world.imported("Physics", world.room, time(8, 0))
    conflicts.refresh(world.db, MONDAY)
    admin = client(Role.ADMIN, world.user.id)
    [item] = world.mine(admin.get(URL).json()["items"])

    answer = admin.post(f"{URL}/accept", json={"fingerprints": [item["fingerprint"]]})

    assert answer.status_code == 200
    assert world.mine(answer.json()["items"]) == []


def test_accepting_nothing_is_refused(client) -> None:
    answer = client(Role.ADMIN).post(f"{URL}/accept", json={"fingerprints": []})

    assert answer.status_code == 422


def test_a_far_future_date_does_not_make_the_check_walk_up_to_it(world: World, monkeypatch) -> None:
    """A mistyped year must not make every weekly class be tried on every day until then."""
    world.imported("Algebra", world.room, time(8, 0))
    world.imported("Physics", world.room, time(9, 0))
    world.activity("Typo", world.third, time(8, 0), specific_date=date(9999, 12, 27))
    tried: list[date] = []

    def suppression(db, first, last):
        def is_off(day, faculty_id):
            if faculty_id == world.faculty.id:
                tried.append(day)
            return False

        return is_off

    monkeypatch.setattr(planning, "_weekly_suppression", suppression)

    assert len(world.found()) == 1
    assert tried and max(tried) <= world.unit.end_date
