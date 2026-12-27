# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Andy Lievertz
# This program is free software: you can redistribute it and/or modify it under the terms of the
# GNU General Public License as published by the Free Software Foundation, version 3.
# This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without
# even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details. You should have received a copy of the GNU General Public
# License along with this program. If not, see <https://www.gnu.org/licenses/>.
"""build_messages, the last_sent.json minimum-interval guard and broadcast_once's summary line."""

import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from unittest.mock import Mock, patch
from zoneinfo import ZoneInfo

import pytest

import ozo_meshtastic_tw as app
from conftest import GRID, NWS, NwsRouter, load_fixture

DENVER = ZoneInfo("America/Denver")
FIX = {"class": "TPV", "mode": 3, "time": "2026-12-25T19:00:00.000Z", "lat": 40.0, "lon": -105.25}


def base_cfg(**changes: Any) -> dict[str, Any]:
    """A configuration with a fixed time source, one attempt and no state file."""
    cfg: dict[str, Any] = {
        "schedule": {"interval_minutes": 60},
        "message": {"fields": ["time", "time_sync", "conditions"], "alerts": "separate"},
        "noaa": {"api_url": NWS, "user_agent": "ozotest-zz-agent"},
        "retry": {"attempts": 1, "delay_seconds": 0},
        "location": {"latitude": 39.7392, "longitude": -104.9903},
    }
    return cfg | changes


# build_messages
def test_build_messages_with_gps_time_and_alerts(nws: NwsRouter) -> None:
    with patch.object(app, "read_gpsd", return_value=FIX):
        result = app.build_messages(base_cfg(), DENVER)
    assert result == {
        "texts": [
            "2026-12-25 12:00 MST | GPS time | Pt Cldy 34F wind NW 10mph",
            "ALERT: Winter Storm Warning, Wind Advisory, Special Weather Statement",
        ],
        "time_source": "GPS time",
        "failed": [],
    }


def test_configured_location_wins_over_the_gps_position(nws: NwsRouter) -> None:
    with patch.object(app, "read_gpsd", return_value=FIX):
        app.build_messages(base_cfg(), DENVER)
    assert nws.urls[0] == f"{NWS}/alerts/active?point=39.7392,-104.9903"


def test_gps_position_is_used_without_a_configured_location(nws: NwsRouter) -> None:
    with patch.object(app, "read_gpsd", return_value=FIX):
        result = app.build_messages(base_cfg(location={}), DENVER)
    assert nws.urls[0] == f"{NWS}/alerts/active?point=40.0000,-105.2500"
    # The fixtures only answer the example point, so both lookups 404 for the GPS point
    assert result["failed"] == ["alerts", "hourly"]


def test_gps_failure_without_fixed_location_propagates() -> None:
    with (
        patch.object(app, "read_gpsd", side_effect=RuntimeError("no GPS fix/time received from gpsd")),
        pytest.raises(RuntimeError, match="no GPS fix"),
    ):
        app.build_messages(base_cfg(location={}), DENVER)


def test_gps_failure_with_fixed_location_falls_back_to_the_clock(
    nws: NwsRouter, caplog: pytest.LogCaptureFixture
) -> None:
    # The system clock is fixed inside the hourly fixture's current period (12:00 to 13:00 -07:00), half an hour
    # from the GPS time the other tests use, so the test never depends on the day it runs
    fake_datetime = Mock(wraps=datetime)
    fake_datetime.now.side_effect = lambda tz=None: datetime(2026, 12, 25, 19, 30, tzinfo=tz)
    with (
        patch.object(app, "read_gpsd", side_effect=ConnectionRefusedError(111, "Connection refused")),
        patch.object(app.time, "sleep"),
        patch.object(app, "datetime", fake_datetime),
    ):
        result = app.build_messages(base_cfg(), DENVER)
    # The clock was read once, in UTC
    fake_datetime.now.assert_called_once_with(UTC)
    assert result == {
        "texts": [
            "2026-12-25 12:30 MST | SYSTEM CLOCK-NOT GPS | Pt Cldy 34F wind NW 10mph",
            "ALERT: Winter Storm Warning, Wind Advisory, Special Weather Statement",
        ],
        "time_source": "SYSTEM CLOCK-NOT GPS",
        "failed": [],
    }
    assert "GPS unavailable ([Errno 111] Connection refused); using SYSTEM CLOCK" in caplog.text


def test_dry_run_fallback_works_without_a_location(caplog: pytest.LogCaptureFixture) -> None:
    cfg = base_cfg(location={}, message={"fields": ["time_sync"], "alerts": "off"})
    with patch.object(app, "read_gpsd", side_effect=RuntimeError("ozotest-zz")):
        result = app.build_messages(cfg, DENVER, allow_clock_fallback=True)
    assert result == {"texts": ["SYSTEM CLOCK-NOT GPS"], "time_source": "SYSTEM CLOCK-NOT GPS", "failed": []}


def test_gps_read_is_retried_per_the_retry_policy() -> None:
    read = Mock(side_effect=[OSError("ozotest-zz-1"), FIX])
    cfg = base_cfg(retry={"attempts": 2, "delay_seconds": 3}, message={"fields": ["time"], "alerts": "off"})
    with patch.object(app, "read_gpsd", read), patch.object(app.time, "sleep") as sleep:
        result = app.build_messages(cfg, DENVER)
    assert result["texts"] == ["2026-12-25 12:00 MST"]
    sleep.assert_called_once_with(3)


def test_no_location_means_every_dataset_failed(caplog: pytest.LogCaptureFixture) -> None:
    with patch.object(app, "read_gpsd", return_value={"class": "TPV", "mode": 2, "time": "2026-12-25T19:00:00Z"}):
        result = app.build_messages(base_cfg(location={}), DENVER)
    assert result["failed"] == ["alerts", "hourly"]
    assert result["texts"] == ["2026-12-25 12:00 MST | weather unavailable | GPS time"]
    assert "weather lookup failed: no location available" in caplog.text


def test_no_weather_needed_makes_no_request(nws: NwsRouter) -> None:
    cfg = base_cfg(message={"fields": ["time", "moon"], "alerts": "off"})
    with patch.object(app, "read_gpsd", return_value=FIX):
        result = app.build_messages(cfg, DENVER)
    assert nws.calls == []
    assert result["texts"] == ["2026-12-25 12:00 MST | moon Full 97%"]


def test_message_byte_limit_comes_from_the_meshtastic_section(nws: NwsRouter) -> None:
    cfg = base_cfg(meshtastic={"max_message_bytes": 20})
    with patch.object(app, "read_gpsd", return_value=FIX):
        result = app.build_messages(cfg, DENVER)
    assert result["texts"] == ["2026-12-25 12:00 MST", "ALERT: Winter Storm "]


# State file and the duplicate guard
def test_state_path_prefers_the_configured_file(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("STATE_DIRECTORY", "/ozotest-zz/state")
    assert app.state_path({"state_file": "/ozotest-zz/mine.json"}) == "/ozotest-zz/mine.json"


def test_state_path_uses_the_first_systemd_state_directory(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("STATE_DIRECTORY", "/ozotest-zz/a:/ozotest-zz/b")
    result = app.state_path({})
    assert result is not None
    assert Path(result) == Path("/ozotest-zz/a/last_sent.json")


def test_state_path_none_without_systemd(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("STATE_DIRECTORY", raising=False)
    assert app.state_path({}) is None
    assert app.seconds_since_last_send({}) is None
    app.record_send({})  # nothing to write, and no error


def test_record_then_read_round_trip(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cfg = {"state_file": str(tmp_path / "ozotest-zz-last_sent.json")}
    monkeypatch.setattr(app.time, "time", lambda: 1_000_000.0)
    app.record_send(cfg)
    assert json.loads((tmp_path / "ozotest-zz-last_sent.json").read_text(encoding="utf-8")) == {
        "last_sent": 1_000_000.0
    }
    monkeypatch.setattr(app.time, "time", lambda: 1_000_042.5)
    assert app.seconds_since_last_send(cfg) == 42.5


@pytest.mark.parametrize(
    "content", ["", "not json", "[]", '{"other": 1}', '{"last_sent": "soon"}', '{"last_sent": null}']
)
def test_unreadable_state_means_unknown(tmp_path: Path, content: str) -> None:
    path = tmp_path / "ozotest-zz-last_sent.json"
    path.write_text(content, encoding="utf-8")
    assert app.seconds_since_last_send({"state_file": str(path)}) is None


def test_missing_state_file_means_unknown(tmp_path: Path) -> None:
    assert app.seconds_since_last_send({"state_file": str(tmp_path / "ozotest-zz-missing.json")}) is None


def test_record_send_failure_is_logged_not_raised(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    path = tmp_path / "ozotest-zz-no-such-dir" / "last_sent.json"
    app.record_send({"state_file": str(path)})
    assert f"could not write state file {path}" in caplog.text


# broadcast_once
@pytest.fixture
def state(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """A state file last written at t=10,000 s; the clock reads 10,100 s unless the test changes it."""
    path = tmp_path / "ozotest-zz-last_sent.json"
    path.write_text(json.dumps({"last_sent": 10_000.0}), encoding="utf-8")
    clock = {"now": 10_100.0}
    monkeypatch.setattr(app.time, "time", lambda: clock["now"])
    return {"path": path, "clock": clock, "cfg": base_cfg(state_file=str(path))}


def summaries(caplog: pytest.LogCaptureFixture) -> list[str]:
    """The broadcast summary lines logged so far."""
    return [r.getMessage() for r in caplog.records if r.getMessage().startswith("broadcast summary:")]


def built(texts: list[str], failed: list[str] | None = None, source: str = "GPS time") -> dict[str, Any]:
    """A build_messages result."""
    return {"texts": texts, "time_source": source, "failed": failed or []}


def test_service_skips_within_the_minimum_interval(state: dict[str, Any], caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    with patch.object(app, "build_messages") as build, patch.object(app, "send_messages") as send:
        app.broadcast_once(state["cfg"], DENVER, service=True)
    build.assert_not_called()
    send.assert_not_called()
    assert summaries(caplog) == ["broadcast summary: status=skipped reason=duplicate-guard last_sent_s_ago=100"]


@pytest.mark.parametrize(
    ("now", "min_gap", "skipped"),
    [
        (10_299.0, None, True),  # default 300 s
        (10_300.0, None, False),  # the gap is exclusive
        (10_000.0, None, True),  # sent this very second
        (9_000.0, None, False),  # clock went backwards: don't trust the file
        (10_059.0, 60, True),
        (10_060.0, 60, False),
        (10_001.0, 0, False),  # 0 turns the guard off
    ],
)
def test_minimum_interval_boundaries(state: dict[str, Any], now: float, min_gap: int | None, skipped: bool) -> None:
    state["clock"]["now"] = now
    if min_gap is not None:
        state["cfg"]["schedule"]["min_interval_seconds"] = min_gap
    with (
        patch.object(app, "build_messages", return_value=built(["ozotest-zz"])) as build,
        patch.object(app, "send_messages"),
    ):
        app.broadcast_once(state["cfg"], DENVER, service=True)
    assert build.called is not skipped


def test_once_ignores_the_guard_and_does_not_record(state: dict[str, Any]) -> None:
    with (
        patch.object(app, "build_messages", return_value=built(["ozotest-zz"])),
        patch.object(app, "send_messages") as send,
    ):
        app.broadcast_once(state["cfg"], DENVER)
    send.assert_called_once()
    assert json.loads(state["path"].read_text(encoding="utf-8")) == {"last_sent": 10_000.0}


def test_service_records_a_successful_send(state: dict[str, Any], caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    state["clock"]["now"] = 20_000.0
    nxt = datetime(2026, 12, 25, 20, 0, tzinfo=UTC)
    with (
        patch.object(app, "build_messages", return_value=built(["ozotest-zz-main", "ALERT: é"])) as build,
        patch.object(app, "send_messages") as send,
    ):
        app.broadcast_once(state["cfg"], DENVER, next_time=nxt, service=True)
    build.assert_called_once_with(state["cfg"], DENVER, nxt)
    send.assert_called_once_with({}, ["ozotest-zz-main", "ALERT: é"], 1, 0.0)
    assert json.loads(state["path"].read_text(encoding="utf-8")) == {"last_sent": 20_000.0}
    assert summaries(caplog) == ["broadcast summary: status=ok messages=2 bytes=15/9 time_source=GPS time failed=-"]


def test_partial_summary_names_the_failed_datasets(state: dict[str, Any], caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    result = built(["ozotest-zz"], failed=["hourly", "obs"], source="SYSTEM CLOCK-NOT GPS")
    with patch.object(app, "build_messages", return_value=result), patch.object(app, "send_messages"):
        app.broadcast_once(state["cfg"], DENVER)
    assert summaries(caplog) == [
        "broadcast summary: status=partial messages=1 bytes=10 time_source=SYSTEM CLOCK-NOT GPS failed=hourly,obs"
    ]


def test_nothing_to_send_is_skipped(state: dict[str, Any], caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    with (
        patch.object(app, "build_messages", return_value=built([], failed=["alerts"])),
        patch.object(app, "send_messages") as send,
    ):
        app.broadcast_once(state["cfg"], DENVER)
    send.assert_not_called()
    assert summaries(caplog) == ["broadcast summary: status=skipped reason=nothing-to-send failed=alerts"]


def test_send_failure_propagates_and_is_not_recorded(state: dict[str, Any], caplog: pytest.LogCaptureFixture) -> None:
    state["clock"]["now"] = 20_000.0
    with (
        patch.object(app, "build_messages", return_value=built(["ozotest-zz"])),
        patch.object(app, "send_messages", side_effect=RuntimeError("ozotest-zz-radio")),
        pytest.raises(RuntimeError, match="ozotest-zz-radio"),
    ):
        app.broadcast_once(state["cfg"], DENVER, service=True)
    assert json.loads(state["path"].read_text(encoding="utf-8")) == {"last_sent": 10_000.0}
    assert summaries(caplog) == []


def test_send_uses_the_retry_policy_and_meshtastic_section(state: dict[str, Any]) -> None:
    cfg = state["cfg"] | {"retry": {"attempts": 4, "delay_seconds": 2.5}, "meshtastic": {"channel_index": 3}}
    with (
        patch.object(app, "build_messages", return_value=built(["ozotest-zz"])),
        patch.object(app, "send_messages") as send,
    ):
        app.broadcast_once(cfg, DENVER)
    send.assert_called_once_with({"channel_index": 3}, ["ozotest-zz"], 4, 2.5)


def test_summary_shows_empty_values_as_dashes(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    app.summary("ok", a=None, b="", c=[], d=0, e="x")
    assert summaries(caplog) == ["broadcast summary: status=ok a=- b=- c=- d=0 e=x"]


def test_a_malformed_forecast_period_still_sends_the_time_and_the_alert(nws: NwsRouter) -> None:
    # One missing key in the NWS hourly forecast must not stop the broadcast or the separate alert message
    hourly = load_fixture("forecast_hourly.json")
    for period in hourly["properties"]["periods"]:
        del period["windDirection"]
    nws.overrides[f"{GRID}/forecast/hourly"] = hourly
    with patch.object(app, "read_gpsd", return_value=FIX):
        result = app.build_messages(base_cfg(), DENVER)
    assert result["texts"] == [
        "2026-12-25 12:00 MST | GPS time",
        "ALERT: Winter Storm Warning, Wind Advisory, Special Weather Statement",
    ]


def test_a_malformed_field_keeps_status_ok_and_logs_a_warning(nws: NwsRouter, caplog: pytest.LogCaptureFixture) -> None:
    # D8.7: a field dropped for malformed NWS data is a WARNING; the summary stays status=ok (no new status value),
    # so log parsers keep working
    caplog.set_level(logging.INFO)
    hourly = load_fixture("forecast_hourly.json")
    for period in hourly["properties"]["periods"]:
        del period["windDirection"]
    nws.overrides[f"{GRID}/forecast/hourly"] = hourly
    with patch.object(app, "read_gpsd", return_value=FIX), patch.object(app, "send_messages") as send:
        app.broadcast_once(base_cfg(), DENVER)
    send.assert_called_once_with(
        {},
        ["2026-12-25 12:00 MST | GPS time", "ALERT: Winter Storm Warning, Wind Advisory, Special Weather Statement"],
        1,
        0.0,
    )
    lines = summaries(caplog)
    assert len(lines) == 1
    assert lines[0].startswith("broadcast summary: status=ok ")
    assert " failed=-" in lines[0]
    assert lines[0] == "broadcast summary: status=ok messages=2 bytes=31/69 time_source=GPS time failed=-"
    warnings = [(r.levelname, r.getMessage()) for r in caplog.records if r.levelno == logging.WARNING]
    assert warnings == [("WARNING", "message field conditions omitted: KeyError: 'windDirection'")]
