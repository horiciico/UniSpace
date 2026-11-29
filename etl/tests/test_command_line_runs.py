"""The command lines: one at a time, each run recorded, a failing exit status on trouble. No writes:
the steps and the record are stood in."""
import contextlib

import pytest

from etl import lock
from etl.professors import cli as professors
from etl.professors.load import LoadReport as ProfessorsReport
from etl.schedule import cli as schedule
from etl.schedule.loader import LoadReport


@pytest.fixture
def records(monkeypatch: pytest.MonkeyPatch) -> list:
    saved: list = []

    class Runs:
        def create(self, source, allowed):
            saved.append({"source": source, "allowed": sorted(allowed)})
            return 1

        def update(self, run_id, **values):
            saved[-1].update(values)

        def add_completed(self, run_id, code):
            saved[-1].setdefault("completed", []).append(code)

    monkeypatch.setattr("app.import_runs.create", Runs().create)
    monkeypatch.setattr("app.import_runs.update", Runs().update)
    monkeypatch.setattr("app.import_runs.add_completed", Runs().add_completed)
    return saved


def outcome(monkeypatch, report: LoadReport) -> None:
    async def fake(args, done):
        done("ing")
        return schedule.Outcome(report=report)

    monkeypatch.setattr(schedule, "_main", fake)


def test_a_clean_run_is_recorded_and_exits_zero(monkeypatch, records) -> None:
    outcome(monkeypatch, LoadReport(inserted=2))

    assert schedule.main(["--allow-cancel", "med", "--allow-cancel", "ssu"]) == 0
    (run,) = records
    assert (run["source"], run["allowed"], run["status"]) == ("cli", ["med", "ssu"], "done")
    assert run["completed"] == ["ing"]
    assert run["result"]["schedule"]["inserted"] == 2


@pytest.mark.parametrize("report", [
    LoadReport(failed=["ing"]),
    LoadReport(errors=["x"]),
    LoadReport(held=[{"faculty": "ing", "lost": 5, "total": 10}]),
])
def test_a_run_with_trouble_exits_one(monkeypatch, records, report) -> None:
    outcome(monkeypatch, report)

    assert schedule.main([]) == 1


def test_a_run_that_raises_is_recorded_as_failed(monkeypatch, records) -> None:
    async def broken(args, done):
        raise RuntimeError("someone@example.org")

    monkeypatch.setattr(schedule, "_main", broken)

    assert schedule.main([]) == 1
    assert records[0]["status"] == "failed"


@pytest.mark.parametrize("module", [schedule, professors])
def test_a_busy_lock_stops_the_command_line(monkeypatch, records, capsys, module) -> None:
    @contextlib.contextmanager
    def busy():
        raise lock.ImportBusy
        yield

    monkeypatch.setattr(lock, "import_lock", busy)

    assert module.main([]) == 1
    assert records == []
    assert "Another import is already running" in capsys.readouterr().out


def test_a_professor_run_with_a_refused_record_exits_one(monkeypatch, records) -> None:
    async def fake(args, done):
        return professors.Outcome(extracted=[], report=ProfessorsReport(failed=[("a", "DataError")]))

    monkeypatch.setattr(professors, "_main", fake)

    assert professors.main([]) == 1
    assert records[0]["status"] == "done"


@pytest.mark.parametrize(("module", "step"), [(schedule, "schedules"), (professors, "extract")])
def test_a_files_only_step_is_not_a_recorded_run(monkeypatch, records, module, step) -> None:
    async def fake(argv, done=None):
        return module.Outcome()

    monkeypatch.setattr(module, "_main", fake)

    assert module.main(["--step", step]) == 0
    assert records == []
