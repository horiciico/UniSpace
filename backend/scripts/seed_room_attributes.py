"""Seeds room attributes: the field inventory, then random specifications for other rooms.

    docker compose run --rm backend python scripts/seed_room_attributes.py            # dry run
    docker compose run --rm backend python scripts/seed_room_attributes.py --apply    # writes

Fill-only: a value that already exists (capacity, projector, boards, notes) is never changed. The
inventory (rooms_inventory.json, next to this file) fills its rooms and marks them field-verified.
Then --count rooms (default 60) of the other rooms that belong to a faculty are picked at random,
spread evenly over the faculties, and given random specifications; they are not marked verified.
The pick is repeatable: the same --seed gives the same rooms, and a second run changes nothing more.
"""

import argparse
import sys
from pathlib import Path
from urllib.parse import urlsplit

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--apply", action="store_true", help="write the changes (default: dry run)")
    parser.add_argument("--count", type=int, default=60, help="random rooms to seed (default 60)")
    parser.add_argument("--seed", type=int, default=2026, help="random seed (default 2026)")
    parser.add_argument("--inventory", type=Path, default=None, help="the inventory JSON file")
    args = parser.parse_args()
    if args.count < 0:
        parser.error("--count cannot be negative")

    from app import room_seed
    from app.config import DATABASE_URL
    from app.db import SessionLocal

    inventory = room_seed.load_inventory(args.inventory or room_seed.DEFAULT_INVENTORY)
    print(f"Database: {urlsplit(DATABASE_URL).path.lstrip('/')}")
    with SessionLocal() as db:
        print(room_seed.run(db, inventory, args.count, args.seed, args.apply))
        if args.apply:
            db.commit()
        else:
            db.rollback()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
