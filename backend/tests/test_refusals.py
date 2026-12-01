"""The move and exam dialogs translate the server's refusals and busy reasons (D-011): a refusal
carries `reasons: [{code, params}]` beside its English `detail`, and availability carries
`conflict_reasons` beside `conflict_reason`.
"""

# ruff: noqa: F401, F811  (a test's arguments are the fixtures imported from other test modules)
import pytest
from sqlalchemy.orm import Session

from app.models import Role
from app.refusals import TEXTS
from tests.test_i18n import LANGUAGES, load_dictionary
from tests.test_professor_exams import (
    EXAM_DAY,
    body,
    fixed_today,
    make_client,
    reset_overrides,
    sign_in,
    world,
)


@pytest.fixture
def client(db: Session, world: dict, monkeypatch):
    signed_in = make_client(db)
    sign_in(db, signed_in, monkeypatch, "sub-r", world["email"], Role.PROFESSOR)
    return signed_in


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_code_has_a_text_with_the_same_placeholders(language) -> None:
    import re

    dictionary = load_dictionary(language)
    for code, english in TEXTS.items():
        text = dictionary[f"refusal.{code}"]
        assert set(re.findall(r"\{(\w+)\}", text)) == set(re.findall(r"\{(\w+)\}", english)), code


@pytest.mark.parametrize(
    "overrides, code",
    [
        ({"subject_name": "Nope"}, "notYourSubject"),
        ({"group_ids": []}, "noGroup"),
        ({"exam_date": "2026-11-01"}, "examDatePast"),
        ({"start_time": "08:10"}, "halfHours"),
        ({"end_time": "08:30"}, "oneHour"),
        ({"start_time": "06:00", "end_time": "07:00"}, "sessionHours"),
        ({"exam_date": "2026-11-24"}, "notExamSessionDate"),
    ],
)
def test_an_exam_refusal_carries_its_code(world, client, overrides, code) -> None:
    response = client.post("/api/professors/me/exams", json=body(world, **overrides))

    assert response.status_code == 400
    assert response.json()["reasons"] == [{"code": code, "params": {}}]
    assert response.json()["detail"] == TEXTS[code]


def test_a_move_refusal_carries_its_code(world, client) -> None:
    response = client.post(
        f"/api/professors/me/activities/{world['os_course'].id}/move",
        json={
            "original_date": "2026-11-23",
            "new_date": "2026-11-01",
            "start_time": "08:00",
            "end_time": "09:30",
            "new_classroom_id": str(world["room_b"].id),
        },
    )

    assert response.status_code == 400
    assert response.json()["reasons"] == [{"code": "newDatePast", "params": {}}]


def test_busy_reasons_carry_the_names_and_times(world, client) -> None:
    world["busy"]("Alt examen", professor=world["ulbs_id"], groups_of=(world["groups"]["3A"],))

    answer = client.get(
        "/api/professors/me/availability/interval",
        params={
            "date": EXAM_DAY,
            "start_time": "08:00",
            "end_time": "09:30",
            "group_ids": [str(world["groups"]["3A"].id)],
        },
    ).json()

    assert answer["conflict_reasons"] == [
        {
            "code": "professorBusy",
            "params": {"name": "Alt examen", "start": "08:00", "end": "09:30"},
        },
        {
            "code": "groupBusy",
            "params": {"group": world["groups"]["3A"].name, "name": "Alt examen"},
        },
    ]
    assert "Professor busy: Alt examen 08:00-09:30." in answer["conflict_reason"]


def test_a_free_module_has_no_reasons_and_a_session_module_says_why(world, client) -> None:
    free = client.get("/api/professors/me/availability", params={"date": "2026-11-27"}).json()
    assert free["modules"][0]["conflict_reasons"] == []

    blocked = client.get(
        "/api/professors/me/availability",
        params={"date": EXAM_DAY, "exclude_activity_id": str(world["os_course"].id)},
    ).json()

    assert blocked["modules"][0]["conflict_reasons"][0] == {"code": "examSession", "params": {}}
