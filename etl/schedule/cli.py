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
"""

import argparse
import asyncio

from app.db import SessionLocal
from etl.schedule.download import download_schedules, format_download_summary
from etl.schedule.sync import (
    fetch_faculties,
    format_summary,
    sync_planning_units,
    upsert_faculties,
)


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="ULBS schedule ETL")
    parser.add_argument("--step", choices=("all", "sync", "schedules", "load"), default="all",
                        help="all = steps 1-4 (default); sync = faculties and planning units; "
                             "schedules = weekly schedule files; load = download and write to the database")
    parser.add_argument("--faculty", help="one faculty code, e.g. sti (default: all faculties)")
    parser.add_argument("--year", type=int, help="academic year (default: the current year)")
    return parser.parse_args(argv)


async def _run_sync(args: argparse.Namespace) -> bool:
    """Steps 1 and 2. Returns False when a requested faculty is not in the database."""
    payload = await fetch_faculties()
    with SessionLocal() as db:
        codes = upsert_faculties(db, payload)
    print("Faculties stored:", len(codes))

    results = await sync_planning_units(args.faculty, args.year)
    if args.faculty and not results:
        print(f"Faculty '{args.faculty}' is not in the database. Known codes: {', '.join(codes)}")
        return False
    print(format_summary(results))
    return True


async def _run_schedules(args: argparse.Namespace) -> None:
    """Step 3 on its own: the files, in data/schedules."""
    results = await download_schedules(args.faculty)
    if not results:
        print(f"No current planning unit found{' for ' + args.faculty if args.faculty else ''}. "
              "Run the sync step first.")
        return
    print()
    print(format_download_summary(results))


async def _run_load(args: argparse.Namespace) -> None:
    """Steps 3 and 4. Imported here so that the CLI does not depend on the loader at import time."""
    from etl.schedule.loader import run_fresh

    await run_fresh(args.faculty)


async def _main(argv: list[str] | None = None) -> None:
    args = _parse_args(argv)
    if args.step in ("all", "sync"):
        if not await _run_sync(args):
            return
    if args.step == "schedules":
        await _run_schedules(args)
    if args.step in ("all", "load"):
        if args.step == "all":
            print()
        await _run_load(args)


if __name__ == "__main__":
    asyncio.run(_main())

