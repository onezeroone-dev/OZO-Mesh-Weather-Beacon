# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Andy Lievertz
# This program is free software: you can redistribute it and/or modify it under the terms of the
# GNU General Public License as published by the Free Software Foundation, version 3.
# This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without
# even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details. You should have received a copy of the GNU General Public
# License along with this program. If not, see <https://www.gnu.org/licenses/>.
"""Command-line modes: argument handling in main, --check, --dry-run, --once and the service loop."""

import json
import logging
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from unittest.mock import Mock, patch
from zoneinfo import ZoneInfo

import pytest

import ozo_meshtastic_tw as app

DENVER = ZoneInfo("America/Denver")


@pytest.fixture
def config_file(tmp_path: Path, example_config: dict[str, Any]) -> Path:
    """The example configuration in Denver, written to a test-only file."""
    example_config["time_zone"] = "America/Denver"
    path = tmp_path / "ozotest-zz-config.json"
    path.write_text(json.dumps(example_config), encoding="utf-8")
    return path


def tty(monkeypatch: pytest.MonkeyPatch, stdin: bool, stdout: bool) -> None:
    """Makes stdin and stdout report whether they're terminals."""
    monkeypatch.setattr(app.sys.stdin, "isatty", lambda: stdin)
    monkeypatch.setattr(app.sys.stdout, "isatty", lambda: stdout)


# main: argument handling
@pytest.mark.parametrize(("stdin", "stdout"), [(False, False), (True, False), (False, True)])
def test_dry_run_without_a_terminal_is_refused(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], config_file: Path, stdin: bool, stdout: bool
) -> None:
    tty(monkeypatch, stdin, stdout)
    with patch.object(app, "dry_run") as dry_run, pytest.raises(SystemExit) as info:
        app.main(["--config", str(config_file), "--dry-run"])
    assert info.value.code == 2
    assert "--dry-run runs only from an interactive terminal" in capsys.readouterr().err
    dry_run.assert_not_called()


@pytest.mark.parametrize("code", [0, 1])
def test_dry_run_from_a_terminal_returns_its_exit_code(
    monkeypatch: pytest.MonkeyPatch, config_file: Path, code: int
) -> None:
    tty(monkeypatch, True, True)
    with patch.object(app, "dry_run", return_value=code) as dry_run:
        assert app.main(["--config", str(config_file), "--dry-run"]) == code
    cfg, tz = dry_run.call_args.args
    assert cfg["time_zone"] == "America/Denver"
    assert tz == DENVER


@pytest.mark.parametrize(("failures", "code"), [(0, 0), (1, 1), (3, 1)])
def test_check_exit_code(config_file: Path, failures: int, code: int) -> None:
    with patch.object(app, "check", return_value=failures):
        assert app.main(["--config", str(config_file), "--check"]) == code


def test_once_broadcasts_once_and_exits_zero(config_file: Path) -> None:
    with patch.object(app, "broadcast_once") as broadcast:
        assert app.main(["--config", str(config_file), "--once"]) == 0
    broadcast.assert_called_once()
    assert broadcast.call_args.args[1] == DENVER
    # --once is not the service: no duplicate guard, no next broadcast
    assert broadcast.call_args.kwargs == {}


def test_once_failure_propagates_for_a_nonzero_exit(config_file: Path) -> None:
    with (
        patch.object(app, "broadcast_once", side_effect=RuntimeError("ozotest-zz-radio")),
        pytest.raises(RuntimeError, match="ozotest-zz-radio"),
    ):
        app.main(["--config", str(config_file), "--once"])


@pytest.mark.parametrize("pair", [["--once", "--check"], ["--once", "--dry-run"], ["--check", "--dry-run"]])
def test_modes_are_mutually_exclusive(config_file: Path, pair: list[str]) -> None:
    with pytest.raises(SystemExit) as info:
        app.main(["--config", str(config_file), *pair])
    assert info.value.code == 2


def test_time_zone_defaults_to_utc(tmp_path: Path) -> None:
    path = tmp_path / "ozotest-zz-config.json"
    path.write_text(json.dumps({"schedule": {"interval_minutes": 60}}), encoding="utf-8")
    with patch.object(app, "broadcast_once") as broadcast:
        app.main(["--config", str(path), "--once"])
    assert broadcast.call_args.args[1] == ZoneInfo("UTC")


@pytest.mark.parametrize("mode", [[], ["--once"], ["--check"]])
def test_unknown_time_zone_fails_at_startup_before_any_work(
    config_file: Path, example_config: dict[str, Any], mode: list[str]
) -> None:
    # load_config refuses the zone (D8.14) with a config error, before the first broadcast or loop pass
    example_config["time_zone"] = "Ozotest/Zz_Nowhere"
    config_file.write_text(json.dumps(example_config), encoding="utf-8")
    with (
        patch.object(app, "next_run") as next_run,
        patch.object(app, "broadcast_once") as broadcast,
        patch.object(app, "check") as check,
        pytest.raises(ValueError, match=r"^time_zone 'Ozotest/Zz_Nowhere' must be an IANA time zone name"),
    ):
        app.main(["--config", str(config_file), *mode])
    next_run.assert_not_called()
    broadcast.assert_not_called()
    check.assert_not_called()


class StopLoop(Exception):
    """Raised by a patched next_run to end the otherwise endless service loop."""


def test_service_loop_logs_a_failed_summary_and_carries_on(config_file: Path, caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    past = datetime(2026, 1, 1, tzinfo=UTC)  # already due, so the loop doesn't sleep
    following = datetime(2026, 1, 1, 1, tzinfo=UTC)
    # The clock is fixed half a minute after the first target; with the real clock, a machine whose date is before
    # 2026 would wait in the loop for ever, because sleep is patched
    fake_datetime = Mock(wraps=datetime)
    fake_datetime.now.side_effect = lambda tz=None: datetime(2026, 1, 1, 0, 0, 30, tzinfo=tz)
    with (
        patch.object(app, "datetime", fake_datetime),
        patch.object(app, "next_run", side_effect=[past, following, StopLoop()]) as next_run,
        patch.object(app, "broadcast_once", side_effect=RuntimeError("ozotest-zz-radio")) as broadcast,
        patch.object(app.time, "sleep") as sleep,
        pytest.raises(StopLoop),
    ):
        app.main(["--config", str(config_file)])
    sleep.assert_not_called()
    # The next broadcast is computed from the target, and the service flag turns on the duplicate guard
    assert next_run.call_args_list[1].args[1] == past
    assert broadcast.call_args.args[2] == following
    assert broadcast.call_args.kwargs == {"service": True}
    assert "broadcast failed: ozotest-zz-radio" in caplog.text
    assert "broadcast summary: status=failed error=RuntimeError: ozotest-zz-radio" in caplog.text


def test_service_loop_sleeps_in_steps_of_at_most_30_seconds(config_file: Path) -> None:
    target = datetime(2026, 12, 25, 19, 1, 15, tzinfo=UTC)
    clock = iter(
        [
            datetime(2026, 12, 25, 19, 0, 0, tzinfo=UTC),  # "now" for next_run
            datetime(2026, 12, 25, 19, 0, 0, tzinfo=UTC),  # 75 s left
            datetime(2026, 12, 25, 19, 0, 30, tzinfo=UTC),  # 45 s left
            datetime(2026, 12, 25, 19, 1, 0, tzinfo=UTC),  # 15 s left
            datetime(2026, 12, 25, 19, 1, 15, tzinfo=UTC),  # due
            datetime(2026, 12, 25, 19, 1, 16, tzinfo=UTC),  # "now" for the next round, which StopLoop ends
        ]
    )
    fake_datetime = Mock(wraps=datetime)
    fake_datetime.now.side_effect = lambda tz=None: next(clock)
    with (
        patch.object(app, "datetime", fake_datetime),
        patch.object(app, "next_run", side_effect=[target, target, StopLoop()]),
        patch.object(app, "broadcast_once"),
        patch.object(app.time, "sleep") as sleep,
        pytest.raises(StopLoop),
    ):
        app.main(["--config", str(config_file)])
    assert [c.args[0] for c in sleep.call_args_list] == [30, 30, 15.0]


# check
def run_check(cfg: dict[str, Any], weather: dict[str, Any], failures: int = 0, fix: Any = None) -> tuple[int, Mock]:
    """Runs check with run_checks, get_weather and read_gpsd patched; returns the result and the get_weather mock."""
    with (
        patch("check_radios.run_checks", return_value=failures),
        patch.object(app, "get_weather", return_value=weather) as get_weather,
        patch.object(app, "read_gpsd", return_value=fix or {}) as read_gpsd,
    ):
        result = app.check(cfg, DENVER)
    if fix is None:
        read_gpsd.assert_not_called()
    return result, get_weather


def test_check_all_good(example_config: dict[str, Any], capsys: pytest.CaptureFixture[str]) -> None:
    result, get_weather = run_check(example_config, {"failed": []})
    assert result == 0
    out = capsys.readouterr().out.splitlines()
    assert out == [
        "OK   config: loaded; time zone America/Denver; schedule every 60 min from 06:00 to 22:00",
        "OK   NOAA: all lookups succeeded for 39.7392,-104.9903",
    ]
    args = get_weather.call_args.args
    assert args[:4] == (39.7392, -104.9903, example_config["noaa"], {"alerts", "hourly", "daily", "obs"})
    assert args[5] == (1, 0)  # no retries in a health check


@pytest.mark.parametrize(
    ("schedule", "text"),
    [
        ({"times": ["07:00", "19:00"]}, "schedule times 07:00,19:00"),
        ({"interval_minutes": 30}, "schedule every 30 min"),
    ],
)
def test_check_describes_the_schedule(schedule: dict[str, Any], text: str, capsys: pytest.CaptureFixture[str]) -> None:
    run_check({"schedule": schedule, "location": {"latitude": 1.0, "longitude": 2.0}}, {"failed": []})
    assert capsys.readouterr().out.splitlines()[0] == f"OK   config: loaded; time zone America/Denver; {text}"


def test_check_partial_noaa_is_a_warning_not_a_failure(
    example_config: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    result, _ = run_check(example_config, {"failed": ["obs", "alerts"]})
    assert result == 0
    assert capsys.readouterr().err == "WARN NOAA: reachable, but these lookups failed: obs, alerts\n"


def test_check_every_lookup_failed_is_a_failure(
    example_config: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    result, _ = run_check(example_config, {"failed": ["alerts", "daily", "hourly", "obs"]}, failures=1)
    assert result == 2  # one radio failure plus NOAA
    assert capsys.readouterr().err.startswith("FAIL NOAA: every NWS lookup failed;")


def test_check_uses_the_gps_position_without_a_configured_location(capsys: pytest.CaptureFixture[str]) -> None:
    cfg = {"schedule": {"interval_minutes": 60}}
    result, get_weather = run_check(cfg, {"failed": []}, fix={"lat": 40.0, "lon": -105.25})
    assert result == 0
    assert get_weather.call_args.args[:2] == (40.0, -105.25)
    assert "OK   NOAA: all lookups succeeded for 40.0000,-105.2500" in capsys.readouterr().out


def test_check_without_any_location_fails_noaa(capsys: pytest.CaptureFixture[str]) -> None:
    cfg = {"schedule": {"interval_minutes": 60}}
    result, get_weather = run_check(cfg, {"failed": []}, fix={"class": "TPV"})
    assert result == 1
    get_weather.assert_not_called()
    assert (
        "FAIL NOAA: no location: set location.latitude/longitude or get a GPS position fix" in capsys.readouterr().err
    )


# dry_run
@pytest.fixture
def dry_run_clock() -> Iterator[Mock]:
    """Fixes the program's clock, so no dry_run test depends on the day it runs; yields the mock of datetime.now."""
    fake_datetime = Mock(wraps=datetime)
    fake_datetime.now.side_effect = lambda tz=None: datetime(2026, 12, 25, 19, 30, tzinfo=tz)
    with patch.object(app, "datetime", fake_datetime):
        yield fake_datetime.now


def test_dry_run_passes_the_next_broadcast_after_now(example_config: dict[str, Any], dry_run_clock: Mock) -> None:
    # The returned time isn't one the schedule would give, so it can only have come from next_run
    following = datetime(2026, 12, 26, 3, 17, tzinfo=UTC)
    built = {"texts": ["ozotest-zz"], "time_source": "GPS time", "failed": []}
    with (
        patch.object(app, "next_run", return_value=following) as next_run,
        patch.object(app, "build_messages", return_value=built) as build,
    ):
        assert app.dry_run(example_config, DENVER) == 0
    # The clock was read once, in UTC
    dry_run_clock.assert_called_once_with(UTC)
    next_run.assert_called_once_with(example_config["schedule"], datetime(2026, 12, 25, 19, 30, tzinfo=UTC), DENVER)
    build.assert_called_once_with(example_config, DENVER, following, allow_clock_fallback=True)


@pytest.mark.usefixtures("dry_run_clock")
def test_dry_run_prints_each_message_with_its_size(
    example_config: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    built = {"texts": ["ozotest-zz-main", "ALERT: Wind Advisory é"], "time_source": "GPS time", "failed": []}
    with patch.object(app, "build_messages", return_value=built) as build:
        assert app.dry_run(example_config, DENVER) == 0
    assert build.call_args.kwargs == {"allow_clock_fallback": True}
    assert capsys.readouterr().out.splitlines() == [
        "DRY RUN - nothing is transmitted",
        "--- message 1 of 2 (15/200 bytes) ---",
        "ozotest-zz-main",
        "--- message 2 of 2 (23/200 bytes) ---",
        "ALERT: Wind Advisory é",
    ]


@pytest.mark.usefixtures("dry_run_clock")
def test_dry_run_warns_about_the_clock_and_failed_lookups(
    example_config: dict[str, Any], capsys: pytest.CaptureFixture[str]
) -> None:
    built = {"texts": [], "time_source": "SYSTEM CLOCK-NOT GPS", "failed": ["hourly", "obs"]}
    with patch.object(app, "build_messages", return_value=built):
        assert app.dry_run(example_config, DENVER) == 1
    assert capsys.readouterr().out.splitlines() == [
        "*** WARNING: GPS unavailable - time below is the SYSTEM CLOCK, not GPS ***",
        "DRY RUN - nothing is transmitted",
        "(NWS lookups that failed: hourly, obs)",
        "(nothing to broadcast)",
    ]


@pytest.mark.usefixtures("dry_run_clock")
def test_dry_run_never_opens_the_radio(example_config: dict[str, Any]) -> None:
    built = {"texts": ["ozotest-zz"], "time_source": "GPS time", "failed": []}
    with (
        patch.object(app, "build_messages", return_value=built),
        patch.object(app, "open_interface") as open_interface,
    ):
        app.dry_run(example_config, DENVER)
    open_interface.assert_not_called()
