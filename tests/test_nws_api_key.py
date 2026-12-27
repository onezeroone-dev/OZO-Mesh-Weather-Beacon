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
import socket
from pathlib import Path
from typing import Any

import pytest
import requests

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


# F-1 (security review of 2026-12-26): urlsplit and requests read these URLs differently. urlsplit takes everything
# before the last "@" as a user name, or gives up on the port; requests ends the host at the first backslash. Each
# entry is the URL and the host and port requests really connects to, which is never the configured origin.
ELSEWHERE = "ozotest-zz-elsewhere.invalid"
MISREAD_URLS: list[tuple[str, tuple[str, int]]] = [
    (rf"https://{ELSEWHERE}\@ozotest-zz-nws.invalid/x", (ELSEWHERE, 443)),
    (rf"https://{ELSEWHERE}\@ozotest-zz-nws.invalid", (ELSEWHERE, 443)),
    (rf"https://{ELSEWHERE}\\@ozotest-zz-nws.invalid/x", (ELSEWHERE, 443)),
    (rf"https://{ELSEWHERE}\@\@ozotest-zz-nws.invalid/x", (ELSEWHERE, 443)),
    (rf"https://{ELSEWHERE}\@ozotest-zz@ozotest-zz-nws.invalid/x", (ELSEWHERE, 443)),
    (rf"https://{ELSEWHERE}:8443\@ozotest-zz-nws.invalid/x", (ELSEWHERE, 8443)),
    (rf"https://{ELSEWHERE}\@ozotest-zz-nws.invalid:443/x?y=1", (ELSEWHERE, 443)),
    (rf"HTTPS://{ELSEWHERE}\@OZOTEST-ZZ-NWS.invalid/x", (ELSEWHERE, 443)),
    (rf" https://{ELSEWHERE}\@ozotest-zz-nws.invalid/x", (ELSEWHERE, 443)),
    (r"https://127.0.0.1\@ozotest-zz-nws.invalid/x", ("127.0.0.1", 443)),
    # No "@": the configured host, but another port, which is another origin
    (r"https://ozotest-zz-nws.invalid:8443\x", ("ozotest-zz-nws.invalid", 8443)),
]
MISREAD_IDS = [f"misread-{number}" for number in range(1, len(MISREAD_URLS) + 1)]


class Connected(Exception):
    """Raised in place of opening a connection; carries the scheme, host and port requests asked urllib3 for."""


def connection_target(monkeypatch: pytest.MonkeyPatch, url: str) -> tuple[str, str, int]:
    """
    Sends url through the real requests and urllib3 code up to the point where a connection would be opened, and
    returns the scheme, host and port of that connection. Nothing reaches the network: the step that opens the
    connection is replaced, and a URL that gets no further than requests fails the test. If a later requests or
    urllib3 opens connections another way, the test fails before any name lookup or connection.
    """

    def refuse_to_connect(
        self: Any, host: str | None, port: int | None = None, scheme: str | None = "http", pool_kwargs: Any = None
    ) -> Any:
        raise Connected(scheme, host, port)

    def fail(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("requests reached the socket layer without PoolManager.connection_from_host")

    monkeypatch.setattr("urllib3.PoolManager.connection_from_host", refuse_to_connect)
    monkeypatch.setattr(socket, "getaddrinfo", fail)
    monkeypatch.setattr(socket.socket, "connect", fail)
    with requests.Session() as session:
        # No proxy or other settings from the environment, so the connection asked for is the URL's own
        session.trust_env = False
        with pytest.raises(Connected) as info:
            session.get(url, timeout=1, allow_redirects=False)
    scheme, host, port = info.value.args
    # requests passes no port when the URL has none; urllib3 then uses the scheme's own
    return scheme, host, port or {"https": 443, "http": 80}[scheme]


@pytest.mark.parametrize(("url", "target"), MISREAD_URLS, ids=MISREAD_IDS)
def test_request_headers_withhold_the_key_from_a_url_requests_sends_elsewhere(
    monkeypatch: pytest.MonkeyPatch, url: str, target: tuple[str, int]
) -> None:
    # The premise, checked against the installed requests: the connection goes somewhere other than the configured
    # origin (https, ozotest-zz-nws.invalid, 443)
    assert connection_target(monkeypatch, url) == ("https", *target)
    assert app._request_headers(url, AGENT, (NWS, API_KEY)) == AGENT


@pytest.mark.parametrize(
    "url",
    [
        "https://ozotest-zz-nws.invalid/x",
        "https://ozotest-zz-nws.invalid",
        "https://OZOTEST-ZZ-NWS.invalid:443/x?y=1",
        "HTTPS://ozotest-zz-nws.invalid/gridpoints/OZT/1,2/forecast/hourly",
        "https://ozotest-zz-nws.invalid/alerts/active?point=39.7392,-104.9903",
        "https://ozotest-zz@ozotest-zz-nws.invalid/x",
        # A backslash after the host and port is part of the path for both readers
        "https://ozotest-zz-nws.invalid/x\\y",
    ],
)
def test_key_goes_only_where_requests_connects_to_the_configured_origin(
    monkeypatch: pytest.MonkeyPatch, url: str
) -> None:
    assert connection_target(monkeypatch, url) == ("https", "ozotest-zz-nws.invalid", 443)
    assert app._request_headers(url, AGENT, (NWS, API_KEY)) == AGENT | {"X-Api-Key": API_KEY}


def test_key_is_withheld_when_only_requests_reads_the_configured_origin(monkeypatch: pytest.MonkeyPatch) -> None:
    # Both readings must agree: urlsplit reads this host as "ozotest-zz-nws.invalid\x". It got no key before the
    # fix for F-1 either; the fix only ever withholds more
    url = r"https://ozotest-zz-nws.invalid\x"
    assert connection_target(monkeypatch, url) == ("https", "ozotest-zz-nws.invalid", 443)
    assert app._request_headers(url, AGENT, (NWS, API_KEY)) == AGENT


def test_key_still_goes_to_an_api_url_with_an_international_host_name() -> None:
    # requests sends such a name in its ASCII form (xn--...); the configured URL and the requested one still agree
    base = "https://ozotest-zz-m\N{LATIN SMALL LETTER U WITH DIAERESIS}nchen.invalid"
    assert app._request_headers(f"{base}/x", AGENT, (base, API_KEY)) == AGENT | {"X-Api-Key": API_KEY}


@pytest.mark.parametrize(
    "url",
    [
        "https://ozotest-zz-nws.invalid:99999/x",  # requests refuses the port
        "ht\ttps://ozotest-zz-nws.invalid/x",  # urlsplit drops the tab; requests has no adapter for the scheme
    ],
)
def test_request_headers_withhold_the_key_from_a_url_requests_refuses(url: str) -> None:
    assert app._request_headers(url, AGENT, (NWS, API_KEY)) == AGENT
    assert app._sent_origin(url) is None


def test_two_urls_requests_refuses_do_not_count_as_the_same_origin() -> None:
    # Neither the configured URL nor the requested one has an origin requests would connect to; "none" twice is
    # not a match
    base = "https://ozotest-zz-nws.invalid:99999"
    assert app._origin(f"{base}/x") == app._origin(base)
    assert app._request_headers(f"{base}/x", AGENT, (base, API_KEY)) == AGENT


@pytest.mark.parametrize("api_key", [None, (NWS, ""), (NWS, None)])
def test_without_a_key_the_url_is_not_examined_at_all(monkeypatch: pytest.MonkeyPatch, api_key: Any) -> None:
    # Operators with no key set get exactly the old behaviour: no parsing, so no new way to fail
    def fail(*args: Any, **kwargs: Any) -> None:
        raise AssertionError("the URL was examined although no key is configured")

    monkeypatch.setattr(app, "_origin", fail)
    monkeypatch.setattr(app, "_sent_origin", fail)
    assert app._request_headers(MISREAD_URLS[0][0], AGENT, api_key) == AGENT


def test_redirect_that_requests_sends_to_another_host_drops_the_key(nws: NwsRouter) -> None:
    alerts_url = f"{NWS}/alerts/active?point={POINT}"
    misread = rf"https://{ELSEWHERE}\@ozotest-zz-nws.invalid/alerts"
    nws.overrides[alerts_url] = make_redirect(alerts_url, misread, 302)
    nws.overrides[misread] = load_fixture("alerts.json")
    weather = app.get_weather(LAT, LON, NOAA, {"alerts"})
    # The lookup itself still works; only the key is withheld
    assert weather["failed"] == []
    assert weather["alerts"]
    assert nws.urls == [alerts_url, misread]
    assert headers_for(nws, alerts_url) == AGENT | {"X-Api-Key": API_KEY}
    assert headers_for(nws, misread) == AGENT


def test_link_that_requests_sends_to_another_host_gets_no_key(nws: NwsRouter) -> None:
    misread = rf"https://{ELSEWHERE}\@ozotest-zz-nws.invalid/forecast"
    point = load_fixture("points.json")
    point["properties"]["forecast"] = misread
    nws.overrides[f"{NWS}/points/{POINT}"] = point
    nws.overrides[misread] = load_fixture("forecast.json")
    weather = app.get_weather(LAT, LON, NOAA, {"daily"})
    assert weather["failed"] == []
    assert headers_for(nws, f"{NWS}/points/{POINT}") == AGENT | {"X-Api-Key": API_KEY}
    assert headers_for(nws, misread) == AGENT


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
