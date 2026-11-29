"""One import at a time, across processes: a PostgreSQL advisory lock. Writes nothing."""
import pytest

from etl import lock


def test_a_second_holder_is_refused_until_the_first_lets_go() -> None:
    with lock.import_lock():
        assert lock.is_locked()
        with pytest.raises(lock.ImportBusy):
            with lock.import_lock():
                pass
    assert not lock.is_locked()


def test_the_lock_is_let_go_after_an_error() -> None:
    with pytest.raises(RuntimeError):
        with lock.import_lock():
            raise RuntimeError("x")

    assert not lock.is_locked()
