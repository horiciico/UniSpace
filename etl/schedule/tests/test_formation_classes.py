"""D-035: ULBS's timetable for a group or subgroup decides which classes it also attends."""
import asyncio
import json
import uuid

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Activity, ActivityGroup, Status, StudentGroup
from etl.schedule.download import _download_one
from etl.schedule.loader import LoadContext, LoadReport, load_envelope
from etl.schedule.tests.test_loader_db import db, entry, envelope, migrated, setup_faculty_and_unit  # noqa: F401
from etl.schedule.tests.test_schedules import UNIT

YEAR, SUB_1, SUB_2 = 9100, 9101, 9102
LEVELS = {YEAR: 2, SUB_1: 0, SUB_2: 0}


def item(item_id: int, room: str, group: int, subject: str, hour: int) -> dict:
    raw = entry(item_id, room, group=group, subject=subject, start=f"{hour:02d}:00", end=f"{hour:02d}:50")
    raw["studyFormation"]["level"] = LEVELS[group]
    return raw


class Faculty:
    """One faculty with a year course, an optional year course and one lab per subgroup."""

    def __init__(self, db: Session, code: str) -> None:
        self.db, self.code = db, code
        faculty, self.unit = setup_faculty_and_unit(db, code)
        self.ids = {code: faculty.id}
        room = str(uuid.uuid4())
        self.entries = [
            item(1, room, YEAR, "Course", 8),
            item(2, room, YEAR, "Not theirs", 9),
            item(3, room, SUB_1, "Lab one", 10),
            item(4, room, SUB_2, "Lab two", 11),
        ]

    def load(self, lists: dict[int, list[int]] | None, failed: tuple[int, ...] = (),
             allowed: bool = False) -> LoadReport:
        env = envelope(self.code, self.unit.id, {"Monday": self.entries})
        if lists is not None:
            env["formation_classes"] = {str(k): v for k, v in lists.items()}
            env["formation_failed"] = list(failed)
        report = LoadReport()
        ctx = LoadContext(rooms={}, faculty_ids=self.ids, allowed={self.code} if allowed else set())
        load_envelope(self.db, env, ctx, report, "f.json")
        return report

    def classes_of(self, group: int) -> set[str]:
        self.db.expire_all()
        return set(self.db.scalars(
            select(Activity.name)
            .join(ActivityGroup, ActivityGroup.activity_id == Activity.id)
            .join(StudentGroup, StudentGroup.id == ActivityGroup.group_id)
            .where(StudentGroup.external_id == group, Activity.status != Status.CANCELLED,
                   Activity.planning_time_unit_id == self.unit.id)
        ))

    def row_ids(self) -> dict[str, uuid.UUID]:
        return {r.name: r.id for r in self.db.scalars(
            select(Activity).where(Activity.planning_time_unit_id == self.unit.id))}


LISTS = {SUB_1: [1, 3], SUB_2: [1, 4]}


def test_a_subgroup_attends_exactly_what_its_timetable_lists(db: Session) -> None:
    f = Faculty(db, "frm1")

    f.load(LISTS)

    assert f.classes_of(SUB_1) == {"Course", "Lab one"}
    assert f.classes_of(SUB_2) == {"Course", "Lab two"}
    assert f.classes_of(YEAR) == {"Course", "Not theirs"}


def test_a_group_does_not_take_the_classes_of_its_own_subgroups(db: Session) -> None:
    f = Faculty(db, "frm7")
    LEVELS[SUB_1] = 1  # SUB_1 is now a group, and SUB_2 its subgroup
    try:
        f.entries[2] = item(3, f.entries[2]["roomId"], SUB_1, "Lab one", 10)
        f.entries[3]["studyFormation"]["parentId"] = SUB_1

        f.load({SUB_1: [1, 3, 4], SUB_2: [1, 3, 4]})
    finally:
        LEVELS[SUB_1] = 0

    assert f.classes_of(SUB_1) == {"Course", "Lab one"}
    assert f.classes_of(SUB_2) == {"Course", "Lab one", "Lab two"}  # from above: kept


def test_the_first_import_with_lists_replaces_nothing(db: Session) -> None:
    f = Faculty(db, "frm2")
    f.load(None)
    before = f.row_ids()

    report = f.load(LISTS)

    assert (report.replaced, report.inserted, report.cancelled, report.held) == (0, 0, 0, [])
    assert f.row_ids() == before
    assert f.classes_of(SUB_1) == {"Course", "Lab one"}


def test_a_class_dropped_from_the_list_is_unlinked_from_the_same_row(db: Session) -> None:
    f = Faculty(db, "frm3")
    f.load(LISTS)
    before = f.row_ids()

    again = f.load(LISTS)
    dropped = f.load({SUB_1: [3], SUB_2: [1, 4]})

    assert (again.replaced, again.inserted, dropped.replaced, dropped.inserted) == (0, 0, 0, 0)
    assert f.row_ids() == before
    assert f.classes_of(SUB_1) == {"Lab one"}


def test_a_lab_that_changes_subgroup_is_still_a_different_class(db: Session) -> None:
    f = Faculty(db, "frm4")
    f.load(LISTS)
    old_id = f.row_ids()["Lab one"]
    f.entries[2]["studyFormation"] = dict(f.entries[3]["studyFormation"])

    report = f.load({SUB_1: [1], SUB_2: [1, 3, 4]}, allowed=True)

    assert (report.replaced, report.inserted) == (1, 1)
    assert db.get_one(Activity, old_id).status == Status.CANCELLED


def test_a_failed_list_keeps_the_earlier_links_and_is_reported(db: Session) -> None:
    f = Faculty(db, "frm5")
    f.load(LISTS)

    report = f.load({SUB_2: [1, 4]}, failed=(SUB_1,))

    assert (report.replaced, report.inserted) == (0, 0)
    assert f.classes_of(SUB_1) == {"Course", "Lab one"}
    assert [(subject, "kept" in reason) for _, _, subject, reason in report.warnings] == [
        (f"GRUP_{SUB_1}", True)
    ]


def test_an_admin_edited_class_is_left_alone_and_the_missing_group_is_reported(db: Session) -> None:
    f = Faculty(db, "frm6")
    f.load(None)
    course = db.get_one(Activity, f.row_ids()["Course"])
    course.is_manually_modified = True
    db.flush()

    report = f.load(LISTS)

    assert f.classes_of(SUB_1) == {"Lab one"}
    assert [(subject, f"GRUP_{SUB_1}" in reason) for _, _, subject, reason in report.warnings] == [
        ("Course", True)
    ]


def test_only_groups_and_subgroups_are_asked_and_failures_are_recorded(tmp_path) -> None:
    weekly = {"data": {"Monday": [
        {"id": 1, "studyFormation": {"id": YEAR, "level": 2}},
        {"id": 3, "studyFormation": {"id": SUB_1, "level": 0}},
        {"id": 4, "studyFormation": {"id": SUB_2, "level": 1}},
        {"id": 5, "studyFormation": None},
        "not an entry",
    ]}}
    asked: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/schedule/weekly"):
            return httpx.Response(200, json=weekly)
        asked.append(path)
        if f"/{SUB_2}/" in path:
            return httpx.Response(500)
        return httpx.Response(200, json={"data": [{"schedules": [{"id": 3}, {"id": 1}]}]})

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            return await _download_one(client, asyncio.Semaphore(2), UNIT, tmp_path, indent=None)

    result = asyncio.run(go())

    assert result.status == "ok"
    assert sorted(asked) == [
        f"/api/faculties/sti/study-formations/{formation}/schedule" for formation in (SUB_1, SUB_2)
    ]
    saved = json.loads((tmp_path / "modul_1_sti.json").read_text(encoding="utf-8"))
    assert saved["formation_classes"] == {str(SUB_1): [1, 3]}
    assert saved["formation_failed"] == [SUB_2]
