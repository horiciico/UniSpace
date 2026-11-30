"""Professors ETL command line. An admin runs it on demand; the two steps can run on their own.

Run after the schedule sync (it reads the faculty codes from the database). The migrations run first:
    docker compose --profile etl run --rm --entrypoint sh etl -c "alembic upgrade head && python -m etl.professors.cli"
    ... python -m etl.professors.cli --step extract            # only the files, to look at them
    ... python -m etl.professors.cli --step load --faculty ing  # download and store one faculty

A load stores only what the same run downloaded, into a temporary folder. The files that
`--step extract` leaves in data/professors are never loaded.

One import runs at a time, each run is recorded, and the exit status is 1 when anything did not
go through.
"""

import argparse
import asyncio
import sys
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Faculty
from etl.professors.extract import ExtractResult, extract_faculties
from etl.professors.load import LoadReport, load_professors
from etl.recorded_run import recorded_run


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="ULBS professors ETL")
    parser.add_argument("--step", choices=("all", "extract", "load"), default="all",
                        help="all or load = download and store (default); extract = only write the files")
    parser.add_argument("--faculty", help="one faculty code, e.g. ing (default: all faculties)")
    return parser.parse_args(argv)


def _faculty_codes(faculty: str | None) -> list[str]:
    with SessionLocal() as db:
        query = select(Faculty.code).order_by(Faculty.code)
        if faculty is not None:
            query = query.where(Faculty.code == faculty)
        return list(db.scalars(query).all())


def format_extract(results: list[ExtractResult]) -> str:
    lines = []
    for r in results:
        if r.status == "ok":
            lines.append(f"[{r.code}] ok: {r.stored} professors, {r.skipped} skipped -> {r.path}")
        else:
            lines.append(f"[{r.code}] FAILED: {r.note}")
    return "\n".join(lines)


def format_load(report: LoadReport) -> str:
    lines = [
        f"files read: {len(report.files)}   errors: {len(report.errors)}",
        f"added: {report.created}   updated: {report.updated}   unchanged: {report.unchanged}",
        f"distinct professors: {report.records}   same id in several faculties: {report.repeated_ids}",
        f"records left out, same email as another id: {report.merged_emails}",
        f"moved to a new id (same email, full run): {len(report.rekeyed)}",
        f"stored (inserted or updated): {report.stored}",
        f"refused by the database (email held by another stored id): {len(report.email_conflicts)}",
        f"could not be saved: {len(report.failed)}",
    ]
    lines.extend(f"  error: {error}" for error in report.errors)
    lines.extend(f"  warning: {warning}" for warning in report.warnings)
    lines.extend(f"  refused, id {pid}" for pid in report.email_conflicts)
    lines.extend(f"  failed, id {pid}: {reason}" for pid, reason in report.failed)
    lines.extend(f"  new email at the source, old one kept, id {p['id']}" for p in report.email_changes)
    lines.extend(f"  no longer listed, kept, id {p['id']}" for p in report.missing)
    return "\n".join(lines)


@dataclass
class Outcome:
    """What a command-line run did, for its record and exit status."""

    extracted: list[ExtractResult] = field(default_factory=list)
    report: LoadReport | None = None
    stopped: bool = False  # no faculty to work on

    def trouble(self) -> bool:
        report = self.report
        return (
            self.stopped
            or any(r.status != "ok" for r in self.extracted)
            or bool(report and (report.errors or report.failed or report.email_conflicts))
        )


async def _extract_and_load(codes: list[str], faculty: str | None, outcome: Outcome) -> None:
    """Download into a temporary folder and store exactly those files: an older file could put
    old names, emails or ids back. A faculty that was not downloaded makes the run partial."""
    with tempfile.TemporaryDirectory() as folder:
        outcome.extracted = await extract_faculties(codes, Path(folder))
        print(format_extract(outcome.extracted))
        outcome.report = load_professors(
            Path(folder), faculty=faculty, complete=all(r.status == "ok" for r in outcome.extracted)
        )
    print()
    print(format_load(outcome.report))


async def _main(
    argv: list[str] | None = None, done: Callable[[str], None] | None = None,
    step: Callable[[str], None] | None = None,
) -> Outcome:
    args = _parse_args(argv)
    outcome = Outcome()
    codes = _faculty_codes(args.faculty)
    if not codes:
        print("No faculty found in the database. Run the schedule sync step first.")
        outcome.stopped = True
        return outcome
    if args.step == "extract":
        outcome.extracted = await extract_faculties(codes)
        print(format_extract(outcome.extracted))
    else:
        if step is not None:
            step("professors")
        await _extract_and_load(codes, args.faculty, outcome)
    return outcome


def main(argv: list[str] | None = None) -> int:
    from etl.summary import summarize

    args = _parse_args(argv)
    if args.step == "extract":  # only writes files to look at: not an import
        return 1 if asyncio.run(_main(argv)).trouble() else 0

    def work(done: Callable[[str], None], step: Callable[[str], None]) -> tuple[dict, bool]:
        outcome = asyncio.run(_main(argv, done, step))
        return summarize(extracted=outcome.extracted, professors=outcome.report), outcome.trouble()

    return recorded_run(work)


if __name__ == "__main__":
    sys.exit(main())
