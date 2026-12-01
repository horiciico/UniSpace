"""Shared by every ETL pipeline: small helpers that do not depend on one pipeline."""

import json
import os
from pathlib import Path

DEFAULT_SCHEDULE_URL = "https://schedule.ulbsibiu.ro"


def schedule_base_url(value: str | None) -> str:
    """The timetable site's address: `value` (ULBS_SCHEDULE_URL) without spaces or a trailing slash,
    else the university's own site. Set it only to reach the site through a relay."""
    cleaned = (value or "").strip().rstrip("/")
    return cleaned or DEFAULT_SCHEDULE_URL


SCHEDULE_BASE_URL = schedule_base_url(os.environ.get("ULBS_SCHEDULE_URL"))


def describe_db_error(exc: Exception) -> str:
    """The error's class and SQLSTATE only: its message and parameters can hold names and emails."""
    code = getattr(getattr(exc, "orig", None), "sqlstate", None)
    return f"{type(exc).__name__} (SQLSTATE {code})" if code else type(exc).__name__


def write_json_atomic(path: Path, document: dict, indent: int | None) -> int:
    """Write UTF-8 JSON to a temporary file, then rename it. Returns the file size in bytes.

    A failed or interrupted write never leaves a half-written file under the final name.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.parent / (path.name + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(document, handle, ensure_ascii=False, indent=indent)
    os.replace(temporary, path)
    return path.stat().st_size

