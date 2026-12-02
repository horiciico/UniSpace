"""Announcements (C-014, D-041): /api/announcements, who may post, who sees which, the email on
posting, and the automatic ones made when a professor moves a class or schedules an exam.

DB tests run against the rolled-back `db` fixture (PATTERN-005, PATTERN-006). Dates: the planning
unit starts on Monday 2026-10-05; the clock is fixed to Monday 2026-11-23 so dates are future ones.
"""

import uuid
from collections.abc import Iterator
from datetime import date, datetime, time

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import oauth
from app.db import get_db
from app.main import app
from app.models import (
    AcademicPeriod,
    AcademicPeriodType,
    Activity,
    ActivityGroup,
    ActivityType,
    Announcement,
    Classroom,
    Faculty,
    Parity,
    PlanningTimeUnit,
    PlanningUnitType,
    Priority,
    Professor,
    Role,
    StudentGroup,
    User,
)
from app.planning import LOCAL_TZ

NOW = datetime(2026, 11, 23, 12, 0, tzinfo=LOCAL_TZ)


@pytest.fixture(autouse=True)
def fixed_clock(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.routers.professors.local_now", lambda: NOW)
    monkeypatch.setattr("app.routers.professors.local_today", lambda: NOW.date())


@pytest.fixture(autouse=True)
def reset_overrides() -> Iterator[None]:
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def sent(monkeypatch: pytest.MonkeyPatch) -> list[dict]:
    """The announcement emails that would be sent (the real sender is replaced)."""
    mails: list[dict] = []

    def fake(to_email, subject_name, title, message, kind, event_date, author):
        mails.append(
            {
                "to": to_email,
                "subject": subject_name,
                "title": title,
                "message": message,
                "kind": kind,
                "date": event_date,
                "author": author,
            }
        )

    monkeypatch.setattr("app.bump_emails.send_announcement_email", fake)
    return mails


def make_client(db: Session) -> TestClient:
    app.dependency_overrides[get_db] = lambda: db
    return TestClient(app, base_url="https://testserver")


def sign_in(
    db: Session,
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
    email: str,
    role: Role,
    **fields,
) -> User:
    claims = {
        "sub": f"sub-{email}",
        "email": email,
        "email_verified": True,
        "hd": "ulbsibiu.ro",
        "name": email.split("@")[0],
    }

    async def fake(request):
        return {"userinfo": claims}

    monkeypatch.setattr(oauth.google, "authorize_access_token", fake)
    client.get("/auth/callback", follow_redirects=False)
    user = db.scalar(select(User).where(User.email == email))
    user.role = role
    for name, value in fields.items():
        setattr(user, name, value)
    db.flush()
    return user


@pytest.fixture
def world(db: Session) -> dict:
    """A faculty, two groups, a bookable room, the professor `ana` who teaches Databases to both
    groups (Monday 09:40-11:10) and `bob` who teaches Networks to group two."""
    tag = uuid.uuid4().hex[:8]
    faculty = Faculty(code=f"n{tag}", name="Facultatea ANN")
    db.add(faculty)
    db.flush()
    unit = PlanningTimeUnit(
        faculty_id=faculty.id,
        external_id=1,
        year=2026,
        name="Semestrul 1",
        type=PlanningUnitType.SEMESTER,
        start_date=date(2026, 10, 5),
        end_date=date(2027, 1, 31),
    )
    g1 = StudentGroup(name=f"G1-{tag}", external_id=int(tag, 16) % 2_000_000_000)
    g2 = StudentGroup(name=f"G2-{tag}", external_id=int(tag, 16) % 2_000_000_000 + 1)
    room = Classroom(name=f"A-{tag}", capacity=60, faculty_id=faculty.id, external_id=f"a-{tag}")
    room2 = Classroom(name=f"B-{tag}", capacity=60, faculty_id=faculty.id, external_id=f"b-{tag}")
    ana = Professor(id=uuid.uuid4(), name="Ana Ionescu", email=f"ana-{tag}@ulbsibiu.ro")
    bob = Professor(id=uuid.uuid4(), name="Bob Popa", email=f"bob-{tag}@ulbsibiu.ro")
    db.add_all([unit, g1, g2, room, room2, ana, bob])
    db.flush()

    def activity(name: str, professor: Professor, groups: list[StudentGroup], **kw) -> Activity:
        values = dict(
            name=name,
            type=ActivityType.COURSE,
            priority=Priority.COURSE,
            classroom_id=room.id,
            day_of_week=1,
            start_time=time(9, 40),
            end_time=time(11, 10),
            parity=Parity.ALL,
            planning_time_unit_id=unit.id,
            professor_id=professor.id,
            professor_name=professor.name,
            external_id=f"{name}-{tag}",
        )
        values.update(kw)
        row = Activity(**values)
        db.add(row)
        db.flush()
        for group in groups:
            db.add(ActivityGroup(activity_id=row.id, group_id=group.id))
        db.flush()
        return row

    databases = activity("Databases", ana, [g1, g2])
    activity("Networks", bob, [g2], start_time=time(13, 0), end_time=time(14, 30))
    # An exam session for both groups, so an exam can be scheduled.
    db.add(
        AcademicPeriod(
            name="Sesiune",
            type=AcademicPeriodType.EXAM_SESSION,
            start_date=date(2026, 12, 14),
            end_date=date(2026, 12, 18),
            faculty_id=None,
        )
    )
    db.flush()
    return {
        "tag": tag,
        "faculty": faculty,
        "g1": g1,
        "g2": g2,
        "room": room,
        "room2": room2,
        "ana": ana,
        "bob": bob,
        "databases": databases,
    }


@pytest.fixture
def people(db: Session, world: dict, monkeypatch: pytest.MonkeyPatch) -> dict:
    """Signed-in users, each with their own client: students of each group, the two professors, an
    admin, a student organization and a student with no group."""
    tag = world["tag"]

    def person(name: str, role: Role, **fields):
        client = make_client(db)
        user = sign_in(db, client, monkeypatch, f"{name}-{tag}@ulbsibiu.ro", role, **fields)
        return user, client

    return {
        "s1": person("s1", Role.STUDENT, study_formation_id=world["g1"].id),
        "s2": person("s2", Role.STUDENT, study_formation_id=world["g2"].id),
        "s0": person("s0", Role.STUDENT),
        "ana": person("ana", Role.PROFESSOR),
        "bob": person("bob", Role.PROFESSOR),
        "admin": person("admin", Role.ADMIN),
        "org": person("org", Role.STUDENT_ORG),
    }


def post(client: TestClient, world: dict, **body):
    payload = {
        "subject_name": "Databases",
        "group_ids": [str(world["g1"].id)],
        "kind": "note",
        "title": "Bring your laptop",
        "message": "We will work on queries.",
    }
    payload.update(body)
    return client.post("/api/announcements", json=payload)


def titles(response) -> list[str]:
    assert response.status_code == 200, response.text
    return [row["title"] for row in response.json()]


# ---------- posting ----------


def test_a_professor_posts_for_their_subject_and_groups(db, world, people, sent) -> None:
    _, ana = people["ana"]

    response = post(
        ana, world, group_ids=[str(world["g1"].id), str(world["g2"].id)], event_date="2026-12-01"
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["title"] == "Bring your laptop"
    assert body["kind"] == "note" and body["subject_name"] == "Databases"
    assert body["event_date"] == "2026-12-01" and body["is_automatic"] is False
    assert sorted(body["groups"]) == sorted([world["g1"].name, world["g2"].name])
    assert body["author_name"] and body["can_delete"] is True
    row = db.get(Announcement, uuid.UUID(body["id"]))
    assert row is not None and row.is_automatic is False


def test_a_professor_cannot_post_for_another_subject_or_groups(db, world, people, sent) -> None:
    _, ana = people["ana"]
    _, bob = people["bob"]

    assert post(ana, world, subject_name="Networks").status_code == 400
    # Networks is taught to group two only.
    assert (
        post(bob, world, subject_name="Networks", group_ids=[str(world["g1"].id)]).status_code
        == 400
    )
    assert post(ana, world, group_ids=[]).status_code == 400
    assert post(ana, world, subject_name=None).status_code == 400
    assert post(ana, world, group_ids=[str(uuid.uuid4())]).status_code == 400
    assert sent == []


def test_an_admin_posts_to_any_groups_with_or_without_a_subject(db, world, people, sent) -> None:
    _, admin = people["admin"]

    with_subject = post(admin, world, subject_name="Anything", group_ids=[str(world["g2"].id)])
    without = post(admin, world, subject_name=None, kind="cancelled", title="Closed")

    assert with_subject.status_code == 201 and without.status_code == 201
    assert without.json()["subject_name"] is None
    assert post(admin, world, group_ids=[str(uuid.uuid4())]).status_code == 404
    assert post(admin, world, group_ids=[]).status_code == 400


def test_nobody_else_may_post(db, world, people, sent) -> None:
    for who in ("s1", "org", "s0"):
        _, client = people[who]
        assert post(client, world).status_code == 403
    assert post(make_client(db), world).status_code == 401
    assert sent == []


def test_the_fields_are_checked(db, world, people, sent) -> None:
    _, ana = people["ana"]

    assert post(ana, world, kind="moved").status_code == 422  # only the manual kinds
    assert post(ana, world, kind="whatever").status_code == 422
    assert post(ana, world, title="   ").status_code == 422
    assert post(ana, world, title="x" * 151).status_code == 422
    # A line break would break the email subject for every recipient.
    assert post(ana, world, title="Exam\nBcc: x@y.z").status_code == 422
    assert post(ana, world, title="Exam\rBcc: x@y.z").status_code == 422
    assert post(ana, world, message="").status_code == 422
    assert post(ana, world, message="x" * 2001).status_code == 422
    assert post(ana, world, event_date="not-a-date").status_code == 422
    ok = post(ana, world, title="  Trimmed  ")
    assert ok.json()["title"] == "Trimmed"


# ---------- who sees what ----------


def test_every_user_sees_only_what_is_related_to_them(db, world, people, sent) -> None:
    _, ana = people["ana"]
    _, bob = people["bob"]
    _, admin = people["admin"]
    post(ana, world, title="For group one")  # Databases, group one
    post(ana, world, title="For group two", group_ids=[str(world["g2"].id)])
    post(
        bob, world, subject_name="Networks", title="Networks note", group_ids=[str(world["g2"].id)]
    )
    post(admin, world, subject_name=None, title="From the admin", group_ids=[str(world["g1"].id)])

    assert sorted(titles(people["s1"][1].get("/api/announcements"))) == [
        "For group one",
        "From the admin",
    ]
    assert sorted(titles(people["s2"][1].get("/api/announcements"))) == [
        "For group two",
        "Networks note",
    ]
    # A professor: the subjects they teach (Ana: Databases; the admin's has no subject).
    assert sorted(titles(ana.get("/api/announcements"))) == ["For group one", "For group two"]
    assert titles(bob.get("/api/announcements")) == ["Networks note"]
    assert len(titles(admin.get("/api/announcements"))) == 4
    assert titles(people["org"][1].get("/api/announcements")) == []
    assert titles(people["s0"][1].get("/api/announcements")) == []
    assert make_client(db).get("/api/announcements").status_code == 401


def test_a_professor_also_sees_an_announcement_an_admin_made_about_their_subject(
    db, world, people, sent
) -> None:
    _, admin = people["admin"]
    post(admin, world, subject_name="Databases", title="Exam room changed", kind="room_changed")

    assert titles(people["ana"][1].get("/api/announcements")) == ["Exam room changed"]
    assert titles(people["bob"][1].get("/api/announcements")) == []


def test_the_list_is_newest_first_filtered_and_limited(db, world, people, sent) -> None:
    _, ana = people["ana"]
    for index in range(3):
        post(ana, world, title=f"Note {index}", event_date=f"2026-12-0{index + 1}")
    post(ana, world, title="Cancelled one", kind="cancelled")
    _, admin = people["admin"]

    everything = titles(admin.get("/api/announcements"))
    assert everything == ["Cancelled one", "Note 2", "Note 1", "Note 0"]
    assert titles(admin.get("/api/announcements", params={"kind": "cancelled"})) == [
        "Cancelled one"
    ]
    assert titles(admin.get("/api/announcements", params={"limit": 2})) == [
        "Cancelled one",
        "Note 2",
    ]
    week = admin.get(
        "/api/announcements", params={"date_from": "2026-12-01", "date_to": "2026-12-02"}
    )
    assert sorted(titles(week)) == ["Note 0", "Note 1"]
    group = admin.get("/api/announcements", params={"group_id": str(world["g2"].id)})
    assert titles(group) == []
    assert admin.get("/api/announcements", params={"kind": "bad"}).status_code == 422
    assert admin.get("/api/announcements", params={"limit": 0}).status_code == 422


# ---------- email ----------


def test_posting_emails_each_student_of_the_groups_once(db, world, people, sent) -> None:
    _, ana = people["ana"]
    second = User(
        email=f"s1b-{world['tag']}@ulbsibiu.ro",
        name="S1B",
        role=Role.STUDENT,
        study_formation_id=world["g1"].id,
    )
    db.add(second)
    db.flush()

    post(ana, world, group_ids=[str(world["g1"].id), str(world["g2"].id)], event_date="2026-12-01")

    assert sorted(mail["to"] for mail in sent) == sorted(
        [
            people["s1"][0].email,
            second.email,
            people["s2"][0].email,
        ]
    )
    first = sent[0]
    assert first["title"] == "Bring your laptop" and first["subject"] == "Databases"
    assert first["kind"] == "note" and first["date"] == date(2026, 12, 1)
    assert first["author"] == f"ana-{world['tag']}"


# ---------- deleting ----------


def test_the_author_or_an_admin_can_delete_and_nobody_is_emailed(db, world, people, sent) -> None:
    _, ana = people["ana"]
    _, bob = people["bob"]
    _, admin = people["admin"]
    first = post(ana, world, title="One").json()["id"]
    second = post(ana, world, title="Two").json()["id"]
    sent.clear()

    assert bob.delete(f"/api/announcements/{first}").status_code == 403
    assert people["s1"][1].delete(f"/api/announcements/{first}").status_code == 403
    assert ana.delete(f"/api/announcements/{first}").status_code == 204
    assert admin.delete(f"/api/announcements/{second}").status_code == 204
    assert admin.delete(f"/api/announcements/{second}").status_code == 404
    assert make_client(db).delete(f"/api/announcements/{first}").status_code == 401
    assert titles(admin.get("/api/announcements")) == []
    assert sent == []


def test_can_delete_is_true_only_for_the_author_and_admins(db, world, people, sent) -> None:
    _, ana = people["ana"]
    post(ana, world)

    assert ana.get("/api/announcements").json()[0]["can_delete"] is True
    assert people["admin"][1].get("/api/announcements").json()[0]["can_delete"] is True
    assert people["s1"][1].get("/api/announcements").json()[0]["can_delete"] is False


# ---------- the automatic ones ----------


def test_moving_a_class_announces_it_to_the_groups_affected_only(db, world, people, sent) -> None:
    _, ana = people["ana"]
    move = ana.post(
        f"/api/professors/me/activities/{world['databases'].id}/move",
        json={
            "original_date": "2026-11-30",
            "new_date": "2026-12-02",
            "start_time": "09:40",
            "end_time": "11:10",
            "new_classroom_id": str(world["room2"].id),
        },
    )
    assert move.status_code == 200, move.text

    mine = people["s1"][1].get("/api/announcements").json()
    assert [row["kind"] for row in mine] == ["moved"]
    assert mine[0]["is_automatic"] is True and mine[0]["subject_name"] == "Databases"
    assert mine[0]["event_date"] == "2026-12-02"
    assert world["room2"].name in mine[0]["message"]
    assert [r["kind"] for r in ana.get("/api/announcements").json()] == ["moved"]
    assert titles(people["bob"][1].get("/api/announcements")) == []
    assert people["org"][1].get("/api/announcements").json() == []
    assert sent == []  # the move email already goes out; no second email


def test_scheduling_an_exam_announces_it_to_its_groups_only(db, world, people, sent) -> None:
    _, ana = people["ana"]
    exam = ana.post(
        "/api/professors/me/exams",
        json={
            "subject_name": "Databases",
            "group_ids": [str(world["g1"].id)],
            "exam_date": "2026-12-15",
            "start_time": "10:00",
            "end_time": "12:00",
            "classroom_id": str(world["room"].id),
        },
    )
    assert exam.status_code == 201, exam.text

    mine = people["s1"][1].get("/api/announcements").json()
    assert [row["kind"] for row in mine] == ["exam"]
    assert mine[0]["event_date"] == "2026-12-15" and mine[0]["is_automatic"] is True
    assert people["s2"][1].get("/api/announcements").json() == []
    assert sent == []


def test_a_refused_move_or_exam_announces_nothing(db, world, people, sent) -> None:
    _, ana = people["ana"]
    refused = ana.post(
        "/api/professors/me/exams",
        json={
            "subject_name": "Networks",  # not Ana's subject
            "group_ids": [str(world["g2"].id)],
            "exam_date": "2026-12-15",
            "start_time": "10:00",
            "end_time": "12:00",
            "classroom_id": str(world["room"].id),
        },
    )
    assert refused.status_code == 400
    assert db.scalar(select(Announcement.id).limit(1)) is None


# ---------- the email text ----------


def test_the_announcement_email_is_bilingual_and_shows_the_text_as_written(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app import email_service

    messages: list[tuple] = []
    monkeypatch.setattr(email_service, "send_email", lambda *args: messages.append(args))

    email_service.send_announcement_email(
        "s@ulbsibiu.ro",
        "Databases",
        "Sala se schimbă",
        "Ne vedem în B2.",
        "room_changed",
        date(2026, 12, 1),
        "Ana Ionescu",
    )

    [(to, subject, text, html)] = messages
    assert to == "s@ulbsibiu.ro"
    assert subject == "Sala se schimbă · Sală schimbată / Room changed"
    for expected in (
        "Ne vedem în B2.",
        "Databases",
        "01.12.2026",
        "Ana Ionescu",
        "Disciplină",
        "Subject",
    ):
        assert expected in text and expected in html


def test_the_email_leaves_out_what_the_announcement_does_not_have(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app import email_service

    messages: list[tuple] = []
    monkeypatch.setattr(email_service, "send_email", lambda *args: messages.append(args))

    email_service.send_announcement_email("s@x.ro", None, "T", "M", "unknown-kind", None, "Ana")

    [(_, subject, text, _html)] = messages
    assert subject == "T · Anunț / Announcement"
    assert "Subject" not in text and "Date" not in text


# ---------- an automatic announcement never fails the change it is about ----------


def test_a_failing_automatic_announcement_does_not_fail_the_move(
    db, world, people, sent, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*args):
        raise RuntimeError("boom")

    monkeypatch.setattr("app.announcements.announce_move", broken)
    _, ana = people["ana"]

    move = ana.post(
        f"/api/professors/me/activities/{world['databases'].id}/move",
        json={
            "original_date": "2026-11-30",
            "new_date": "2026-12-02",
            "start_time": "09:40",
            "end_time": "11:10",
            "new_classroom_id": str(world["room2"].id),
        },
    )

    assert move.status_code == 200
