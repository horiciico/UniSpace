"""The five-level priority hierarchy and the priority a booking gets from its owner's role."""

import pytest

from app.models import Priority, Role, booking_priority


def test_the_five_levels_have_exact_names_and_values() -> None:
    assert {p.name: p.value for p in Priority} == {
        "COURSE": 5,
        "EXAM": 4,
        "FACULTY_EVENT": 3,
        "STUDENT_ORG": 2,
        "STUDENT": 1,
    }


def test_the_levels_are_strictly_ordered() -> None:
    assert sorted(Priority, reverse=True) == [
        Priority.COURSE,
        Priority.EXAM,
        Priority.FACULTY_EVENT,
        Priority.STUDENT_ORG,
        Priority.STUDENT,
    ]


@pytest.mark.parametrize(
    ("role", "priority"),
    [
        (Role.STUDENT, Priority.STUDENT),
        (Role.STUDENT_ORG, Priority.STUDENT_ORG),
        (Role.ADMIN, Priority.FACULTY_EVENT),
        (Role.PROFESSOR, Priority.STUDENT),  # a professor's own room request counts as a student's
    ],
)
def test_a_booking_takes_its_priority_from_the_role(role: Role, priority: Priority) -> None:
    assert booking_priority(role) == priority
