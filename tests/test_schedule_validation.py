# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Andy Lievertz
# This program is free software: you can redistribute it and/or modify it under the terms of the
# GNU General Public License as published by the Free Software Foundation, version 3.
# This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without
# even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details. You should have received a copy of the GNU General Public
# License along with this program. If not, see <https://www.gnu.org/licenses/>.
"""Schedule validation in load_config, and next_run on every schedule load_config accepts."""

import json
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

import ozo_meshtastic_tw as app

NOW = datetime(2026, 12, 25, 12, 0, tzinfo=UTC)
DENVER = ZoneInfo("America/Denver")


def write_config(tmp_path: Path, schedule: object) -> Path:
    """Writes a minimal config file with the given schedule section and returns its path."""
    path = tmp_path / "ozotest-zz-config.json"
    path.write_text(json.dumps({"schedule": schedule}), encoding="utf-8")
    return path


# Formats next_run has always parsed (int() on each side of the colon, then datetime.replace), so they must
# keep loading.
@pytest.mark.parametrize("entry", ["07:00", "7:00", "00:00", "23:59", "7:5", " 7:00", "+7:00", "07:00 "])
def test_times_accepts_previously_working_entries(tmp_path: Path, entry: str) -> None:
    cfg = app.load_config(write_config(tmp_path, {"times": [entry]}))
    # next_run must not raise for anything load_config accepted
    assert app.next_run(cfg["schedule"], NOW, DENVER) > NOW


@pytest.mark.parametrize("entry", ["7:00am", "25:00", "12:60", "-1:00", "7", "7:00:00", "", "noon", 700, None])
def test_times_rejects_bad_entry_naming_it(tmp_path: Path, entry: object) -> None:
    path = write_config(tmp_path, {"times": ["06:00", entry]})
    with pytest.raises(ValueError, match=r"schedule\.times") as info:
        app.load_config(path)
    assert repr(entry) in str(info.value)


@pytest.mark.parametrize("times", ["07:00", {"at": "07:00"}, 7])
def test_times_must_be_a_list(tmp_path: Path, times: object) -> None:
    with pytest.raises(ValueError, match=r"schedule\.times must be a list"):
        app.load_config(write_config(tmp_path, {"times": times}))


# interval_minutes as a JSON string passed int() in load_config, then crashed next_run in the service loop
@pytest.mark.parametrize("window", [None, {"start": "06:00", "end": "22:00"}])
def test_string_interval_works_with_and_without_window(tmp_path: Path, window: object) -> None:
    schedule: dict[str, object] = {"interval_minutes": "60"}
    if window:
        schedule["broadcast_window"] = window
    cfg = app.load_config(write_config(tmp_path, schedule))
    assert app.next_run(cfg["schedule"], NOW, DENVER) > NOW


@pytest.mark.parametrize("interval", ["sixty", [60], {"m": 60}, 1e400])
def test_bad_interval_raises_value_error(tmp_path: Path, interval: object) -> None:
    with pytest.raises(ValueError, match=r"interval_minutes"):
        app.load_config(write_config(tmp_path, {"interval_minutes": interval}))


def test_window_that_is_not_an_object_raises_value_error(tmp_path: Path) -> None:
    path = write_config(tmp_path, {"interval_minutes": 60, "broadcast_window": "06:00-22:00"})
    with pytest.raises(ValueError, match=r"schedule\.broadcast_window"):
        app.load_config(path)


def test_main_exits_with_clear_error_before_service_loop(tmp_path: Path) -> None:
    path = write_config(tmp_path, {"times": ["7:00am"]})
    with pytest.raises(ValueError, match=r"'7:00am'"):
        app.main(["--config", str(path)])
