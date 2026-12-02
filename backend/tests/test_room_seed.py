"""The room seeder (app/room_seed.py): the field inventory and the random specifications.

Tests build their own faculties and rooms with unique names. The functions never commit, so the
per-test rollback leaves the database as it was."""

import json
import uuid
from collections import Counter

import pytest
from sqlalchemy.orm import Session

from app import room_seed
from app.models import BoardType, Classroom, Faculty


def tag() -> str:
    return uuid.uuid4().hex[:8]


def make_faculty(db: Session) -> Faculty:
    code = tag()
    faculty = Faculty(code=code, name=f"Facultatea {code}")
    db.add(faculty)
    db.flush()
    return faculty


def make_room(db: Session, faculty: Faculty | None, name: str | None = None, **values) -> Classroom:
    room = Classroom(
        name=name or f"R-{tag()}",
        faculty_id=faculty.id if faculty else None,
        external_id=f"ext-{tag()}",
        **values,
    )
    db.add(room)
    db.flush()
    return room


def entry(code: str, faculty: str, **values) -> dict:
    base = {
        "code": code,
        "faculty": faculty,
        "capacity": 30,
        "workstations": 0,
        "has_projector": True,
        "boards": ["whiteboard"],
        "access_type": "porter_key",
    }
    return {**base, **values}


# ---------- the field inventory ----------


def test_the_bundled_inventory_is_well_formed() -> None:
    inventory = room_seed.load_inventory(room_seed.DEFAULT_INVENTORY)
    assert len(inventory) == 10
    assert {item["code"] for item in inventory} >= {"IE101", "A0", "C1"}
    for item in inventory:
        assert set(item["boards"]) <= {"whiteboard", "blackboard", "smartboard"}
        assert item["access_type"] in (None, "always_open", "porter_key")


def test_load_inventory_refuses_a_bad_file(tmp_path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps([{"code": "X1"}]), encoding="utf-8")
    with pytest.raises(ValueError):
        room_seed.load_inventory(bad)
    bad.write_text(json.dumps([entry("X1", "F", boards=["chalk"])]), encoding="utf-8")
    with pytest.raises(ValueError):
        room_seed.load_inventory(bad)


def test_the_inventory_fills_a_blank_room_and_marks_it_verified(db: Session) -> None:
    faculty = make_faculty(db)
    room = make_room(db, faculty, name=f"IE{tag()}")
    item = entry(
        room.name,
        faculty.name,
        capacity=31,
        workstations=31,
        boards=["whiteboard", "smartboard"],
        access_type="porter_key",
    )

    [change] = room_seed.inventory_changes(db, [item])
    room_seed.apply_changes([change])

    assert room.capacity == 31
    assert room.has_projector is True
    assert room.board_types == [BoardType.WHITEBOARD, BoardType.SMARTBOARD]
    assert room.access_notes == "Cheia la portar"
    assert room.equipment_notes == "31 PC-uri"
    assert room.is_field_verified is True


def test_the_inventory_translates_access_and_leaves_unknowns_empty(db: Session) -> None:
    faculty = make_faculty(db)
    open_room = make_room(db, faculty, name=f"O{tag()}")
    unknown = make_room(db, faculty, name=f"U{tag()}")
    items = [
        entry(open_room.name, faculty.name, access_type="always_open", workstations=0),
        entry(unknown.name, faculty.name, access_type=None, workstations=0),
    ]

    room_seed.apply_changes(room_seed.inventory_changes(db, items))

    assert open_room.access_notes == "Mereu deschisă"
    assert open_room.equipment_notes is None  # no workstations, nothing to say
    assert unknown.access_notes is None
    assert unknown.is_field_verified is True


def test_the_inventory_never_overwrites_what_exists(db: Session) -> None:
    faculty = make_faculty(db)
    room = make_room(
        db,
        faculty,
        name=f"K{tag()}",
        capacity=151,
        has_projector=False,
        board_types=[BoardType.BLACKBOARD],
        access_notes="Scris de un admin",
        equipment_notes="Notițe vechi",
    )
    item = entry(
        room.name,
        faculty.name,
        capacity=147,
        workstations=12,
        boards=["whiteboard"],
        access_type="always_open",
    )

    [change] = room_seed.inventory_changes(db, [item])
    room_seed.apply_changes([change])

    assert (room.capacity, room.has_projector) == (151, False)
    assert room.board_types == [BoardType.BLACKBOARD]
    assert (room.access_notes, room.equipment_notes) == ("Scris de un admin", "Notițe vechi")
    assert room.is_field_verified is True
    assert set(change.kept) == {
        "capacity",
        "has_projector",
        "board_types",
        "access_notes",
        "equipment_notes",
    }
    assert change.fills == {}


def test_the_inventory_skips_unknown_ambiguous_and_wrong_faculty_rooms(db: Session) -> None:
    faculty = make_faculty(db)
    other = make_faculty(db)
    twin = f"T{tag()}"
    make_room(db, faculty, name=twin)
    make_room(db, other, name=twin)
    stranger = make_room(db, other, name=f"S{tag()}")
    items = [
        entry(f"NOPE{tag()}", faculty.name),
        entry(twin, faculty.name),
        entry(stranger.name, faculty.name),
    ]

    changes = room_seed.inventory_changes(db, items)

    assert [change.room for change in changes] == [None, None, None]
    reasons = [change.skipped for change in changes]
    assert "not found" in reasons[0]
    assert "more than one" in reasons[1]
    assert "faculty" in reasons[2]
    room_seed.apply_changes(changes)
    assert stranger.is_field_verified is False


# ---------- the random rooms ----------


def candidates(db: Session, per_faculty: int, faculties: int) -> list[Classroom]:
    rooms = []
    for _ in range(faculties):
        faculty = make_faculty(db)
        rooms += [
            make_room(db, faculty, name=f"C{index:02d}-{tag()}", capacity=20 + index)
            for index in range(per_faculty)
        ]
    return rooms


def test_the_random_rooms_are_spread_evenly_over_the_faculties(db: Session) -> None:
    rooms = candidates(db, per_faculty=10, faculties=3)

    picked = room_seed.pick_rooms(rooms, 6, seed=1)

    assert len(picked) == 6
    assert Counter(room.faculty_id for room in picked) == {
        faculty_id: 2 for faculty_id in {room.faculty_id for room in rooms}
    }
    assert len({room.id for room in picked}) == 6


def test_the_random_pick_is_repeatable_and_depends_on_the_seed(db: Session) -> None:
    rooms = candidates(db, per_faculty=10, faculties=3)

    first = room_seed.pick_rooms(rooms, 9, seed=7)
    again = room_seed.pick_rooms(list(reversed(rooms)), 9, seed=7)
    other = room_seed.pick_rooms(rooms, 9, seed=8)

    assert [room.id for room in first] == [room.id for room in again]
    assert [room.id for room in first] != [room.id for room in other]


def test_the_random_pick_takes_what_exists_when_asked_for_more(db: Session) -> None:
    rooms = candidates(db, per_faculty=2, faculties=2)
    picked = room_seed.pick_rooms(rooms, 50, seed=1)
    assert {room.id for room in picked} == {room.id for room in rooms}


def test_candidates_leave_out_inventoried_verified_and_campus_rooms(db: Session) -> None:
    faculty = make_faculty(db)
    plain = make_room(db, faculty, name=f"P{tag()}")
    listed = make_room(db, faculty, name=f"L{tag()}")
    verified = make_room(db, faculty, name=f"V{tag()}", is_field_verified=True)
    campus = make_room(db, None, name=f"M{tag()}")

    found = {room.id for room in room_seed.random_candidates(db, {listed.name})}

    assert plain.id in found
    assert not {listed.id, verified.id, campus.id} & found


def test_random_specifications_stay_inside_the_vocabulary(db: Session) -> None:
    faculty = make_faculty(db)
    with_seats = make_room(db, faculty, capacity=40)
    no_seats = make_room(db, faculty, capacity=None)
    seen_boards = set()
    for index in range(200):
        for room in (with_seats, no_seats):
            specs = room_seed.random_specs(room, seed=index)
            assert set(specs) <= {"has_projector", "board_types", "access_notes", "equipment_notes"}
            assert "capacity" not in specs
            assert specs["has_projector"] in (True, False)
            assert specs["access_notes"] in ("Mereu deschisă", "Cheia la portar")
            boards = specs["board_types"]
            assert boards == sorted(set(boards), key=list(BoardType).index)
            assert BoardType.NONE not in boards or boards == [BoardType.NONE]
            seen_boards.add(tuple(boards))
            notes = specs.get("equipment_notes")
            if notes:
                assert room is with_seats  # no capacity, no PC count to invent
                assert notes.endswith(" PC-uri")
                assert 1 <= int(notes.split()[0]) <= 40
    assert len(seen_boards) >= 4
    first = room_seed.random_specs(with_seats, seed=3)
    assert room_seed.random_specs(with_seats, seed=3) == first


def test_random_seeding_fills_only_empty_fields_and_never_verifies(db: Session) -> None:
    faculty = make_faculty(db)
    blank = make_room(db, faculty, capacity=None)
    kept = make_room(
        db,
        faculty,
        capacity=25,
        has_projector=False,
        board_types=[BoardType.BLACKBOARD],
        access_notes="Cheia la secretariat",
        equipment_notes="Fără",
    )

    room_seed.apply_changes(room_seed.random_changes([blank, kept], seed=5))

    assert blank.capacity is None
    assert blank.has_projector is not None and blank.board_types and blank.access_notes
    assert (kept.capacity, kept.has_projector) == (25, False)
    assert kept.board_types == [BoardType.BLACKBOARD]
    assert (kept.access_notes, kept.equipment_notes) == ("Cheia la secretariat", "Fără")
    assert blank.is_field_verified is False and kept.is_field_verified is False


# ---------- the whole run ----------


def test_a_dry_run_changes_nothing_and_a_second_applied_run_changes_nothing_more(
    db: Session,
) -> None:
    faculty = make_faculty(db)
    room = make_room(db, faculty, name=f"IE{tag()}", capacity=30)
    pool = [make_room(db, faculty, capacity=20) for _ in range(5)]
    inventory = [entry(room.name, faculty.name, workstations=10)]
    scope = {room.id, *[p.id for p in pool]}

    def state():
        return [
            (p.id, p.has_projector, p.board_types, p.access_notes, p.equipment_notes) for p in pool
        ]

    dry = room_seed.run(db, inventory, count=3, seed=1, apply=False, limit_to=scope)
    assert room.is_field_verified is False and room.access_notes is None
    assert all(p.has_projector is None for p in pool)
    assert "dry run" in dry.lower()

    first = room_seed.run(db, inventory, count=3, seed=1, apply=True, limit_to=scope)
    assert room.is_field_verified is True and room.equipment_notes == "10 PC-uri"
    assert sum(p.has_projector is not None for p in pool) == 3
    assert "applied" in first.lower()

    before = state()
    second = room_seed.run(db, inventory, count=3, seed=1, apply=True, limit_to=scope)
    assert state() == before
    assert "nothing to change" in second.lower()
