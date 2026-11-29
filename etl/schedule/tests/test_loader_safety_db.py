"""D-032: class identity, the 10% guard, and what a load reports. PostgreSQL, rolled back per test."""
import uuid
from datetime import date

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Activity, ActivityException, Status, StudentGroup
from etl.schedule.loader import LoadContext, LoadReport, load_envelope, read_envelopes
from etl.schedule.tests.test_loader_db import db, entry, envelope, migrated, setup_faculty_and_unit  # noqa: F401

MOVED_ON = date(2026, 11, 23)


class Faculty:
    """One faculty with one unit, and a load into it."""

    def __init__(self, db: Session, code: str) -> None:
        self.db, self.code = db, code
        faculty, self.unit = setup_faculty_and_unit(db, code)
        self.ids = {code: faculty.id}
        self.room = str(uuid.uuid4())

    def load(self, *entries: dict, allowed: bool = True) -> LoadReport:
        report = LoadReport()
        ctx = LoadContext(rooms={}, faculty_ids=self.ids, allowed={self.code} if allowed else set())
        load_envelope(self.db, envelope(self.code, self.unit.id, {"all": list(entries)}), ctx, report, "f.json")
        return report

    def rows(self) -> list[Activity]:
        self.db.expire_all()
        return list(self.db.scalars(
            select(Activity).where(Activity.planning_time_unit_id == self.unit.id)
            .order_by(Activity.start_time, Activity.status)
        ))

    def move(self, row: Activity) -> None:
        self.db.add(ActivityException(activity_id=row.id, original_date=MOVED_ON, is_cancelled=True))
        self.db.flush()


def taught(faculty: Faculty, professor: str = "Popescu Ana", group: int = 7, professor_id: str | None = None,
           hour: int = 8) -> dict:
    return {**entry(hour * 100 + group, faculty.room, group=group, start=f"{hour:02d}:00", end=f"{hour:02d}:50"),
            "professor": professor, "professorId": professor_id}


@pytest.mark.parametrize("change", [{"professor": "Ionescu Dan"}, {"group": 8}])
def test_a_different_class_in_the_slot_leaves_the_old_row_and_its_move(db: Session, change: dict) -> None:
    f = Faculty(db, "saf1")
    f.load(taught(f))
    old = f.rows()[0]
    old_id = old.id
    f.move(old)

    report = f.load(taught(f, **change))

    rows = {r.id: r for r in f.rows()}
    assert rows[old_id].status == Status.CANCELLED
    (new,) = [r for r in rows.values() if r.id != old_id]
    assert new.status == Status.APPROVED
    assert db.scalar(select(ActivityException.activity_id)
                     .where(ActivityException.activity_id.in_(rows))) == old_id
    assert (report.replaced, report.inserted, report.cancelled) == (1, 1, 0)
    assert [(item["faculty"], item["professor"], item["start"], item["moves"]) for item in report.review] == [
        ("saf1", "Popescu Ana", "08:00", ["2026-11-23"])
    ]


def test_a_replaced_class_without_a_move_needs_no_review(db: Session) -> None:
    f = Faculty(db, "saf2")
    f.load(taught(f))

    report = f.load(taught(f, professor="Ionescu Dan"))

    assert (report.replaced, report.review) == (1, [])


def test_the_old_class_that_returns_gets_its_row_and_move_back(db: Session) -> None:
    f = Faculty(db, "saf3")
    f.load(taught(f))
    old_id = f.rows()[0].id
    f.load(taught(f, professor="Ionescu Dan"))

    report = f.load(taught(f))

    live = [r for r in f.rows() if r.status == Status.APPROVED]
    assert [r.id for r in live] == [old_id]
    assert (report.restored, report.replaced, report.inserted) == (1, 1, 0)
    assert len(f.rows()) == 2


def test_a_new_professor_id_for_the_same_name_is_the_same_class(db: Session) -> None:
    f = Faculty(db, "saf4")
    f.load(taught(f, professor_id=str(uuid.uuid4())))
    old_id = f.rows()[0].id

    report = f.load(taught(f, professor_id=str(uuid.uuid4())))

    assert [r.id for r in f.rows()] == [old_id]
    assert (report.updated, report.replaced) == (1, 0)


def ten(f: Faculty) -> list[dict]:
    return [taught(f, hour=hour) for hour in range(8, 18)]


def test_losing_more_than_a_tenth_changes_nothing_until_allowed(db: Session) -> None:
    f = Faculty(db, "saf5")
    f.load(*ten(f))
    extra = {**taught(f, hour=19), "roomId": str(uuid.uuid4())}

    held = f.load(*ten(f)[:8], extra, allowed=False)

    assert held.held == [{"faculty": "saf5", "lost": 2, "total": 10}]
    assert (held.cancelled, held.inserted, held.completed) == (0, 0, [])
    assert [r.status for r in f.rows()] == [Status.APPROVED] * 10

    confirmed = f.load(*ten(f)[:8], extra)

    assert (confirmed.cancelled, confirmed.inserted, confirmed.held) == (2, 1, [])
    assert confirmed.completed == ["saf5"]


def test_a_tenth_exactly_is_applied_and_replacements_count(db: Session) -> None:
    f = Faculty(db, "saf6")
    f.load(*ten(f))

    assert f.load(*ten(f)[:9], allowed=False).cancelled == 1

    changed = [taught(f, professor="X", hour=h) for h in (8, 9)] + ten(f)[2:9]
    assert f.load(*changed, allowed=False).held == [{"faculty": "saf6", "lost": 2, "total": 9}]


def test_groups_left_with_no_class_are_listed(db: Session) -> None:
    f = Faculty(db, "saf7")
    f.load(taught(f), taught(f, group=9, hour=10))

    report = f.load(taught(f))

    name = db.scalar(select(StudentGroup.name).where(StudentGroup.external_id == 9))
    assert report.missing_groups == [name]


def test_every_entry_that_is_not_stored_is_listed_with_a_reason(db: Session) -> None:
    f = Faculty(db, "saf8")
    online = {**taught(f, hour=9), "id": 2, "room": "Sala Online"}
    broken = {**taught(f, hour=10), "id": 3, "studyFormation": "not an object"}

    report = f.load(taught(f), online, broken)

    assert report.skipped == [("f.json", 2, "Algebra", "online class")]
    assert report.unparsed == [("f.json", 3, "Algebra", "unreadable entry: AttributeError")]
    assert report.inserted == 1


def test_an_unreadable_file_counts_as_failed(tmp_path) -> None:
    (tmp_path / "bad.json").write_text("{", encoding="utf-8")
    report = LoadReport()

    assert read_envelopes(tmp_path, None, report) == []
    assert report.failed == ["bad.json"]
