# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Andy Lievertz
# This program is free software: you can redistribute it and/or modify it under the terms of the
# GNU General Public License as published by the Free Software Foundation, version 3.
# This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without
# even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details. You should have received a copy of the GNU General Public
# License along with this program. If not, see <https://www.gnu.org/licenses/>.
"""load_config: the shipped example loads unchanged, and every ValueError branch names the bad setting."""

import copy
import json
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfoNotFoundError

import pytest

import ozo_meshtastic_tw as app
from conftest import EXAMPLE_CONFIG


def write(tmp_path: Path, cfg: dict[str, Any]) -> Path:
    """Writes cfg as JSON to a test-only file name and returns the path."""
    path = tmp_path / "ozotest-zz-config.json"
    path.write_text(json.dumps(cfg), encoding="utf-8")
    return path


def test_example_config_loads_unchanged(example_config: dict[str, Any]) -> None:
    # The file operators copy to config.json must load as-is and come back exactly as written
    assert app.load_config(EXAMPLE_CONFIG) == example_config


def test_example_config_values_operators_rely_on(example_config: dict[str, Any]) -> None:
    # The defaults the README documents; a changed default is an operator-visible change
    assert example_config["schedule"]["interval_minutes"] == 60
    assert example_config["schedule"]["broadcast_window"] == {"start": "06:00", "end": "22:00"}
    assert example_config["schedule"]["min_interval_seconds"] == 300
    assert example_config["message"]["alerts"] == "separate"
    assert example_config["message"]["fields"] == [
        "time",
        "time_sync",
        "conditions",
        "precip",
        "high_low",
        "observation",
        "outlook",
        "sun",
        "moon",
        "next_broadcast",
    ]
    assert example_config["meshtastic"]["max_message_bytes"] == 200


def test_minimal_config_loads(tmp_path: Path) -> None:
    cfg = {"schedule": {"interval_minutes": 1}}
    assert app.load_config(write(tmp_path, cfg)) == cfg


def test_accepts_a_path_string(tmp_path: Path) -> None:
    cfg = {"schedule": {"interval_minutes": 30}}
    assert app.load_config(str(write(tmp_path, cfg))) == cfg


def test_missing_file_raises_os_error(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        app.load_config(tmp_path / "ozotest-zz-missing.json")


def test_invalid_json_raises_value_error(tmp_path: Path) -> None:
    path = tmp_path / "ozotest-zz-config.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(json.JSONDecodeError):
        app.load_config(path)


@pytest.mark.parametrize("value", [True, {"start": "22:00", "end": "06:00"}, "22:00-06:00"])
def test_retired_quiet_hours_is_refused(tmp_path: Path, value: object) -> None:
    cfg = {"schedule": {"interval_minutes": 60}, "quiet_hours": value}
    with pytest.raises(ValueError, match=r"^quiet_hours has been replaced by schedule\.broadcast_window$"):
        app.load_config(write(tmp_path, cfg))


@pytest.mark.parametrize("value", [None, {}, "", False])
def test_empty_quiet_hours_is_ignored(tmp_path: Path, value: object) -> None:
    cfg = {"schedule": {"interval_minutes": 60}, "quiet_hours": value}
    assert app.load_config(write(tmp_path, cfg)) == cfg


# Each case: a change to a valid base config, and the start of the message load_config must raise
BASE: dict[str, Any] = {"schedule": {"interval_minutes": 60}}
BAD_SETTINGS: list[tuple[str, dict[str, Any], str]] = [
    ("no schedule", {"schedule": {}}, r"schedule needs a positive 'interval_minutes' or non-empty 'times'"),
    ("interval zero", {"schedule": {"interval_minutes": 0}}, r"schedule needs a positive"),
    ("interval negative", {"schedule": {"interval_minutes": -5}}, r"schedule needs a positive"),
    ("interval below one", {"schedule": {"interval_minutes": 0.5}}, r"schedule needs a positive"),
    ("empty times, no interval", {"schedule": {"times": []}}, r"schedule needs a positive"),
    (
        "window missing end",
        {"schedule": {"interval_minutes": 60, "broadcast_window": {"start": "06:00"}}},
        r"^schedule\.broadcast_window\.end must be HH:MM$",
    ),
    (
        "window missing start",
        {"schedule": {"interval_minutes": 60, "broadcast_window": {"end": "22:00"}}},
        r"^schedule\.broadcast_window\.start must be HH:MM$",
    ),
    (
        "window bad start",
        {"schedule": {"interval_minutes": 60, "broadcast_window": {"start": "6am", "end": "22:00"}}},
        r"^schedule\.broadcast_window\.start must be HH:MM$",
    ),
    (
        "window end out of range",
        {"schedule": {"interval_minutes": 60, "broadcast_window": {"start": "06:00", "end": "24:00"}}},
        r"^schedule\.broadcast_window\.end must be HH:MM$",
    ),
    (
        "window end a number",
        {"schedule": {"interval_minutes": 60, "broadcast_window": {"start": "06:00", "end": 2200}}},
        r"^schedule\.broadcast_window\.end must be HH:MM$",
    ),
    (
        "window of zero length",
        {"schedule": {"interval_minutes": 60, "broadcast_window": {"start": "06:00", "end": "6:00"}}},
        r"^schedule\.broadcast_window\.start and end must differ$",
    ),
    (
        "window without interval",
        {"schedule": {"broadcast_window": {"start": "06:00", "end": "22:00"}}},
        r"schedule needs a positive",
    ),
    (
        "unknown field",
        {"message": {"fields": ["time", "ozotest_zz_field"]}},
        r"unknown message field\(s\) \['ozotest_zz_field'\]",
    ),
    (
        "bad alert mode",
        {"message": {"alerts": "loud"}},
        r"message\.alerts must be one of \['separate', 'inline', 'off'\]",
    ),
    (
        "bad severity",
        {"message": {"alert_filter": {"min_severity": "severe"}}},
        r"message\.alert_filter\.min_severity must be one of \['Minor', 'Moderate', 'Severe', 'Extreme'\]",
    ),
    (
        "include not a list",
        {"message": {"alert_filter": {"include": "Tornado Warning"}}},
        r"^message\.alert_filter\.include must be a list of NWS event names$",
    ),
    (
        "exclude not a list",
        {"message": {"alert_filter": {"exclude": "Tornado Warning"}}},
        r"^message\.alert_filter\.exclude must be a list of NWS event names$",
    ),
    (
        "retry attempts zero",
        {"retry": {"attempts": 0}},
        r"^retry\.attempts must be >= 1 and retry\.delay_seconds >= 0$",
    ),
    ("retry delay negative", {"retry": {"delay_seconds": -1}}, r"^retry\.attempts must be >= 1"),
    ("retry attempts null", {"retry": {"attempts": None}}, r"^retry\.attempts must be >= 1"),
    ("retry attempts not a number", {"retry": {"attempts": "three"}}, r"^retry\.attempts must be >= 1"),
    ("retry attempts NaN", {"retry": {"attempts": float("nan")}}, r"^retry\.attempts must be >= 1"),
    ("retry attempts infinite", {"retry": {"attempts": float("inf")}}, r"^retry\.attempts must be >= 1"),
    ("retry delay null", {"retry": {"delay_seconds": None}}, r"^retry\.attempts must be >= 1"),
    ("retry delay NaN", {"retry": {"delay_seconds": float("nan")}}, r"^retry\.attempts must be >= 1"),
    ("retry delay infinite", {"retry": {"delay_seconds": float("inf")}}, r"^retry\.attempts must be >= 1"),
    ("retry delay -infinite", {"retry": {"delay_seconds": float("-inf")}}, r"^retry\.attempts must be >= 1"),
    ("retry delay not a number", {"retry": {"delay_seconds": "soon"}}, r"^retry\.attempts must be >= 1"),
    # D8.14: a zone ZoneInfo can't load is a config error naming the key and the value
    (
        "time zone unknown",
        {"time_zone": "Mars/Olympus_Mons"},
        r"^time_zone 'Mars/Olympus_Mons' must be an IANA time zone name \(e\.g\. America/Denver\)$",
    ),
    ("time zone wrong case", {"time_zone": "america/denver"}, r"^time_zone 'america/denver' must be an IANA"),
    ("time zone a directory", {"time_zone": "America"}, r"^time_zone 'America' must be an IANA"),
    ("time zone empty", {"time_zone": ""}, r"^time_zone '' must be an IANA"),
    ("time zone a path", {"time_zone": "../../etc/passwd"}, r"^time_zone '\.\./\.\./etc/passwd' must be an IANA"),
    ("time zone absolute path", {"time_zone": "/etc/localtime"}, r"^time_zone '/etc/localtime' must be an IANA"),
    ("time zone null", {"time_zone": None}, r"^time_zone None must be an IANA"),
    ("time zone a number", {"time_zone": -7}, r"^time_zone -7 must be an IANA"),
    ("time zone a list", {"time_zone": ["America/Denver"]}, r"^time_zone \['America/Denver'\] must be an IANA"),
    (
        "post-send delay negative",
        {"meshtastic": {"post_send_delay_seconds": -0.1}},
        r"^meshtastic\.post_send_delay_seconds must be a finite non-negative number$",
    ),
]


@pytest.mark.parametrize(("change", "pattern"), [case[1:] for case in BAD_SETTINGS], ids=[c[0] for c in BAD_SETTINGS])
def test_bad_setting_raises_value_error(tmp_path: Path, change: dict[str, Any], pattern: str) -> None:
    cfg = copy.deepcopy(BASE) | change
    with pytest.raises(ValueError, match=pattern):
        app.load_config(write(tmp_path, cfg))


def test_times_take_precedence_so_window_and_interval_are_not_checked(tmp_path: Path) -> None:
    # With fixed times, next_run never looks at the window or interval, so a bad one mustn't stop the service
    cfg = {"schedule": {"times": ["07:00"], "interval_minutes": 0, "broadcast_window": {"start": "x", "end": "x"}}}
    assert app.load_config(write(tmp_path, cfg)) == cfg


@pytest.mark.parametrize(
    "change",
    [
        {"message": {"alerts": "inline"}},
        {"message": {"alerts": "off"}},
        {"message": {"fields": []}},
        {"message": {"alert_filter": {"min_severity": "Extreme", "include": ["Tornado Warning"], "exclude": []}}},
        {"retry": {"attempts": 1, "delay_seconds": 0}},
        {"retry": {"attempts": "2", "delay_seconds": "1.5"}},  # numeric text has always been accepted
        {"meshtastic": {"post_send_delay_seconds": 0}},
        {"time_zone": "America/Denver"},
        {"time_zone": "UTC"},
        {"time_zone": "Etc/GMT+7"},
        {"schedule": {"interval_minutes": 15, "broadcast_window": {"start": "22:00", "end": "02:00"}}},
    ],
)
def test_valid_boundary_settings_load(tmp_path: Path, change: dict[str, Any]) -> None:
    cfg = copy.deepcopy(BASE) | change
    assert app.load_config(write(tmp_path, cfg)) == cfg


def test_parse_hhmm_returns_minutes_after_midnight() -> None:
    assert app._parse_hhmm("00:00") == 0
    assert app._parse_hhmm("07:05") == 425
    assert app._parse_hhmm("23:59") == 1439


@pytest.mark.parametrize("text", ["24:00", "12:60", "-1:30", "7", "7:00:00", "ab:cd"])
def test_parse_hhmm_rejects_out_of_range_or_malformed(text: str) -> None:
    with pytest.raises(ValueError, match=r"."):  # the message is the bad text or int()'s own
        app._parse_hhmm(text)


def test_bad_time_zone_chains_the_original_error(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match=r"^time_zone 'Mars/Olympus_Mons'") as info:
        app.load_config(write(tmp_path, copy.deepcopy(BASE) | {"time_zone": "Mars/Olympus_Mons"}))
    assert isinstance(info.value.__cause__, ZoneInfoNotFoundError)
