# ruff: noqa: F401, F811  (a test's arguments are the fixtures imported from other test modules)
"""Preview and commit of the priority bump through the endpoints (D-037).

`?dry_run=true` answers the plan and writes nothing. A commit that would move or cancel something
needs `allow_bump` and the preview's `plan_token`; otherwise it answers 409 with the plan.

The world is the snapshot tests' (2031, seat counts no real room has). Nothing is sent: `send` is
replaced. DB tests on the rolled-back `db` fixture.
"""

import uuid
from collections.abc import Iterator
from datetime import date, time

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import bump_api
from app.email_service import EmailMessage
from app.main import app
from app.models import (
    AcademicPeriod,
    AcademicPeriodType,
    Activity,
    ActivityException,
    ActivityType,
    Booking,
    BookingStatus,
    Priority,
    Professor,
    Role,
    Status,
)
from tests.test_bump_commit import make_user
from tests.test_bump_snapshot import HUGE, MONDAY, NOW, booking, course, world
from tests.test_professor_exams import make_client, sign_in

SESSION_DAY = date(2031, 5, 5)  # a Monday inside the exam session


@pytest.fixture(autouse=True)
def fixed_clock(monkeypatch: pytest.MonkeyPatch) -> None:
    for module in ("professors", "bookings", "admin_bookings"):
        monkeypatch.setattr(f"app.routers.{module}.local_now", lambda: NOW, raising=False)
    monkeypatch.setattr("app.routers.professors.local_today", lambda: NOW.date())


@pytest.fixture(autouse=True)
def reset_overrides() -> Iterator[None]:
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def sent(monkeypatch: pytest.MonkeyPatch) -> list[EmailMessage]:
    messages: list[EmailMessage] = []
    monkeypatch.setattr("app.email_service.send", messages.append)
    return messages


class Api:
    """A signed-in client and its user."""

    def __init__(self, db: Session, monkeypatch: pytest.MonkeyPatch, role: Role) -> None:
        tag = uuid.uuid4().hex[:10]
        self.client = make_client(db)
        self.user = sign_in(db, self.client, monkeypatch, f"sub-{tag}", f"{tag}@ulbsibiu.ro", role)

    def post(self, url: str, json: dict, **params):
        return self.client.post(url, json=json, params=params)


def professor_api(
    db: Session, monkeypatch: pytest.MonkeyPatch, world: dict
) -> tuple[Api, Activity]:
    """A linked professor with a weekly class, Mondays 08:00-09:30 in room b."""
    api = Api(db, monkeypatch, Role.PROFESSOR)
    professor = Professor(id=uuid.uuid4(), name="P", email=api.user.email)
    db.add(professor)
    algebra = course(
        db,
        world,
        "b",
        name="Algebra",
        professor_id=professor.id,
        start_time=time(8, 0),
        end_time=time(9, 30),
    )
    return api, algebra


def session(db: Session, world: dict) -> None:
    db.add(
        AcademicPeriod(
            name="Sesiune",
            type=AcademicPeriodType.EXAM_SESSION,
            start_date=SESSION_DAY,
            end_date=date(2031, 5, 18),
            faculty_id=world["faculty"].id,
        )
    )
    db.flush()


def victim(db: Session, world: dict, **kw) -> Booking:
    """A student's approved booking in room a that room b can take (no projector needed)."""
    values: dict = dict(needs_projector=False, title="Chess")
    values.update(kw)
    return booking(db, world, "a", **values)


def move_url(activity: Activity) -> str:
    return f"/api/professors/me/activities/{activity.id}/move"


def move_body(world: dict, **extra) -> dict:
    return {
        "original_date": MONDAY.isoformat(),
        "new_date": MONDAY.isoformat(),
        "start_time": "09:40",
        "end_time": "11:10",
        "new_classroom_id": str(world["a"].id),
        **extra,
    }


EXAM_URL = "/api/professors/me/exams"


def exam_body(world: dict, **extra) -> dict:
    return {
        "subject_name": "Algebra",
        "group_ids": [str(world["group"].id)],
        "exam_date": SESSION_DAY.isoformat(),
        "start_time": "10:00",
        "end_time": "12:00",
        "classroom_id": str(world["a"].id),
        **extra,
    }


def booking_body(world: dict, **extra) -> dict:
    return {
        "classroom_id": str(world["a"].id),
        "specific_date": MONDAY.isoformat(),
        "start_time": "09:40",
        "end_time": "11:10",
        "title": "Open day",
        **extra,
    }


def confirm(api: Api, url: str, payload: dict):
    """Preview, then commit what was previewed."""
    preview = api.post(url, payload, dry_run=True).json()
    return api.post(url, {**payload, "allow_bump": True, "plan_token": preview["plan_token"]})


def count(db: Session, model) -> int:
    return db.scalar(select(func.count()).select_from(model)) or 0


def untouched(db: Session, world: dict, row: Booking) -> bool:
    db.refresh(row)
    return row.classroom_id == world["a"].id and row.status == BookingStatus.APPROVED


# --- the four endpoints: preview, refusal, commit -------------------------------------------


def assert_preview_and_refusal(
    db: Session, world: dict, api: Api, url: str, payload: dict, row: Booking, sent: list
) -> None:
    waiting = booking(
        db,
        world,
        "a",
        status=BookingStatus.PENDING,
        specific_date=row.specific_date,
        start_time=row.start_time,
        end_time=row.end_time,
        title="Waiting",
    )
    db.commit()
    before = (count(db, Activity), count(db, Booking), count(db, ActivityException))

    preview = api.post(url, payload, dry_run=True)

    assert preview.status_code == 200, preview.text
    plan = preview.json()
    assert set(plan) == {"resolvable", "blocking_reason", "moves", "cancellations", "plan_token"}
    assert plan["resolvable"] is True and plan["cancellations"] == []
    [planned] = plan["moves"]
    assert planned["id"] == str(row.id) and planned["title"] == "Chess"
    assert planned["kind"] == "booking" and planned["level"] == 1
    assert planned["from"]["room_name"] == world["a"].name
    assert planned["to"]["room_name"] == world["b"].name
    assert planned["to"]["date"] == row.specific_date.isoformat()
    assert str(waiting.id) not in preview.text and "Waiting" not in preview.text
    assert world["user"].email not in preview.text

    refused = api.post(url, payload)

    assert refused.status_code == 409, refused.text
    assert refused.json()["plan"] == plan and isinstance(refused.json()["detail"], str)
    # allow_bump without the preview's token is refused too: nothing was shown.
    assert api.post(url, {**payload, "allow_bump": True}).status_code == 409
    assert (count(db, Activity), count(db, Booking), count(db, ActivityException)) == before
    assert untouched(db, world, row)
    db.refresh(waiting)
    assert waiting.status == BookingStatus.PENDING
    assert sent == []


def test_a_professors_move_previews_and_needs_confirmation(db, world, sent, monkeypatch) -> None:
    api, algebra = professor_api(db, monkeypatch, world)

    assert_preview_and_refusal(
        db, world, api, move_url(algebra), move_body(world), victim(db, world), sent
    )


def test_a_confirmed_move_bumps_and_emails(db, world, sent, monkeypatch) -> None:
    api, algebra = professor_api(db, monkeypatch, world)
    row = victim(db, world)
    db.commit()

    response = confirm(api, move_url(algebra), move_body(world))

    assert response.status_code == 200, response.text
    assert response.json()["room_id"] == str(world["a"].id)
    db.refresh(row)
    assert row.classroom_id == world["b"].id
    assert [m.to for m in sent] == [world["user"].email]


def test_a_move_of_an_exam_bumps_too(db, world, sent, monkeypatch) -> None:
    api, algebra = professor_api(db, monkeypatch, world)
    session(db, world)
    exam = course(
        db,
        world,
        "b",
        name="Algebra",
        type=ActivityType.EXAM,
        priority=Priority.EXAM,
        specific_date=SESSION_DAY,
        planning_time_unit_id=None,
        professor_id=algebra.professor_id,
    )
    row = victim(db, world, specific_date=SESSION_DAY)
    db.commit()
    payload = move_body(
        world, original_date=SESSION_DAY.isoformat(), new_date=SESSION_DAY.isoformat()
    )

    response = confirm(api, move_url(exam), payload)

    assert response.status_code == 200, response.text
    db.refresh(row)
    assert row.classroom_id == world["b"].id


def test_an_exam_previews_and_needs_confirmation(db, world, sent, monkeypatch) -> None:
    api, _ = professor_api(db, monkeypatch, world)
    session(db, world)
    row = victim(db, world, specific_date=SESSION_DAY, start_time=time(10, 0), end_time=time(12, 0))

    assert_preview_and_refusal(db, world, api, EXAM_URL, exam_body(world), row, sent)


def test_a_confirmed_exam_bumps_and_emails(db, world, sent, monkeypatch) -> None:
    api, _ = professor_api(db, monkeypatch, world)
    session(db, world)
    row = victim(db, world, specific_date=SESSION_DAY, start_time=time(10, 0), end_time=time(12, 0))
    db.commit()

    response = confirm(api, EXAM_URL, exam_body(world))

    assert response.status_code == 201, response.text
    assert response.json()["activity_type"] == "EXAM"
    db.refresh(row)
    assert row.classroom_id == world["b"].id
    assert [m.to for m in sent] == [world["user"].email]


def test_an_admins_booking_previews_and_needs_confirmation(db, world, sent, monkeypatch) -> None:
    api = Api(db, monkeypatch, Role.ADMIN)

    assert_preview_and_refusal(
        db, world, api, "/api/bookings", booking_body(world), victim(db, world), sent
    )


def test_a_confirmed_admin_booking_bumps_and_emails(db, world, sent, monkeypatch) -> None:
    api = Api(db, monkeypatch, Role.ADMIN)
    row = victim(db, world)
    db.commit()

    response = confirm(api, "/api/bookings", booking_body(world))

    assert response.status_code == 201, response.text
    assert response.json()["status"] == "approved"
    db.refresh(row)
    assert row.classroom_id == world["b"].id
    assert [m.to for m in sent] == [world["user"].email]


def org_request(db: Session, world: dict) -> tuple[Booking, str]:
    org = make_user(db, Role.STUDENT_ORG)
    request = booking(
        db,
        world,
        "a",
        user_id=org.id,
        priority=Priority.STUDENT_ORG,
        status=BookingStatus.PENDING,
        title="Fair",
    )
    return request, f"/api/admin/bookings/{request.id}/decision"


def test_an_approval_previews_and_needs_confirmation(db, world, sent, monkeypatch) -> None:
    admin = Api(db, monkeypatch, Role.ADMIN)
    request, url = org_request(db, world)

    assert_preview_and_refusal(
        db, world, admin, url, {"decision": "approve"}, victim(db, world), sent
    )
    db.refresh(request)
    assert request.status == BookingStatus.PENDING


def test_a_confirmed_approval_bumps_and_emails_both(db, world, sent, monkeypatch) -> None:
    admin = Api(db, monkeypatch, Role.ADMIN)
    request, url = org_request(db, world)
    row = victim(db, world)
    db.commit()

    response = confirm(admin, url, {"decision": "approve"})

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "approved"
    db.refresh(row)
    db.refresh(request)
    assert row.classroom_id == world["b"].id and request.status == BookingStatus.APPROVED
    assert len(sent) == 2 and world["user"].email in [m.to for m in sent]


def test_a_rejection_with_dry_run_writes_nothing(db, world, sent, monkeypatch) -> None:
    admin = Api(db, monkeypatch, Role.ADMIN)
    request, url = org_request(db, world)
    db.commit()

    response = admin.post(url, {"decision": "reject"}, dry_run=True)

    assert response.status_code == 200
    assert response.json()["moves"] == [] and response.json()["cancellations"] == []
    db.refresh(request)
    assert request.status == BookingStatus.PENDING and sent == []


# --- cancellations, unresolvable chains, changed previews -----------------------------------


def test_the_preview_lists_a_cancellation(db, world, sent, monkeypatch) -> None:
    api = Api(db, monkeypatch, Role.ADMIN)
    row = victim(db, world, required_seats=HUGE * 10)
    db.commit()

    plan = api.post("/api/bookings", booking_body(world), dry_run=True).json()

    assert plan["moves"] == []
    [cancelled] = plan["cancellations"]
    assert cancelled["id"] == str(row.id) and "to" not in cancelled

    assert confirm(api, "/api/bookings", booking_body(world)).status_code == 201
    db.refresh(row)
    assert row.status == BookingStatus.CANCELLED


@pytest.mark.parametrize(
    "level, reason",
    [
        (Priority.STUDENT_ORG, "unresolvable EXAM/FACULTY_EVENT/STUDENT_ORG"),
        (Priority.FACULTY_EVENT, "occupied by equal or higher priority"),
    ],
)
def test_an_unresolvable_plan_is_409_even_when_allowed(
    db, world, sent, monkeypatch, level, reason
) -> None:
    api = Api(db, monkeypatch, Role.ADMIN)
    row = victim(db, world, priority=level, required_seats=HUGE * 10)
    db.commit()
    plan = api.post("/api/bookings", booking_body(world), dry_run=True).json()
    assert plan["resolvable"] is False and plan["blocking_reason"] == reason

    payload = booking_body(world, allow_bump=True, plan_token=plan["plan_token"])
    response = api.post("/api/bookings", payload)

    assert response.status_code == 409
    assert response.json()["plan"]["blocking_reason"] == reason
    assert untouched(db, world, row) and sent == []


def test_a_changed_plan_is_409_with_the_new_one(db, world, sent, monkeypatch) -> None:
    api = Api(db, monkeypatch, Role.ADMIN)
    first = victim(db, world, title="First")
    db.commit()
    old = api.post("/api/bookings", booking_body(world), dry_run=True).json()
    first.status = BookingStatus.CANCELLED
    second = victim(db, world, title="Second")
    db.commit()

    payload = booking_body(world, allow_bump=True, plan_token=old["plan_token"])
    response = api.post("/api/bookings", payload)

    assert response.status_code == 409
    new = response.json()["plan"]
    assert new["plan_token"] != old["plan_token"]
    assert [m["title"] for m in new["moves"]] == ["Second"]
    assert untouched(db, world, second) and sent == []


def test_a_change_between_the_check_and_the_commit_is_409(db, world, sent, monkeypatch) -> None:
    """The commit's own re-check (under the lock) answers 409 as well."""
    api = Api(db, monkeypatch, Role.ADMIN)
    row = victim(db, world)
    db.commit()
    token = api.post("/api/bookings", booking_body(world), dry_run=True).json()["plan_token"]

    def outdated(db_, placement, plan, apply, now, tasks):
        raise bump_api.PlanOutdated(plan)

    monkeypatch.setattr(bump_api, "execute_bump_plan", outdated)

    payload = booking_body(world, allow_bump=True, plan_token=token)
    response = api.post("/api/bookings", payload)

    assert response.status_code == 409
    assert response.json()["plan"]["plan_token"] == token
    assert untouched(db, world, row)


# --- who can bump, and pending requests -----------------------------------------------------


@pytest.mark.parametrize("role", [Role.STUDENT, Role.PROFESSOR])
def test_a_personal_request_never_bumps(db, world, sent, monkeypatch, role) -> None:
    api = Api(db, monkeypatch, role)
    row = victim(db, world)
    db.commit()

    plan = api.post("/api/bookings", booking_body(world), dry_run=True).json()
    response = api.post(
        "/api/bookings", booking_body(world, allow_bump=True, plan_token=plan["plan_token"])
    )

    assert plan["resolvable"] is False
    assert response.status_code == 409 and untouched(db, world, row)


def test_an_organization_sends_a_request_over_a_student_booking(
    db, world, sent, monkeypatch
) -> None:
    api = Api(db, monkeypatch, Role.STUDENT_ORG)
    row = victim(db, world)
    db.commit()
    assert api.post("/api/bookings", booking_body(world)).status_code == 409

    response = confirm(api, "/api/bookings", booking_body(world))

    assert response.status_code == 201, response.text
    assert response.json()["status"] == "pending"
    assert untouched(db, world, row) and sent == []  # nothing moves until an admin approves


def test_an_organization_cannot_send_one_over_an_equal_level(db, world, monkeypatch) -> None:
    api = Api(db, monkeypatch, Role.STUDENT_ORG)
    victim(db, world, priority=Priority.STUDENT_ORG)
    db.commit()

    assert confirm(api, "/api/bookings", booking_body(world)).status_code == 409


def test_a_free_slot_rejects_the_pending_requests_it_takes(db, world, sent, monkeypatch) -> None:
    api = Api(db, monkeypatch, Role.ADMIN)
    waiting = booking(db, world, "a", status=BookingStatus.PENDING)
    db.commit()

    response = api.post("/api/bookings", booking_body(world))  # nothing to move: no flag needed

    assert response.status_code == 201, response.text
    db.refresh(waiting)
    assert waiting.status == BookingStatus.REJECTED
    assert [m.to for m in sent] == [world["user"].email]


def test_a_request_that_stays_pending_rejects_nothing(db, world, sent, monkeypatch) -> None:
    api = Api(db, monkeypatch, Role.STUDENT_ORG)
    waiting = booking(db, world, "a", status=BookingStatus.PENDING)
    db.commit()

    assert api.post("/api/bookings", booking_body(world)).status_code == 201
    db.refresh(waiting)
    assert waiting.status == BookingStatus.PENDING and sent == []


def test_a_preview_checks_the_input_like_the_commit(db, world, monkeypatch) -> None:
    api, algebra = professor_api(db, monkeypatch, world)
    db.commit()

    payload = move_body(world, new_classroom_id=str(world["closed"].id))

    assert api.post(move_url(algebra), payload, dry_run=True).status_code == 400
    db.refresh(algebra)
    assert algebra.status == Status.APPROVED
