"""Schedule ETL command line. Runs the steps in order; each step lives in its own module.

Run through the compose profile. One command runs all four steps:
    docker compose --profile etl run --rm etl                          # all faculties, steps 1-4
    docker compose --profile etl run --rm etl --faculty sti            # one faculty, steps 1-4
Partial runs:
    docker compose --profile etl run --rm etl --step sync              # steps 1 and 2 only
    docker compose --profile etl run --rm etl --step schedules         # step 3 only, to look at the files
    docker compose --profile etl run --rm etl --step load              # steps 3 and 4 (needs step 2 done)

Step 4 loads only what the same run downloaded, into a temporary folder. The files that
`--step schedules` leaves in data/schedules are never loaded.

One import runs at a time, each run is recorded, and the exit status is 1 when anything did not
go through. A faculty that would lose over 10% of its classes is left as it was until it is named
with `--allow-cancel CODE` (repeat it for more).
"""

import argparse
import asyncio
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from app.db import SessionLocal
from etl.recorded_run import recorded_run
from etl.schedule.download import DownloadResult, download_schedules, format_download_summary
from etl.schedule.sync import (
    SyncResult,
    fetch_faculties,
    format_summary,
    sync_planning_units,
    upsert_faculties,
)

if TYPE_CHECKING:
    from etl.schedule.loader import LoadReport


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="ULBS schedule ETL")
    parser.add_argument("--step", choices=("all", "sync", "schedules", "load"), default="all",
                        help="all = steps 1-4 (default); sync = faculties and planning units; "
                             "schedules = weekly schedule files; load = download and write to the database")
    parser.add_argument("--faculty", help="one faculty code, e.g. sti (default: all faculties)")
    parser.add_argument("--year", type=int, help="academic year (default: the current year)")
    parser.add_argument("--allow-cancel", action="append", default=[], metavar="CODE",
                        help="apply this faculty's changes even above 10% lost")
    return parser.parse_args(argv)


@dataclass
class Outcome:
    """What a command-line run did, for its record and exit status."""

    synced: list[SyncResult] = field(default_factory=list)
    downloads: list[DownloadResult] = field(default_factory=list)
    report: "LoadReport | None" = None  # when the load step ran
    stopped: bool = False  # a requested faculty is not there
    step: Callable[[str], None] = lambda name: None  # records the step a run is at

    def trouble(self) -> bool:
        report = self.report
        return (
            self.stopped
            or any(r.status == "error" for r in self.synced)
            or any(r.status != "ok" for r in self.downloads)
            or bool(report and (report.failed or report.errors or report.held or report.empty))
        )


async def _run_sync(args: argparse.Namespace, outcome: Outcome) -> bool:
    """Steps 1 and 2. Returns False when a requested faculty is not in the database."""
    outcome.step("faculties")
    payload = await fetch_faculties()
    with SessionLocal() as db:
        codes = upsert_faculties(db, payload)
    if not codes:
        raise ValueError("the source returned no faculty")
    print("Faculties stored:", len(codes))

    outcome.step("planning_units")
    outcome.synced = await sync_planning_units(args.faculty, args.year)
    if args.faculty and not outcome.synced:
        print(f"Faculty '{args.faculty}' is not in the database. Known codes: {', '.join(codes)}")
        outcome.stopped = True
        return False
    print(format_summary(outcome.synced))
    return True


async def _run_schedules(args: argparse.Namespace, outcome: Outcome) -> None:
    """Step 3 on its own: the files, in data/schedules."""
    outcome.downloads = await download_schedules(args.faculty)
    if not outcome.downloads:
        print(f"No current planning unit found{' for ' + args.faculty if args.faculty else ''}. "
              "Run the sync step first.")
        return
    print()
    print(format_download_summary(outcome.downloads))


async def _run_load(args: argparse.Namespace, outcome: Outcome, done: Callable[[str], None] | None) -> None:
    """Steps 3 and 4. Imported here so that the CLI does not depend on the loader at import time."""
    from etl.schedule.loader import run_fresh

    outcome.downloads, outcome.report = await run_fresh(
        args.faculty, args.allow_cancel, done, outcome.step
    )


async def _main(
    argv: list[str] | None = None, done: Callable[[str], None] | None = None,
    step: Callable[[str], None] | None = None,
) -> Outcome:
    args = _parse_args(argv)
    outcome = Outcome()
    if step is not None:
        outcome.step = step
    if args.step in ("all", "sync"):
        if not await _run_sync(args, outcome):
            return outcome
    if args.step == "schedules":
        await _run_schedules(args, outcome)
    if args.step in ("all", "load"):
        if args.step == "all":
            print()
        await _run_load(args, outcome, done)
    return outcome


def main(argv: list[str] | None = None) -> int:
    from app import conflicts
    from etl.summary import summarize  # imports the loader

    args = _parse_args(argv)
    if args.step == "schedules":  # only writes files to look at: not an import
        return 1 if asyncio.run(_main(argv)).trouble() else 0

    def work(done: Callable[[str], None], step: Callable[[str], None]) -> tuple[dict, bool]:
        outcome = asyncio.run(_main(argv, done, step))
        waiting = None
        if outcome.report is not None:  # the timetable was loaded: check it for overlaps
            step("clashes")
            waiting = conflicts.check_now()
            print(f"conflicts to resolve: {waiting} (see the Data import tab)")
        result = summarize(outcome.synced, outcome.downloads, outcome.report, conflicts=waiting)
        return result, outcome.trouble()

    return recorded_run(work, args.allow_cancel)


if __name__ == "__main__":
    sys.exit(main())
