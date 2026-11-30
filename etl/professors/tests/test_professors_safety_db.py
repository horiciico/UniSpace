"""D-032 for professors: emails, removals, counts. PostgreSQL, rolled back per test."""
import uuid

from sqlalchemy.orm import Session

from app.models import Professor, Role, User
from etl.professors.load import LoadReport, sync_professors, upsert_professors
from etl.professors.tests.test_professors_load_db import db, migrated, rec  # noqa: F401


def sync(db: Session, *records: dict, full_run: bool = True) -> LoadReport:
    report = LoadReport()
    sync_professors(db, [("a.json", {"professors": list(records)})], full_run, report)
    db.expire_all()
    return report


def tagged(name: str = "Ana") -> dict:
    return rec(name=name, email=f"{uuid.uuid4().hex[:10]}@example.org")


def test_a_professor_with_an_account_keeps_the_stored_email(db: Session) -> None:
    person = tagged()
    upsert_professors(db, [person], LoadReport())
    db.add(User(email=person["email"], name="U", role=Role.PROFESSOR))
    db.flush()

    report = sync(db, {**person, "name": "Ana Maria", "email": "new." + person["email"]}, full_run=False)

    stored = db.get(Professor, uuid.UUID(person["id"]))
    assert (stored.email, stored.name) == (person["email"], "Ana Maria")
    assert report.email_changes == [{"id": person["id"], "name": "Ana Maria"}]


def test_without_an_account_the_new_email_is_stored_and_listed(db: Session) -> None:
    person = tagged()
    upsert_professors(db, [person], LoadReport())

    report = sync(db, {**person, "email": "new." + person["email"]}, full_run=False)

    assert db.get(Professor, uuid.UUID(person["id"])).email == "new." + person["email"]
    assert report.email_changes == []


def test_a_professor_no_longer_listed_is_reported_and_kept_on_a_full_run_only(db: Session) -> None:
    gone, here = tagged("Gone"), tagged()
    upsert_professors(db, [gone, here], LoadReport())
    item = {"id": gone["id"], "name": "Gone"}

    assert item in sync(db, here).missing
    assert sync(db, here, full_run=False).missing == []
    assert db.get(Professor, uuid.UUID(gone["id"])) is not None


def test_the_counts_tell_added_changed_and_unchanged_apart(db: Session) -> None:
    same, changed = tagged(), tagged()
    upsert_professors(db, [same, changed], LoadReport())

    report = sync(db, same, {**changed, "name": "Other"}, tagged(), full_run=False)

    assert (report.created, report.updated, report.unchanged, report.stored) == (1, 1, 1, 3)
