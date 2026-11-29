"""The record of each import run (D-032)."""

import pytest
from sqlalchemy.orm import Session

from app import import_runs


@pytest.fixture
def runs(db: Session, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(
        import_runs,
        "SessionLocal",
        lambda: Session(bind=db.connection(), join_transaction_mode="create_savepoint"),
    )
    return import_runs


def test_a_run_is_recorded_with_its_finished_faculties_and_result(runs) -> None:
    first = runs.create("cli", [])
    second = runs.create("panel", ["med"])
    runs.add_completed(second, "dre")
    runs.add_completed(second, "med")
    runs.update(second, status="done", step=None, result={"clashes": []})

    latest = runs.latest()

    assert first != second
    assert (latest["id"], latest["source"], latest["status"]) == (second, "panel", "done")
    assert latest["allowed"] == ["med"]
    assert latest["completed"] == ["dre", "med"]
    assert latest["result"] == {"clashes": []}
    assert latest["started_at"] and latest["finished_at"]
