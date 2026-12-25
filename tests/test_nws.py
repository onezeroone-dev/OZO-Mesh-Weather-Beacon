# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Andy Lievertz
# This program is free software: you can redistribute it and/or modify it under the terms of the
# GNU General Public License as published by the Free Software Foundation, version 3.
# This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without
# even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details. You should have received a copy of the GNU General Public
# License along with this program. If not, see <https://www.gnu.org/licenses/>.
"""NWS client: alert filtering, per-dataset failure isolation, observations, retries; requests.get is patched."""

import logging
from datetime import UTC, datetime
from typing import Any
from unittest.mock import Mock

import pytest
import requests

import ozo_meshtastic_tw as app
from conftest import GRID, LAT, LON, NWS, POINT, NwsRouter, load_fixture, make_response

NOAA: dict[str, Any] = {"api_url": NWS + "/", "user_agent": "ozotest-zz-agent", "timeout_seconds": 7}
ALL = {"alerts", "hourly", "daily", "obs"}
API_KEY = "ozotest-zz-secret-key-0123456789"


# filter_alerts
def alerts(*pairs: tuple[str, str | None]) -> list[dict[str, Any]]:
    """NWS alert features from (event, severity) pairs."""
    return [{"properties": {"event": event, "severity": severity}} for event, severity in pairs]


FEATURES = alerts(
    ("Tornado Warning", "Extreme"),
    ("Winter Storm Warning", "Severe"),
    ("Wind Advisory", "Moderate"),
    ("Special Weather Statement", "Minor"),
    ("Test Message", "Unknown"),
    ("Odd Alert", None),
)


@pytest.mark.parametrize("flt", [None, {}, {"min_severity": "Minor"}])
def test_filter_alerts_default_keeps_everything(flt: dict[str, Any] | None) -> None:
    assert app.filter_alerts(FEATURES, flt) == [
        "Tornado Warning",
        "Winter Storm Warning",
        "Wind Advisory",
        "Special Weather Statement",
        "Test Message",
        "Odd Alert",
    ]


@pytest.mark.parametrize(
    ("floor", "expected"),
    [
        ("Moderate", ["Tornado Warning", "Winter Storm Warning", "Wind Advisory", "Test Message", "Odd Alert"]),
        ("Severe", ["Tornado Warning", "Winter Storm Warning", "Test Message", "Odd Alert"]),
        # Unknown or missing severity is kept rather than risk hiding something important
        ("Extreme", ["Tornado Warning", "Test Message", "Odd Alert"]),
    ],
)
def test_filter_alerts_severity_floor(floor: str, expected: list[str]) -> None:
    assert app.filter_alerts(FEATURES, {"min_severity": floor}) == expected


def test_filter_alerts_include_is_case_insensitive_and_exclusive() -> None:
    flt = {"include": ["tornado warning", "WIND ADVISORY"]}
    assert app.filter_alerts(FEATURES, flt) == ["Tornado Warning", "Wind Advisory"]


def test_filter_alerts_exclude_is_case_insensitive() -> None:
    flt = {"exclude": ["test message", "odd alert", "SPECIAL WEATHER STATEMENT"]}
    assert app.filter_alerts(FEATURES, flt) == ["Tornado Warning", "Winter Storm Warning", "Wind Advisory"]


def test_filter_alerts_exclude_wins_over_include_and_floor_still_applies() -> None:
    flt = {"include": ["Tornado Warning", "Wind Advisory"], "exclude": ["tornado warning"], "min_severity": "Severe"}
    assert app.filter_alerts(FEATURES, flt) == []
    flt = {"include": ["Tornado Warning", "Wind Advisory"], "min_severity": "Severe"}
    assert app.filter_alerts(FEATURES, flt) == ["Tornado Warning"]


def test_filter_alerts_keeps_duplicates_for_the_message_builder_to_merge() -> None:
    assert app.filter_alerts(load_fixture("alerts.json")["features"], {}) == [
        "Winter Storm Warning",
        "Wind Advisory",
        "Special Weather Statement",
        "Winter Storm Warning",
    ]


# required_data
@pytest.mark.parametrize(
    ("msg_cfg", "expected"),
    [
        ({}, {"hourly", "daily", "obs", "alerts"}),
        ({"fields": ["time", "sun", "moon"], "alerts": "off"}, set()),
        ({"fields": ["time"], "alerts": "inline"}, {"alerts"}),
        ({"fields": ["precip"], "alerts": "off"}, {"hourly"}),
        ({"fields": ["outlook", "high_low"], "alerts": "off"}, {"daily"}),
        ({"fields": ["observation"], "alerts": "off"}, {"obs"}),
    ],
)
def test_required_data(msg_cfg: dict[str, Any], expected: set[str]) -> None:
    assert app.required_data(msg_cfg) == expected


# get_weather
def test_get_weather_success_fetches_every_dataset(nws: NwsRouter) -> None:
    weather = app.get_weather(LAT, LON, NOAA, ALL, {"min_severity": "Moderate"})
    assert weather["failed"] == []
    assert weather["alerts"] == ["Winter Storm Warning", "Wind Advisory", "Winter Storm Warning"]
    assert [p["temperature"] for p in weather["hourly"]] == [29, 34]
    assert [p["name"] for p in weather["daily"]] == ["This Afternoon", "Tonight", "Saturday"]
    # The first station reports no temperature, so the second one is used; the fourth is never asked
    assert weather["obs"] == {
        "temp_c": -1.1,
        "humidity": 61.3,
        "gust_kmh": 40,
        "pressure_hpa": 1018.0,
        "trend": "rising",
        "time": datetime(2026, 12, 25, 18, 52, tzinfo=UTC),
    }
    assert nws.urls == [
        f"{NWS}/alerts/active?point={POINT}",
        f"{NWS}/points/{POINT}",
        f"{GRID}/forecast/hourly",
        f"{GRID}/forecast",
        f"{GRID}/stations",
        f"{NWS}/stations/OZOT1/observations?limit=4",
        f"{NWS}/stations/OZOT2/observations?limit=4",
    ]


def test_get_weather_sends_headers_and_timeout_without_a_key(nws: NwsRouter) -> None:
    app.get_weather(LAT, LON, NOAA, {"alerts"})
    (_, headers, timeout) = nws.calls[0]
    assert headers == {"User-Agent": "ozotest-zz-agent", "Accept": "application/geo+json"}
    assert timeout == 7


def test_get_weather_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    router = NwsRouter()
    monkeypatch.setattr("ozo_meshtastic_tw.requests.get", router)
    app.get_weather(1.5, -2.25, {}, {"alerts"})
    url, headers, timeout = router.calls[0]
    assert url == "https://api.weather.gov/alerts/active?point=1.5000,-2.2500"
    assert headers["User-Agent"] == "OZO-Mesh-Weather-Beacon"
    assert timeout == 20


def test_get_weather_keeps_a_configured_user_agent(nws: NwsRouter) -> None:
    # Configs written before the rename (D7) set their own user_agent; it must be sent unchanged
    app.get_weather(
        LAT, LON, NOAA | {"user_agent": "OZO-Meshtastic-Time-and-Weather (ozotest@example.invalid)"}, {"alerts"}
    )
    assert nws.calls[0][1]["User-Agent"] == "OZO-Meshtastic-Time-and-Weather (ozotest@example.invalid)"


def test_example_config_user_agent_names_the_product(example_config: dict[str, Any]) -> None:
    assert example_config["noaa"]["user_agent"] == "OZO-Mesh-Weather-Beacon (you@example.com)"


def test_get_weather_sends_the_api_key_but_never_logs_it(nws: NwsRouter, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    # Make every request fail so every warning path logs
    for url in (f"{NWS}/alerts/active?point={POINT}", f"{NWS}/points/{POINT}"):
        nws.overrides[url] = requests.ConnectionError(f"ozotest-zz-refused {url}")
    weather = app.get_weather(LAT, LON, NOAA | {"api_key": API_KEY}, ALL)
    assert weather["failed"] == ["alerts", "daily", "hourly", "obs"]
    assert all(headers.get("X-Api-Key") == API_KEY for _, headers, _ in nws.calls)
    assert caplog.records, "the failures should have been logged"
    assert API_KEY not in caplog.text


def test_get_weather_empty_api_key_is_not_sent(nws: NwsRouter) -> None:
    app.get_weather(LAT, LON, NOAA | {"api_key": ""}, {"alerts"})
    assert "X-Api-Key" not in nws.calls[0][1]


def test_get_weather_only_requests_what_is_needed(nws: NwsRouter) -> None:
    weather = app.get_weather(LAT, LON, NOAA, {"daily"})
    assert nws.urls == [f"{NWS}/points/{POINT}", f"{GRID}/forecast"]
    assert set(weather) == {"failed", "daily"}


def test_get_weather_alerts_only_skips_the_point_lookup(nws: NwsRouter) -> None:
    app.get_weather(LAT, LON, NOAA, {"alerts"})
    assert nws.urls == [f"{NWS}/alerts/active?point={POINT}"]


@pytest.mark.parametrize(
    ("broken_url", "failed_name"),
    [
        (f"{NWS}/alerts/active?point={POINT}", "alerts"),
        (f"{GRID}/forecast/hourly", "hourly"),
        (f"{GRID}/forecast", "daily"),
        (f"{GRID}/stations", "obs"),
    ],
)
def test_get_weather_isolates_a_failed_dataset(nws: NwsRouter, broken_url: str, failed_name: str) -> None:
    nws.overrides[broken_url] = 503
    weather = app.get_weather(LAT, LON, NOAA, ALL)
    assert weather["failed"] == [failed_name]
    assert failed_name not in weather
    # Everything else still arrived
    assert set(weather) == {"failed"} | (ALL - {failed_name})


def test_get_weather_point_lookup_failure_fails_every_dependent_dataset(
    nws: NwsRouter, caplog: pytest.LogCaptureFixture
) -> None:
    nws.overrides[f"{NWS}/points/{POINT}"] = 404
    weather = app.get_weather(LAT, LON, NOAA, ALL)
    assert weather["failed"] == ["daily", "hourly", "obs"]
    assert weather["alerts"] == [
        "Winter Storm Warning",
        "Wind Advisory",
        "Special Weather Statement",
        "Winter Storm Warning",
    ]
    assert nws.urls == [f"{NWS}/alerts/active?point={POINT}", f"{NWS}/points/{POINT}"]
    assert "hourly lookup failed: 404" in caplog.text


def test_get_weather_point_failure_fails_only_the_needed_datasets(nws: NwsRouter) -> None:
    nws.overrides[f"{NWS}/points/{POINT}"] = 500
    assert app.get_weather(LAT, LON, NOAA, {"obs"})["failed"] == ["obs"]


def test_get_weather_malformed_forecast_fails_that_dataset(nws: NwsRouter) -> None:
    nws.overrides[f"{GRID}/forecast"] = {"properties": {}}  # no "periods"
    weather = app.get_weather(LAT, LON, NOAA, {"daily", "hourly"})
    assert weather["failed"] == ["daily"]
    assert len(weather["hourly"]) == 2


def test_get_weather_retries_a_server_error_then_succeeds(
    monkeypatch: pytest.MonkeyPatch, no_sleep: list[float]
) -> None:
    url = f"{GRID}/forecast"
    router = NwsRouter()
    first_failures = iter([502])

    # The forecast fails once with a 502, then the router answers normally
    def flaky(
        u: str, headers: dict[str, str] | None = None, timeout: Any = None, allow_redirects: bool = True
    ) -> requests.Response:
        status = next(first_failures, None) if u == url else None
        return router(u, headers, timeout) if status is None else make_response(u, status)

    monkeypatch.setattr("ozo_meshtastic_tw.requests.get", flaky)
    weather = app.get_weather(LAT, LON, NOAA, {"daily"}, retry=(3, 1.5))
    assert weather["failed"] == []
    assert [p["temperature"] for p in weather["daily"]] == [41, 20, 45]
    assert router.urls == [f"{NWS}/points/{POINT}", url]  # the 502 attempt bypassed the router
    assert no_sleep == [1.5]


def test_get_weather_does_not_retry_a_client_error(nws: NwsRouter, no_sleep: list[float]) -> None:
    nws.overrides[f"{GRID}/forecast"] = 404
    weather = app.get_weather(LAT, LON, NOAA, {"daily"}, retry=(3, 1))
    assert weather["failed"] == ["daily"]
    assert nws.urls.count(f"{GRID}/forecast") == 1
    assert no_sleep == []


def test_get_weather_gives_up_after_the_last_attempt(nws: NwsRouter, no_sleep: list[float]) -> None:
    nws.overrides[f"{NWS}/alerts/active?point={POINT}"] = 503
    weather = app.get_weather(LAT, LON, NOAA, {"alerts"}, retry=(3, 2))
    assert weather["failed"] == ["alerts"]
    assert len(nws.calls) == 3
    assert no_sleep == [2, 2]


# get_observation
def test_get_observation_none_when_no_station_reports_temperature(nws: NwsRouter) -> None:
    nws.overrides[f"{NWS}/stations/OZOT2/observations?limit=4"] = load_fixture("observations_no_temperature.json")
    nws.overrides[f"{NWS}/stations/OZOT3/observations?limit=4"] = {"features": []}
    assert app.get_observation(f"{GRID}/stations", {}, 5) is None
    # Only the three nearest stations are tried
    assert f"{NWS}/stations/OZOT4/observations?limit=4" not in nws.urls
    assert f"{NWS}/stations/OZOT3/observations?limit=4" in nws.urls


def test_get_weather_obs_none_is_not_a_failure(nws: NwsRouter) -> None:
    nws.overrides[f"{GRID}/stations"] = {"features": []}
    weather = app.get_weather(LAT, LON, NOAA, {"obs"})
    assert weather == {"failed": [], "obs": None}


# _summarize_observation
def feature(ts: str, pressure_pa: float | None, temp: float | None = 5.0) -> dict[str, Any]:
    """One observation feature."""
    return {
        "properties": {
            "timestamp": ts,
            "temperature": {"value": temp},
            "relativeHumidity": {"value": 50},
            "windGust": None,
            "barometricPressure": {"value": pressure_pa},
        }
    }


@pytest.mark.parametrize(
    ("old_pa", "trend"),
    [(101200, "rising"), (101250, "steady"), (101300, "steady"), (101350, "steady"), (101400, "falling")],
)
def test_pressure_trend_thresholds(old_pa: float, trend: str) -> None:
    # Latest 1013 hPa; a change of exactly 1 hPa counts as rising or falling
    features = [feature("2026-12-25T18:00:00+00:00", 101300), feature("2026-12-25T15:00:00+00:00", old_pa)]
    obs = app._summarize_observation(features)
    assert obs["pressure_hpa"] == 1013.0
    assert obs["trend"] == trend


def test_trend_uses_the_oldest_reading_with_pressure() -> None:
    features = [
        feature("2026-12-25T18:00:00+00:00", 101300),
        feature("2026-12-25T17:00:00+00:00", 101000),  # 1 hour old: too recent
        feature("2026-12-25T15:00:00+00:00", 101500),  # oldest with pressure: falling
        feature("2026-12-25T14:00:00+00:00", None),
    ]
    assert app._summarize_observation(features)["trend"] == "falling"


def test_trend_needs_two_hours_between_readings() -> None:
    features = [feature("2026-12-25T18:00:00+00:00", 101300), feature("2026-12-25T16:00:01+00:00", 100000)]
    assert app._summarize_observation(features)["trend"] is None
    features = [feature("2026-12-25T18:00:00+00:00", 101300), feature("2026-12-25T16:00:00+00:00", 100000)]
    assert app._summarize_observation(features)["trend"] == "rising"


def test_no_pressure_means_no_trend() -> None:
    features = [feature("2026-12-25T18:00:00+00:00", None), feature("2026-12-25T12:00:00+00:00", 100000)]
    obs = app._summarize_observation(features)
    assert obs["pressure_hpa"] is None
    assert obs["trend"] is None


def test_single_observation_has_pressure_but_no_trend() -> None:
    obs = app._summarize_observation([feature("2026-12-25T18:00:00Z", 101325, temp=-3.5)])
    assert obs == {
        "temp_c": -3.5,
        "humidity": 50,
        "gust_kmh": None,
        "pressure_hpa": 1013.25,
        "trend": None,
        "time": datetime(2026, 12, 25, 18, 0, tzinfo=UTC),
    }


# _transient and with_retry
def http_error(status: int) -> requests.HTTPError:
    """An HTTPError carrying a response with the given status."""
    return requests.HTTPError(response=make_response("https://ozotest-zz-nws.invalid/x", status))


@pytest.mark.parametrize(
    ("exc", "transient"),
    [
        (http_error(400), False),
        (http_error(403), False),
        (http_error(404), False),
        (http_error(428), False),
        (http_error(429), True),
        (http_error(499), False),
        (http_error(500), True),
        (http_error(503), True),
        (requests.HTTPError("no response attached"), True),
        (requests.ConnectionError("ozotest-zz"), True),
        (requests.Timeout("ozotest-zz"), True),
        (OSError("ozotest-zz"), True),
        (RuntimeError("no GPS fix/time received from gpsd"), True),
        (ValueError("ozotest-zz"), False),
        (KeyError("periods"), False),
        (requests.JSONDecodeError("Expecting value", "", 0), False),  # a ValueError subclass
    ],
)
def test_transient(exc: Exception, transient: bool) -> None:
    assert app._transient(exc) is transient


def test_with_retry_retries_transient_errors_then_returns(
    no_sleep: list[float], caplog: pytest.LogCaptureFixture
) -> None:
    func = Mock(side_effect=[OSError("ozotest-zz-1"), OSError("ozotest-zz-2"), "ozotest-zz-ok"])
    assert app.with_retry(func, "ozotest-zz-op", 3, 4) == "ozotest-zz-ok"
    assert func.call_count == 3
    assert no_sleep == [4, 4]
    assert "ozotest-zz-op failed (attempt 1/3): ozotest-zz-1; retrying in 4s" in caplog.text
    assert "ozotest-zz-op failed (attempt 2/3): ozotest-zz-2; retrying in 4s" in caplog.text


def test_with_retry_reraises_the_last_error(no_sleep: list[float]) -> None:
    func = Mock(side_effect=[OSError("ozotest-zz-1"), OSError("ozotest-zz-2")])
    with pytest.raises(OSError, match="ozotest-zz-2"):
        app.with_retry(func, "ozotest-zz-op", 2, 0)
    assert no_sleep == [0]


def test_with_retry_stops_at_once_on_a_permanent_error(no_sleep: list[float]) -> None:
    func = Mock(side_effect=ValueError("ozotest-zz-bad"))
    with pytest.raises(ValueError, match="ozotest-zz-bad"):
        app.with_retry(func, "ozotest-zz-op", 5, 1)
    assert func.call_count == 1
    assert no_sleep == []


def test_retry_policy_defaults_and_overrides() -> None:
    assert app.retry_policy({}) == (3, 5.0)
    assert app.retry_policy({"retry": {"attempts": "2", "delay_seconds": 0}}) == (2, 0.0)
