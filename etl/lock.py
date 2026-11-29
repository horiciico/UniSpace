"""One import at a time, across the admin panel and the command lines (D-032).

A PostgreSQL advisory lock held on its own connection: it lasts until release, and the database
drops it by itself when the holding process dies.
"""

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.db import engine

KEY = 720320032  # any fixed number that no other lock of this app uses
BUSY_MESSAGE = "Another import is already running (from the admin panel or a command line)."


class ImportBusy(RuntimeError):
    """Somebody else holds the lock."""


def acquire() -> Connection:
    """Take the lock; the returned connection holds it until `release`. Raises ImportBusy."""
    connection = engine.connect()
    got = connection.scalar(text("SELECT pg_try_advisory_lock(:key)"), {"key": KEY})
    connection.commit()  # the lock belongs to the session, not to this transaction
    if not got:
        connection.close()
        raise ImportBusy(BUSY_MESSAGE)
    return connection


def release(connection: Connection) -> None:
    try:
        connection.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": KEY})
        connection.commit()
    finally:
        connection.close()


@contextmanager
def import_lock() -> Iterator[None]:
    connection = acquire()
    try:
        yield
    finally:
        release(connection)


def is_locked() -> bool:
    """Whether any process holds the lock. Only looks: it never takes it."""
    with engine.connect() as connection:
        return bool(
            connection.scalar(
                text(
                    "SELECT EXISTS (SELECT 1 FROM pg_locks WHERE locktype = 'advisory' AND granted"
                    " AND classid = 0 AND objid = :key AND objsubid = 1 AND database ="
                    " (SELECT oid FROM pg_database WHERE datname = current_database()))"
                ),
                {"key": KEY},
            )
        )
