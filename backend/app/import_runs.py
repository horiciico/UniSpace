"""The stored record of each import run (D-032): its state, finished faculties and report.

Each call commits on its own, so what is recorded survives a run that dies.
"""

from datetime import UTC, datetime

from sqlalchemy import select

from app.db import SessionLocal
from app.models import ImportRun


def create(source: str, allowed: list[str]) -> int:
    with SessionLocal() as db:
        run = ImportRun(source=source, status="running", allowed=list(allowed), completed=[])
        db.add(run)
        db.commit()
        return run.id


def update(run_id: int, **values) -> None:
    with SessionLocal() as db:
        run = db.get_one(ImportRun, run_id)
        for name, value in values.items():
            setattr(run, name, value)
        if run.status != "running":
            run.finished_at = datetime.now(UTC)
        db.commit()


def add_completed(run_id: int, code: str) -> None:
    with SessionLocal() as db:
        run = db.get_one(ImportRun, run_id)
        run.completed = [*run.completed, code]  # a new list, so the change is seen
        db.commit()


def latest() -> dict | None:
    with SessionLocal() as db:
        run = db.scalar(select(ImportRun).order_by(ImportRun.id.desc()).limit(1))
        if run is None:
            return None
        return {
            "id": run.id,
            "source": run.source,
            "status": run.status,
            "step": run.step,
            "started_at": run.started_at.isoformat(timespec="seconds"),
            "finished_at": run.finished_at.isoformat(timespec="seconds")
            if run.finished_at
            else None,
            "allowed": run.allowed,
            "completed": run.completed,
            "result": run.result,
        }
