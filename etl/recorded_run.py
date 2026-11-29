"""A command-line import: one at a time, recorded like a panel run, with an exit status (D-032)."""

from collections.abc import Callable, Iterable

from app import import_runs
from etl import lock

# work(done) does the steps, calls done(faculty_code) as each faculty is saved, and returns the
# report to record and whether anything did not go through.
Work = Callable[[Callable[[str], None]], tuple[dict, bool]]


def recorded_run(work: Work, allowed: Iterable[str] = ()) -> int:
    """0 when everything went through, 1 otherwise."""
    try:
        with lock.import_lock():
            run_id = import_runs.create("cli", sorted(allowed))
            try:
                result, trouble = work(lambda code: import_runs.add_completed(run_id, code))
            except Exception as exc:  # its text can hold names or emails: only the class is shown
                print(f"Import failed: {type(exc).__name__}")
                import_runs.update(run_id, status="failed")
                return 1
            import_runs.update(run_id, status="done", step=None, result=result)
            return 1 if trouble else 0
    except lock.ImportBusy:
        print(lock.BUSY_MESSAGE)
        return 1
