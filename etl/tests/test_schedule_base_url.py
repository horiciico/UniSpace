"""The timetable site's address: the default, and ULBS_SCHEDULE_URL (a relay, for a server the site refuses)."""
import importlib
import os
import subprocess
import sys

import pytest

from etl.common import DEFAULT_SCHEDULE_URL, schedule_base_url


@pytest.mark.parametrize("value", [None, "", "   "])
def test_unset_or_blank_uses_the_university_site(value: str | None) -> None:
    assert schedule_base_url(value) == "https://schedule.ulbsibiu.ro" == DEFAULT_SCHEDULE_URL


@pytest.mark.parametrize("value", ["http://host.docker.internal:8787", "http://host.docker.internal:8787/", " http://relay:8787// "])
def test_a_set_value_is_used_without_trailing_slashes_or_spaces(value: str) -> None:
    assert schedule_base_url(value) == value.strip().rstrip("/")
    assert not schedule_base_url(value).endswith("/")


URL_NAMES = [
    ("etl.professors.extract", "PROFESSORS_URL"),
    ("etl.schedule.download", "SCHEDULE_URL"),
    ("etl.schedule.download", "FORMATION_URL"),
    ("etl.schedule.loader", "ROOMS_URL"),
    ("etl.schedule.sync", "FACULTIES_URL"),
    ("etl.schedule.sync", "PLANNING_UNITS_URL"),
]


def test_every_url_follows_ulbs_schedule_url() -> None:
    """A fresh interpreter, because the address is read once, when the modules load."""
    lines = ["import importlib"] + [
        f"print(importlib.import_module({module!r}).{name})" for module, name in URL_NAMES
    ]
    code = "; ".join(lines)
    env = {**os.environ, "ULBS_SCHEDULE_URL": "http://relay.test:8787/"}
    result = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    urls = result.stdout.split()
    assert len(urls) == len(URL_NAMES)
    assert all(url.startswith("http://relay.test:8787/api/faculties") for url in urls), urls


def test_every_url_uses_the_university_site_by_default() -> None:
    for module, name in URL_NAMES:
        url = getattr(importlib.import_module(module), name)
        assert url.startswith(DEFAULT_SCHEDULE_URL + "/api/faculties"), (module, name)
