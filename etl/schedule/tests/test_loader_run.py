"""The command line loads only files it has just downloaded. No network: the download is stood in."""

import asyncio
import inspect
from pathlib import Path

import pytest
from sqlalchemy.exc import SQLAlchemyError

from etl.schedule import cli, loader
from etl.schedule.download import DownloadResult
from etl.schedule.loader import LoadReport


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> dict:
    """Stands in for the download and the load; records the folders and what was in them."""
    seen: dict = {"downloads": [], "loads": []}

    async def download(faculty, folder: Path):
        (folder / "fresh.json").write_text("{}", encoding="utf-8")
        seen["downloads"].append((faculty, folder))
        return [DownloadResult("ing", "ok")]

    async def load(faculty, folder: Path, *more):
        seen["loads"].append((faculty, folder, sorted(p.name for p in folder.glob("*.json"))))
        return LoadReport(files_loaded=["fresh.json"])

    async def no_sync(args, outcome):
        return True

    monkeypatch.setattr(loader, "download_schedules", download)
    monkeypatch.setattr(loader, "load_all", load)
    monkeypatch.setattr(cli, "_run_sync", no_sync)
    return seen


@pytest.mark.parametrize("argv", [["--step", "load", "--faculty", "ing"], ["--faculty", "ing"]])
def test_the_cli_downloads_afresh_and_loads_only_that(calls: dict, argv: list[str]) -> None:
    asyncio.run(cli._main(argv))

    assert len(calls["downloads"]) == 1
    faculty, folder = calls["downloads"][0]
    assert calls["loads"] == [("ing", folder, ["fresh.json"])]
    assert faculty == "ing"
    assert folder.resolve() != loader.Path("data/schedules").resolve()
    assert not folder.exists()  # temporary: nothing is left to be loaded again


def test_the_loader_module_run_by_itself_downloads_afresh_too(calls: dict) -> None:
    asyncio.run(loader._main([]))

    assert len(calls["downloads"]) == 1
    assert calls["loads"][0][1] == calls["downloads"][0][1]


def test_the_load_has_no_default_folder() -> None:
    # Only the signature is looked at: calling it would load real files if a default came back.
    folder = inspect.signature(loader.load_all).parameters["schedules_dir"]

    assert folder.default is inspect.Parameter.empty


def test_no_current_unit_is_said_and_loads_nothing(calls: dict, monkeypatch, capsys) -> None:
    async def nothing(faculty, folder):
        return []

    monkeypatch.setattr(loader, "download_schedules", nothing)

    asyncio.run(cli._main(["--step", "load"]))

    assert calls["loads"] == []
    assert "No current planning unit found" in capsys.readouterr().out


def test_a_file_that_fails_in_the_database_is_reported_without_its_values(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    (tmp_path / "a.json").write_text('{"faculty_code": "zz"}', encoding="utf-8")

    async def rooms(client, codes):
        return {}

    def broken(*args):
        raise SQLAlchemyError("parameters: someone@example.org")

    monkeypatch.setattr(loader, "fetch_rooms", rooms)
    monkeypatch.setattr(loader, "load_envelope", broken)

    report = asyncio.run(loader.load_all(None, tmp_path))

    assert report.failed == ["zz"]
    assert report.errors == ["a.json: database error: SQLAlchemyError"]
