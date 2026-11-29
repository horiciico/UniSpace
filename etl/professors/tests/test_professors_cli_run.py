"""Professors command line: what runs for each step, and what it prints. The steps are replaced; no network, no database
(except the faculty query, which runs against the test session)."""
import asyncio
import inspect
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy.orm import Session

from app.db import engine
from app.models import Faculty
from etl.professors import cli
from etl.professors.extract import ExtractResult
from etl.professors.load import LoadReport, load_professors


@pytest.fixture(scope="session")
def migrated() -> None:
    command.upgrade(Config("alembic.ini"), "head")


@pytest.fixture
def db(migrated: None) -> Iterator[Session]:
    connection = engine.connect()
    outer = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        outer.rollback()
        connection.close()


def test_the_faculty_codes_come_from_the_faculties_table(db: Session, monkeypatch) -> None:
    code = f"t{uuid.uuid4().hex[:6]}"
    db.add(Faculty(code=code, name="Test"))
    db.flush()
    # Each call opens its own session on the test connection, so the closed session does not drop the rows.
    monkeypatch.setattr(cli, "SessionLocal", lambda: Session(bind=db.connection(), join_transaction_mode="create_savepoint"))

    assert code in cli._faculty_codes(None)
    assert cli._faculty_codes(code) == [code]
    assert cli._faculty_codes("no-such-faculty") == []


def test_no_faculties_stops_with_a_message(monkeypatch, capsys) -> None:
    monkeypatch.setattr(cli, "_faculty_codes", lambda faculty: [])
    asyncio.run(cli._main([]))
    assert "No faculty found" in capsys.readouterr().out


def test_extract_then_load_prints_both_results(monkeypatch, capsys) -> None:
    async def fake_extract(codes, output_dir):
        return [
            ExtractResult("ing", "ok", stored=2, skipped=1, path="data/professors/ing.json"),
            ExtractResult("sti", "error", note="HTTP error: 500"),
        ]

    monkeypatch.setattr(cli, "_faculty_codes", lambda faculty: ["ing", "sti"])
    monkeypatch.setattr(cli, "extract_faculties", fake_extract)
    monkeypatch.setattr(
        cli, "load_professors",
        lambda directory, faculty=None, complete=True: LoadReport(files=["ing.json"], records=2, stored=2,
                                        warnings=["duplicate email: id a left out, id b kept"],
                                        errors=["bad.json: cannot read"], email_conflicts=["c"]),
    )

    asyncio.run(cli._main([]))

    out = capsys.readouterr().out
    assert "[ing] ok: 2 professors, 1 skipped -> data/professors/ing.json" in out
    assert "[sti] FAILED: HTTP error: 500" in out
    assert "warning: duplicate email" in out
    assert "error: bad.json: cannot read" in out
    assert "refused, id c" in out


@pytest.mark.parametrize("argv", [["--step", "load", "--faculty", "ing"], ["--faculty", "ing"]])
def test_a_load_downloads_afresh_and_loads_only_that(monkeypatch, capsys, argv) -> None:
    seen: dict = {}

    async def fake_extract(codes, output_dir):
        seen["extracted"] = (codes, output_dir)
        return [ExtractResult("ing", "ok")]

    def fake_load(directory, faculty=None, complete=True):
        seen["loaded"] = (directory, faculty, complete)
        return LoadReport()

    monkeypatch.setattr(cli, "_faculty_codes", lambda faculty: ["ing"])
    monkeypatch.setattr(cli, "extract_faculties", fake_extract)
    monkeypatch.setattr(cli, "load_professors", fake_load)

    asyncio.run(cli._main(argv))

    codes, folder = seen["extracted"]
    assert codes == ["ing"]
    assert seen["loaded"] == (folder, "ing", True)
    assert folder.resolve() != Path("data/professors").resolve()
    assert not folder.exists()  # temporary: nothing is left to be loaded again
    assert "distinct professors: 0" in capsys.readouterr().out


def test_a_faculty_that_was_not_downloaded_makes_the_load_partial(monkeypatch) -> None:
    seen: dict = {}

    async def fake_extract(codes, output_dir):
        return [ExtractResult("ing", "ok"), ExtractResult("sti", "error", note="HTTP error: 500")]

    def fake_load(directory, faculty=None, complete=True):
        seen["complete"] = complete
        return LoadReport()

    monkeypatch.setattr(cli, "_faculty_codes", lambda faculty: ["ing", "sti"])
    monkeypatch.setattr(cli, "extract_faculties", fake_extract)
    monkeypatch.setattr(cli, "load_professors", fake_load)

    asyncio.run(cli._main(["--step", "load"]))

    assert seen["complete"] is False


def test_the_professor_load_has_no_default_folder() -> None:
    # Only the signature is looked at: calling it would load real files if a default came back.
    folder = inspect.signature(load_professors).parameters["directory"]

    assert folder.default is inspect.Parameter.empty


def test_extract_only_does_not_load(monkeypatch, capsys) -> None:
    loads = []

    async def fake_extract(codes):
        return []

    monkeypatch.setattr(cli, "_faculty_codes", lambda faculty: ["ing"])
    monkeypatch.setattr(cli, "extract_faculties", fake_extract)
    monkeypatch.setattr(cli, "load_professors", lambda faculty=None: loads.append(1) or LoadReport())

    asyncio.run(cli._main(["--step", "extract"]))

    assert loads == []


def test_the_summary_lists_each_record_that_failed() -> None:
    text = cli.format_load(LoadReport(failed=[("abc", "DataError (SQLSTATE 22001)")]))

    assert "could not be saved: 1" in text
    assert "failed, id abc: DataError (SQLSTATE 22001)" in text
