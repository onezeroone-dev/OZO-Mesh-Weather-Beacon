# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Andy Lievertz
# This program is free software: you can redistribute it and/or modify it under the terms of the
# GNU General Public License as published by the Free Software Foundation, version 3.
# This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without
# even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details. You should have received a copy of the GNU General Public
# License along with this program. If not, see <https://www.gnu.org/licenses/>.
"""The NWS API key goes only to https URLs on the configured host, never to links or redirects elsewhere."""

import copy
import json
import logging
from pathlib import Path
from typing import Any

import pytest

import ozo_meshtastic_tw as app
from conftest import GRID, LAT, LON, NWS, POINT, NwsRouter, load_fixture, make_redirect

API_KEY = "ozotest-zz-secret-key-0123456789"
NOAA: dict[str, Any] = {"api_url": NWS, "user_agent": "ozotest-zz-agent", "api_key": API_KEY}
FOREIGN = "https://ozotest-zz-elsewhere.invalid"
AGENT = {"User-Agent": "ozotest-zz-agent", "Accept": "application/geo+json"}


def headers_for(router: NwsRouter, url: str) -> dict[str, str]:
    """The headers of the first request to url."""
    return next(headers for called, headers, _ in router.calls if called == url)


def test_key_goes_to_every_url_on_the_configured_host(nws: NwsRouter) -> None:
    weather = app.get_weather(LAT, LON, NOAA, {"alerts", "hourly", "daily", "obs"})
    assert weather["failed"] == []
    assert len(nws.calls) == 7
    assert all(headers == AGENT | {"X-Api-Key": API_KEY} for _, headers, _ in nws.calls)


def test_links_to_another_host_get_no_key_but_keep_the_user_agent(nws: NwsRouter) -> None:
    # The point document (NWS JSON) names forecast and station URLs on a foreign host
    point = load_fixture("points.json")
    point["properties"]["forecast"] = f"{FOREIGN}/forecast"
    point["properties"]["observationStations"] = f"{FOREIGN}/stations"
    nws.overrides[f"{NWS}/points/{POINT}"] = point
    nws.overrides[f"{FOREIGN}/forecast"] = load_fixture("forecast.json")
    stations = load_fixture("stations.json")
    stations["features"] = [{"id": f"{FOREIGN}/stations/OZOT9"}]
    nws.overrides[f"{FOREIGN}/stations"] = stations
    nws.overrides[f"{FOREIGN}/stations/OZOT9/observations?limit=4"] = load_fixture("observations.json")
    weather = app.get_weather(LAT, LON, NOAA, {"daily", "obs"})
    assert weather["failed"] == []
    assert headers_for(nws, f"{NWS}/points/{POINT}") == AGENT | {"X-Api-Key": API_KEY}
    for url in (f"{FOREIGN}/forecast", f"{FOREIGN}/stations", f"{FOREIGN}/stations/OZOT9/observations?limit=4"):
        assert headers_for(nws, url) == AGENT, url


@pytest.mark.parametrize(
    "url",
    [
        "http://ozotest-zz-nws.invalid/forecast",  # same host, downgraded to http
        "https://ozotest-zz-nws.invalid:8443/forecast",  # same host, another port
        "https://ozotest-zz-nws.invalid.example/forecast",  # a host that only starts the same
        "https://sub.ozotest-zz-nws.invalid/forecast",  # a subdomain
    ],
)
def test_request_headers_withhold_the_key_from_other_origins(url: str) -> None:
    assert app._request_headers(url, AGENT, (NWS, API_KEY)) == AGENT


@pytest.mark.parametrize(
    "url",
    ["https://OZOTEST-ZZ-NWS.invalid/x", "https://ozotest-zz-nws.invalid:443/x", "HTTPS://ozotest-zz-nws.invalid/x"],
)
def test_request_headers_same_origin_ignores_case_and_the_default_port(url: str) -> None:
    assert app._request_headers(url, AGENT, (NWS + "/", API_KEY)) == AGENT | {"X-Api-Key": API_KEY}


def test_request_headers_never_send_the_key_to_an_http_api_url() -> None:
    assert app._request_headers(
        "http://ozotest-zz-nws.invalid/x", AGENT, ("http://ozotest-zz-nws.invalid", API_KEY)
    ) == (AGENT)


def test_request_headers_do_not_change_the_common_headers() -> None:
    common = dict(AGENT)
    app._request_headers(f"{NWS}/x", common, (NWS, API_KEY))
    assert common == AGENT


def test_redirect_to_another_host_drops_the_key(nws: NwsRouter) -> None:
    alerts_url = f"{NWS}/alerts/active?point={POINT}"
    nws.overrides[alerts_url] = make_redirect(alerts_url, f"{FOREIGN}/alerts")
    nws.overrides[f"{FOREIGN}/alerts"] = load_fixture("alerts.json")
    weather = app.get_weather(LAT, LON, NOAA, {"alerts"})
    assert weather["failed"] == []
    assert weather["alerts"]
    assert nws.urls == [alerts_url, f"{FOREIGN}/alerts"]
    assert headers_for(nws, alerts_url) == AGENT | {"X-Api-Key": API_KEY}
    assert headers_for(nws, f"{FOREIGN}/alerts") == AGENT
    # requests is never allowed to follow a redirect itself (it would keep the custom header)
    assert nws.allow_redirects == [False, False]


def test_relative_redirect_on_the_same_host_keeps_the_key(nws: NwsRouter) -> None:
    nws.overrides[f"{NWS}/points/{POINT}"] = make_redirect(f"{NWS}/points/{POINT}", "/ozotest-zz-moved", 308)
    nws.overrides[f"{NWS}/ozotest-zz-moved"] = load_fixture("points.json")
    weather = app.get_weather(LAT, LON, NOAA, {"daily"})
    assert weather["failed"] == []
    assert nws.urls[:2] == [f"{NWS}/points/{POINT}", f"{NWS}/ozotest-zz-moved"]
    assert headers_for(nws, f"{NWS}/ozotest-zz-moved") == AGENT | {"X-Api-Key": API_KEY}


def test_redirect_loop_is_a_failure_not_a_hang(nws: NwsRouter) -> None:
    alerts_url = f"{NWS}/alerts/active?point={POINT}"
    nws.overrides[alerts_url] = make_redirect(alerts_url, alerts_url, 302)
    weather = app.get_weather(LAT, LON, NOAA, {"alerts"})
    assert weather["failed"] == ["alerts"]
    assert len(nws.calls) == app.NWS_MAX_REDIRECTS + 1


def test_redirect_answer_from_the_final_url_is_checked(nws: NwsRouter) -> None:
    forecast_url = f"{GRID}/forecast"
    nws.overrides[forecast_url] = make_redirect(forecast_url, f"{FOREIGN}/gone")
    nws.overrides[f"{FOREIGN}/gone"] = 404
    weather = app.get_weather(LAT, LON, NOAA, {"daily"})
    assert weather["failed"] == ["daily"]


def write(tmp_path: Path, cfg: dict[str, Any]) -> Path:
    """Writes cfg as JSON to a test-only file name and returns the path."""
    path = tmp_path / "ozotest-zz-config.json"
    path.write_text(json.dumps(cfg), encoding="utf-8")
    return path


BASE_CFG: dict[str, Any] = {"schedule": {"interval_minutes": 60}}


def test_load_config_warns_once_when_the_key_would_go_over_http(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    cfg = copy.deepcopy(BASE_CFG) | {"noaa": {"api_url": "http://ozotest-zz-nws.invalid", "api_key": API_KEY}}
    with caplog.at_level(logging.WARNING):
        app.load_config(write(tmp_path, cfg))
    assert [r.getMessage() for r in caplog.records] == [
        "noaa.api_key is not sent because noaa.api_url is not an https address"
    ]
    assert API_KEY not in caplog.text


@pytest.mark.parametrize(
    "noaa",
    [{}, {"api_key": API_KEY}, {"api_url": NWS, "api_key": API_KEY}, {"api_url": "http://ozotest-zz-nws.invalid"}],
)
def test_load_config_is_quiet_for_https_or_without_a_key(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, noaa: dict[str, Any]
) -> None:
    with caplog.at_level(logging.WARNING):
        app.load_config(write(tmp_path, copy.deepcopy(BASE_CFG) | {"noaa": noaa}))
    assert caplog.records == []


def test_http_api_url_still_works_without_the_key(monkeypatch: pytest.MonkeyPatch) -> None:
    # An http api_url keeps working (backwards compatible); only the key is withheld
    http_nws = "http://ozotest-zz-nws.invalid"
    router = NwsRouter()
    router.overrides[f"{http_nws}/alerts/active?point={POINT}"] = load_fixture("alerts.json")
    monkeypatch.setattr("ozo_meshtastic_tw.requests.get", router)
    weather = app.get_weather(LAT, LON, {"api_url": http_nws, "api_key": API_KEY}, {"alerts"})
    assert weather["failed"] == []
    assert "X-Api-Key" not in router.calls[0][1]
