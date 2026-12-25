# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Andy Lievertz
# This program is free software: you can redistribute it and/or modify it under the terms of the
# GNU General Public License as published by the Free Software Foundation, version 3.
# This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without
# even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details. You should have received a copy of the GNU General Public
# License along with this program. If not, see <https://www.gnu.org/licenses/>.
"""Shared test helpers: NWS fixture JSON, a fake requests.get router and the example configuration."""

import json
from pathlib import Path
from typing import Any

import pytest
import requests

# Folders and the made-up NWS host the fixtures point at (".invalid" can never resolve, RFC 2606)
TESTS_DIR = Path(__file__).resolve().parent
FIXTURES = TESTS_DIR / "fixtures"
EXAMPLE_CONFIG = TESTS_DIR.parent / "config.example.json"
NWS = "https://ozotest-zz-nws.invalid"
GRID = f"{NWS}/gridpoints/OZT/1,2"
# Latitude and longitude of the example configuration, as the NWS URLs format them
LAT, LON = 39.7392, -104.9903
POINT = "39.7392,-104.9903"


def load_fixture(name: str) -> Any:
    """Returns the decoded JSON of tests/fixtures/<name>."""
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def make_response(url: str, status: int = 200, payload: Any = None) -> requests.Response:
    """Builds a real requests.Response, so raise_for_status and json behave exactly as in production."""
    resp = requests.Response()
    resp.status_code = status
    resp.url = url
    resp.reason = "OK" if status < 400 else "ozotest-zz-error"
    resp._content = json.dumps(payload if payload is not None else {}).encode("utf-8")
    return resp


def make_redirect(url: str, location: str, status: int = 301) -> requests.Response:
    """Builds a redirect response from url to location (absolute or relative), as requests returns it unfollowed."""
    resp = make_response(url, status)
    resp.headers["Location"] = location
    return resp


# Every URL get_weather requests for the example point, mapped to the fixture that answers it
DEFAULT_ROUTES: dict[str, str] = {
    f"{NWS}/alerts/active?point={POINT}": "alerts.json",
    f"{NWS}/points/{POINT}": "points.json",
    f"{GRID}/forecast": "forecast.json",
    f"{GRID}/forecast/hourly": "forecast_hourly.json",
    f"{GRID}/stations": "stations.json",
    f"{NWS}/stations/OZOT1/observations?limit=4": "observations_no_temperature.json",
    f"{NWS}/stations/OZOT2/observations?limit=4": "observations.json",
}


class NwsRouter:
    """
    Stands in for requests.get. Answers each URL from DEFAULT_ROUTES, or from an override: an HTTP status code
    (int), an exception instance to raise, a payload (dict) or a ready-made response (see make_redirect). Records
    every call, and the allow_redirects argument of each call separately.
    """

    def __init__(self) -> None:
        self.overrides: dict[str, Any] = {}
        self.calls: list[tuple[str, dict[str, str], Any]] = []
        self.allow_redirects: list[bool] = []

    def __call__(
        self, url: str, headers: dict[str, str] | None = None, timeout: Any = None, allow_redirects: bool = True
    ) -> requests.Response:
        self.calls.append((url, dict(headers or {}), timeout))
        self.allow_redirects.append(allow_redirects)
        override = self.overrides.get(url)
        if isinstance(override, BaseException):
            raise override
        if isinstance(override, requests.Response):
            return override
        if isinstance(override, int):
            return make_response(url, override)
        if isinstance(override, dict):
            return make_response(url, 200, override)
        if url not in DEFAULT_ROUTES:
            # An unexpected URL is a test failure, never a silent empty answer
            return make_response(url, 404)
        return make_response(url, 200, load_fixture(DEFAULT_ROUTES[url]))

    @property
    def urls(self) -> list[str]:
        """The requested URLs, in order."""
        return [call[0] for call in self.calls]


@pytest.fixture
def nws(monkeypatch: pytest.MonkeyPatch) -> NwsRouter:
    """Patches requests.get (as the module under test sees it) with an NwsRouter and returns it."""
    router = NwsRouter()
    monkeypatch.setattr("ozo_meshtastic_tw.requests.get", router)
    return router


@pytest.fixture
def example_config() -> dict[str, Any]:
    """The shipped config.example.json, decoded (a fresh copy per test)."""
    return json.loads(EXAMPLE_CONFIG.read_text(encoding="utf-8"))


@pytest.fixture
def no_sleep(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Replaces time.sleep with a recorder, so retries and the send delay don't slow the suite."""
    slept: list[float] = []
    monkeypatch.setattr("ozo_meshtastic_tw.time.sleep", slept.append)
    return slept
