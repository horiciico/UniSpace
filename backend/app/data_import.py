"""The admin's data import (D-032): the schedule pipeline, then the professors pipeline (etl/), in
a background thread.

One run at a time, shared with the command lines through a database lock. Every run is recorded
(app.import_runs). Each run downloads into its own temporary folder and loads only those files.
The pipelines update and never delete; a faculty that would lose over 10% of its classes is held
until the admin starts a run that names it. Afterwards the run lists the imported classes that
clash with an approved booking, a moved class or an exam.

Error texts of a failed save can hold email addresses, so none is returned or logged.
"""

import asyncio
import logging
import tempfile
import threading
from collections.abc import Callable, Collection
from datetime import date
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

import etl.lock as lock
from app import import_runs as runs
from app.db import SessionLocal
from app.models import (
    Activity,
    ActivityGroup,
    ActivityType,
    Booking,
    BookingStatus,
    Classroom,
    Status,
)
from app.planning import Occurrence, hhmm, local_today, occurrences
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
    with SessionLocal() as db:
        clashes = find_clashes(db, local_today())

    return summarize(synced, downloads, report, extracted, professors, clashes)


def _groups(db: Session, activity_id) -> set:
    return set(
        db.scalars(
            select(ActivityGroup.group_id).where(ActivityGroup.activity_id == activity_id)
        ).all()
    )


def find_clashes(db: Session, first: date) -> list[dict]:
    """From `first` on: the approved bookings, moved classes and exams that overlap an imported
    weekly class. A booking clashes by room; a moved class or exam also by professor or group."""
    imported: dict[date, list[Occurrence]] = {}

    def classes_on(day: date) -> list[Occurrence]:
        if day not in imported:
            imported[day] = occurrences(
                db, day, day, Activity.external_id.is_not(None), Activity.specific_date.is_(None)
            )
        return imported[day]

    found: list[dict] = []

    def check(day, start, end, room, what, title, professor_id=None, groups=frozenset()) -> None:
        for other in classes_on(day):
            from_time = other.start_time or other.activity.start_time
            to_time = other.end_time or other.activity.end_time
            if not (from_time < end and start < to_time):
                continue
            reasons = []
            if other.activity.classroom_id == room.id:
                reasons.append("room")
            if professor_id is not None and other.activity.professor_id == professor_id:
                reasons.append("professor")
            if groups and groups & _groups(db, other.activity.id):
                reasons.append("group")
            if not reasons:
                continue
            found.append(
                {
                    "date": day.isoformat(),
                    "start": hhmm(start),
                    "end": hhmm(end),
                    "room": room.name,
                    "what": what,
                    "title": title,
                    "class_start": hhmm(from_time),
                    "class_end": hhmm(to_time),
                    "class_room": other.activity.classroom.name,
                    "reasons": reasons,
                }
            )

    bookings = db.execute(
        select(Booking, Classroom)
        .join(Classroom, Classroom.id == Booking.classroom_id)
        .where(Booking.status == BookingStatus.APPROVED, Booking.specific_date >= first)
    ).all()
    for booking, room in bookings:
        check(
            booking.specific_date,
            booking.start_time,
            booking.end_time,
            room,
            "booking",
            booking.title,
        )
    one_offs = db.scalars(
        select(Activity)
        .options(joinedload(Activity.classroom))
        .where(
            Activity.specific_date >= first,
            Activity.external_id.is_(None),
            Activity.status != Status.CANCELLED,
        )
    ).all()
    for one_off in one_offs:
        check(
            one_off.specific_date,
            one_off.start_time,
            one_off.end_time,
            one_off.classroom,
            "exam" if one_off.type == ActivityType.EXAM else "class",
            one_off.name,
            one_off.professor_id,
            _groups(db, one_off.id),
        )
    return sorted(found, key=lambda c: (c["date"], c["start"], c["room"]))
