"""The timetable site's address: the default, and ULBS_SCHEDULE_URL (a relay, for a server the site refuses)."""
import pytest

from etl.common import DEFAULT_SCHEDULE_URL, schedule_base_url
from etl.professors.extract import PROFESSORS_URL
from etl.schedule.download import SCHEDULE_URL
from etl.schedule.loader import ROOMS_URL
from etl.schedule.sync import FACULTIES_URL, PLANNING_UNITS_URL


@pytest.mark.parametrize("value", [None, "", "   "])
def test_unset_or_blank_uses_the_university_site(value: str | None) -> None:
    assert schedule_base_url(value) == "https://schedule.ulbsibiu.ro" == DEFAULT_SCHEDULE_URL


@pytest.mark.parametrize("value", ["http://host.docker.internal:8787", "http://host.docker.internal:8787/", " http://relay:8787// "])
def test_a_set_value_is_used_without_trailing_slashes_or_spaces(value: str) -> None:
    assert schedule_base_url(value) == value.strip().rstrip("/")
    assert not schedule_base_url(value).endswith("/")


def test_every_url_in_the_pipelines_starts_from_the_base() -> None:
    """Without ULBS_SCHEDULE_URL in the test environment, nothing changes for local runs."""
    for url in (PROFESSORS_URL, SCHEDULE_URL, ROOMS_URL, FACULTIES_URL, PLANNING_UNITS_URL):
        assert url.startswith(DEFAULT_SCHEDULE_URL + "/api/faculties")
