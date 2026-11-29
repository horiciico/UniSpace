"""The admin's data import (D-032): the schedule pipeline, then the professors pipeline (etl/), in
a background thread.

One run at a time, shared with the command lines through a database lock. Every run is recorded
(app.import_runs). Each run downloads into its own temporary folder and loads only those files.
The pipelines update and never delete; a faculty that would lose over 10% of its classes is held
until the admin starts a run that names it. Afterwards the conflict list is
checked again (app.conflicts, D-033).

Error texts of a failed save can hold email addresses, so none is returned or logged.
"""

import asyncio
import logging
import tempfile
import threading
from collections.abc import Callable, Collection
from pathlib import Path

import etl.lock as lock
from app import conflicts
from app import import_runs as runs
from app.db import SessionLocal
from etl.professors.extract import extract_faculties
from etl.professors.load import load_professors
from etl.schedule.download import download_schedules
from etl.schedule.loader import load_all
from etl.schedule.sync import fetch_faculties, sync_planning_units, upsert_faculties
from etl.summary import summarize

logger = logging.getLogger(__name__)

_IDLE: dict = {
    "status": "idle",
    "step": None,
    "started_at": None,
    "finished_at": None,
    "source": None,
    "completed": [],
    "result": None,
}
_starting = threading.Lock()
_thread: threading.Thread | None = None


def state() -> dict:
    """The state of the current or last run, whoever started it."""
    latest = runs.latest()
    if latest is None:
        return dict(_IDLE)
    if latest["status"] == "running" and not lock.is_locked():
        # Read again: the run may have saved its end and let the lock go since the first read.
        seen = latest["id"]
        latest = runs.latest() or latest
        if latest["id"] == seen and latest["status"] == "running":
            latest = {**latest, "status": "failed"}  # its process ended without saying so
    return {name: latest[name] for name in _IDLE}


def start(confirm: Collection[str] = ()) -> bool:
    """Starts a run in the background. False when one is already going. `confirm`: the faculties
    that may lose over 10% of their classes in this run."""
    global _thread
    with _starting:
        try:
            held = lock.acquire()
        except lock.ImportBusy:
            return False
        try:
            run_id = runs.create("panel", sorted(confirm))
            _thread = threading.Thread(target=_work, args=(held, run_id, set(confirm)), daemon=True)
            _thread.start()
        except BaseException:
            lock.release(held)
            raise
    return True


def wait(seconds: float) -> None:
    if _thread is not None:
        _thread.join(seconds)


def _work(held, run_id: int, allowed: set[str]) -> None:
    at: str | None = None

    def step(name: str) -> None:
        nonlocal at
        at = name
        runs.update(run_id, step=name)

    try:
        with tempfile.TemporaryDirectory() as folder:
            result = asyncio.run(
                run_pipeline(
                    Path(folder), step, allowed, lambda code: runs.add_completed(run_id, code)
                )
            )
        runs.update(run_id, status="done", step=None, result=result)
    except Exception as exc:  # the thread must always leave the "running" state
        logger.error("data import failed at %s: %s", at, type(exc).__name__)
        runs.update(run_id, status="failed")
    finally:
        lock.release(held)


async def run_pipeline(
    folder: Path,
    step: Callable[[str], None],
    allowed: Collection[str] = (),
    done: Callable[[str], None] | None = None,
) -> dict:
    """The whole import. A faculty that fails is listed and left as it is; the others go on."""
    step("faculties")
    payload = await fetch_faculties()
    with SessionLocal() as db:
        codes = upsert_faculties(db, payload)
    if not codes:
        raise ValueError("the source returned no faculty")

    step("planning_units")
    synced = await sync_planning_units()

    step("schedules")
    schedules = folder / "schedules"
    downloads = await download_schedules(None, schedules)

    step("timetable")
    report = await load_all(None, schedules, allowed, done)

    step("professors")
    professors_folder = folder / "professors"
    extracted = await extract_faculties(codes, professors_folder)
    professors = load_professors(
        professors_folder, complete=all(r.status == "ok" for r in extracted)
    )

    step("clashes")
    return summarize(synced, downloads, report, extracted, professors, conflicts.check_now())
