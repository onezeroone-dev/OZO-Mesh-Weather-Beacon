# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Andy Lievertz
# This program is free software: you can redistribute it and/or modify it under the terms of the
# GNU General Public License as published by the Free Software Foundation, version 3.
# This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without
# even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details. You should have received a copy of the GNU General Public
# License along with this program. If not, see <https://www.gnu.org/licenses/>.
"""Message building: every field renderer (compact and full), byte fitting, alerts and "weather unavailable"."""

from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

import pytest

import ozo_meshtastic_tw as app
from conftest import load_fixture

DENVER = ZoneInfo("America/Denver")
NOW = datetime(2026, 12, 25, 19, 0, tzinfo=UTC)  # 12:00 MST, Christmas Day
OBS_TIME = datetime(2026, 12, 25, 18, 52, tzinfo=UTC)


def obs(**changes: Any) -> dict[str, Any]:
    """A summarized observation (the shape _summarize_observation returns)."""
    base: dict[str, Any] = {
        "temp_c": -1.1,
        "humidity": 61.3,
        "gust_kmh": 40,
        "pressure_hpa": 1018.0,
        "trend": "rising",
        "time": OBS_TIME,
    }
    return base | changes


def weather(**changes: Any) -> dict[str, Any]:
    """A full weather dictionary built from the fixtures."""
    base: dict[str, Any] = {
        "failed": [],
        "hourly": load_fixture("forecast_hourly.json")["properties"]["periods"],
        "daily": load_fixture("forecast.json")["properties"]["periods"],
        "obs": obs(),
        "alerts": ["Winter Storm Warning", "Wind Advisory"],
    }
    return base | changes


def ctx(compact: bool, **changes: Any) -> dict[str, Any]:
    """A renderer context like build_message makes, in Denver with the example location."""
    base: dict[str, Any] = {
        "now": NOW,
        "tz": DENVER,
        "weather": weather(),
        "compact": compact,
        "lat": 39.7392,
        "lon": -104.9903,
        "next_time": datetime(2026, 12, 25, 20, 0, tzinfo=UTC),
        "time_source": "GPS time",
        "max_obs_age": 120,
    }
    return base | changes


# One row per renderer: field name, compact text, full text (with the fixture weather at NOW)
RENDERED = [
    ("time", "2026-12-25 12:00 MST", "2026-12-25 12:00 MST"),
    ("time_sync", "GPS time", "GPS time"),
    # The first hourly period ended at 12:00 MST, exactly NOW, so it's skipped as stale
    ("conditions", "Pt Cldy 34F wind NW 10mph", "Partly Cloudy, 34F, wind 10 mph NW"),
    ("precip", "PoP 20%", "20% chance of precipitation"),
    ("high_low", "H41/L20", "high 41F, low 20F"),
    # -1.1 C = 30.02 F; 40 km/h = 24.85 mph; 1018 hPa
    ("observation", "obs 30F RH61% G25 1018hPa rising", "observed: 30F, 61% humidity, gusts 25 mph, 1018hPa rising"),
    ("outlook", "Tonight: Slt Chc Snow Shwrs", "Tonight: Slight Chance Snow Showers"),
    # Denver on 2026-12-25; USNO publishes 07:19 and 16:41 (https://aa.usno.navy.mil/api/rstt/oneday?date=2026-12-25
    # &coords=39.7392,-104.9903&tz=-7&dst=true); the algorithm's own accuracy is checked in test_sun_moon.py
    ("sun", "sun 07:19-16:40", "sunrise 07:19, sunset 16:40"),
    # Full moon 2026-12-24 01:28 UT (USNO, https://aa.usno.navy.mil/api/moon/phases/date?date=2026-12-15&nump=3);
    # 1.7 days later is still inside the "Full" eighth of the mean cycle
    ("moon", "moon Full 97%", "moon: full moon (97% illuminated)"),
    ("next_broadcast", "next 13:00", "next broadcast 13:00"),
]


@pytest.mark.parametrize(("field", "compact_text", "full_text"), RENDERED, ids=[r[0] for r in RENDERED])
def test_renderer_compact_and_full(field: str, compact_text: str, full_text: str) -> None:
    renderer = app.FIELD_RENDERERS[field]
    assert renderer(ctx(True)) == compact_text
    assert renderer(ctx(False)) == full_text


def test_every_field_has_a_renderer() -> None:
    assert set(app.FIELD_RENDERERS) == {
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
    }
    assert list(app.FIELD_DATA) == list(app.FIELD_RENDERERS)


def test_time_sync_shows_the_clock_fallback() -> None:
    assert app._f_time_sync(ctx(True, time_source="SYSTEM CLOCK-NOT GPS")) == "SYSTEM CLOCK-NOT GPS"
    no_source = ctx(True)
    del no_source["time_source"]
    assert app._f_time_sync(no_source) == "GPS time"


def test_time_in_summer_shows_daylight_time() -> None:
    assert app._f_time(ctx(True, now=datetime(2026, 7, 4, 18, 5, tzinfo=UTC))) == "2026-07-04 12:05 MDT"


@pytest.mark.parametrize(
    ("field", "missing"),
    [
        ("conditions", {"hourly": None}),
        ("conditions", {"hourly": []}),
        ("precip", {"hourly": None}),
        ("high_low", {"daily": None}),
        ("observation", {"obs": None}),
        ("outlook", {"daily": None}),
    ],
)
def test_renderer_omits_field_without_data(field: str, missing: dict[str, Any]) -> None:
    for compact in (True, False):
        assert app.FIELD_RENDERERS[field](ctx(compact, weather=weather(**missing))) is None


def test_conditions_skips_every_stale_hourly_period() -> None:
    later = datetime(2026, 12, 25, 20, 0, tzinfo=UTC)  # 13:00 MST: both fixture periods have ended
    assert app._f_conditions(ctx(True, now=later)) is None


def test_precip_zero_percent_is_shown_not_dropped() -> None:
    hourly = [
        load_fixture("forecast_hourly.json")["properties"]["periods"][1] | {"probabilityOfPrecipitation": {"value": 0}}
    ]
    assert app._f_precip(ctx(True, weather=weather(hourly=hourly))) == "PoP 0%"


def test_precip_unknown_chance_is_omitted() -> None:
    hourly = [load_fixture("forecast_hourly.json")["properties"]["periods"][1] | {"probabilityOfPrecipitation": None}]
    assert app._f_precip(ctx(False, weather=weather(hourly=hourly))) is None


def test_high_low_with_only_a_night_period() -> None:
    daily = [load_fixture("forecast.json")["properties"]["periods"][1]]
    assert app._f_high_low(ctx(True, weather=weather(daily=daily))) == "L20"
    assert app._f_high_low(ctx(False, weather=weather(daily=daily))) == "low 20F"


def test_outlook_needs_two_periods() -> None:
    daily = [load_fixture("forecast.json")["properties"]["periods"][0]]
    assert app._f_outlook(ctx(True, weather=weather(daily=daily))) is None


def test_observation_without_optional_readings() -> None:
    bare = obs(humidity=None, gust_kmh=None, pressure_hpa=None, trend=None, temp_c=0)
    assert app._f_observation(ctx(True, weather=weather(obs=bare))) == "obs 32F"
    assert app._f_observation(ctx(False, weather=weather(obs=bare))) == "observed: 32F"


def test_observation_zero_readings_are_shown() -> None:
    zero = obs(humidity=0, gust_kmh=0, trend=None)
    assert app._f_observation(ctx(True, weather=weather(obs=zero))) == "obs 30F RH0% G0 1018hPa"


def test_observation_trend_needs_pressure() -> None:
    assert app._f_observation(ctx(True, weather=weather(obs=obs(pressure_hpa=None)))) == "obs 30F RH61% G25"


def test_stale_observation_is_omitted_and_logged(caplog: pytest.LogCaptureFixture) -> None:
    # 121 minutes old against a 120-minute limit
    old = obs(time=datetime(2026, 12, 25, 16, 59, tzinfo=UTC))
    assert app._f_observation(ctx(True, weather=weather(obs=old))) is None
    assert "observation is 121 min old (limit 120); omitting it" in caplog.text


def test_observation_exactly_at_the_age_limit_is_kept() -> None:
    edge = obs(time=datetime(2026, 12, 25, 17, 0, tzinfo=UTC))  # exactly 120 minutes
    assert app._f_observation(ctx(True, weather=weather(obs=edge))) == "obs 30F RH61% G25 1018hPa rising"


def test_observation_age_limit_zero_disables_the_check() -> None:
    ancient = obs(time=datetime(2026, 12, 20, 0, 0, tzinfo=UTC))
    assert app._f_observation(ctx(True, max_obs_age=0, weather=weather(obs=ancient))) is not None


def test_sun_without_location_is_omitted() -> None:
    assert app._f_sun(ctx(True, lat=None)) is None
    assert app._f_sun(ctx(True, lon=None)) is None


@pytest.mark.parametrize(
    ("when", "expected"), [((2026, 6, 21), "sun up all day"), ((2026, 12, 21), "sun down all day")]
)
def test_sun_polar_day_and_night(when: tuple[int, int, int], expected: str) -> None:
    # Tromso, Norway (69.65 N): midnight sun in June, polar night in December
    c = ctx(True, now=datetime(*when, 12, 0, tzinfo=UTC), lat=69.65, lon=18.96, tz=ZoneInfo("Europe/Oslo"))
    assert app._f_sun(c) == expected
    assert app._f_sun(c | {"compact": False}) == expected


def test_next_broadcast_on_another_day_shows_the_date() -> None:
    tomorrow = datetime(2026, 12, 26, 14, 0, tzinfo=UTC)  # 07:00 MST on the 26th
    assert app._f_next_broadcast(ctx(True, next_time=tomorrow)) == "next 12-26 07:00"
    assert app._f_next_broadcast(ctx(False, next_time=tomorrow)) == "next broadcast 12-26 07:00"


def test_next_broadcast_unknown_is_omitted() -> None:
    assert app._f_next_broadcast(ctx(True, next_time=None)) is None


def test_next_broadcast_uses_the_local_date_not_utc() -> None:
    # 23:30 MST on the 25th is already the 26th in UTC; it's still "today" locally
    late_now = datetime(2026, 12, 26, 5, 0, tzinfo=UTC)  # 22:00 MST on the 25th
    nxt = datetime(2026, 12, 26, 6, 30, tzinfo=UTC)  # 23:30 MST on the 25th
    assert app._f_next_broadcast(ctx(True, now=late_now, next_time=nxt)) == "next 23:30"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Thunderstorms Likely", "T-storms Lkly"),
        ("Chance Thunderstorm", "Chc T-storms"),
        ("Mostly Cloudy", "Mstly Cldy"),
        ("Scattered Showers", "Sct Shwrs"),
        ("Isolated Rain Showers", "Iso Rain Shwrs"),
        ("Slight Chance Snow", "Slt Chc Snow"),
        ("Partlyish Cloudyness", "Partlyish Cloudyness"),  # whole words only
    ],
)
def test_abbreviations_in_compact_mode(text: str, expected: str) -> None:
    assert app._abbr(text, True) == expected
    assert app._abbr(text, False) == text


# _fit and _truncate
def test_fit_keeps_parts_that_fit_exactly() -> None:
    assert app._fit(["aaa", "bbb"], 9) == "aaa | bbb"  # 9 bytes
    assert app._fit(["aaa", "bbb"], 8) == "aaa"


def test_fit_skips_a_part_that_is_too_long_but_keeps_later_ones() -> None:
    assert app._fit(["aaa", "b" * 20, "cc"], 10) == "aaa | cc"


def test_fit_counts_bytes_not_characters() -> None:
    # "é" is 2 bytes in UTF-8: "aaa | éé" is 10 bytes but 8 characters
    assert app._fit(["aaa", "éé"], 9) == "aaa"
    assert app._fit(["aaa", "éé"], 10) == "aaa | éé"


def test_fit_truncates_a_first_part_that_is_too_long_without_splitting_characters() -> None:
    assert app._fit(["é" * 10, "z"], 5) == "éé"  # 4 bytes: a third "é" would need bytes 5-6
    assert app._fit(["\U0001f327" * 3], 7) == "\U0001f327"  # 4-byte emoji, not a broken half


def test_fit_empty() -> None:
    assert app._fit([], 200) == ""


@pytest.mark.parametrize(("limit", "expected"), [(0, ""), (1, "a"), (2, "a"), (3, "aé"), (4, "aé"), (6, "aé€")])
def test_truncate_never_splits_a_multibyte_character(limit: int, expected: str) -> None:
    # "a" 1 byte, "é" 2 bytes, "€" 3 bytes
    result = app._truncate("aé€", limit)
    assert result == expected
    assert len(result.encode("utf-8")) <= limit


# Alerts
def test_alert_text_deduplicates_in_order() -> None:
    w = {"alerts": ["Winter Storm Warning", "Wind Advisory", "Winter Storm Warning"]}
    assert app._alert_text(w, True) == "ALERT: Winter Storm Warning, Wind Advisory"
    assert app._alert_text(w, False) == "Weather alert: Winter Storm Warning, Wind Advisory"


@pytest.mark.parametrize("w", [{}, {"alerts": []}, {"alerts": None}])
def test_no_alerts_gives_no_alert_message(w: dict[str, Any]) -> None:
    assert app._alert_text(w, True) is None
    assert app.build_alert_message(w, True) is None


def test_separate_alert_message_is_truncated_to_the_byte_limit() -> None:
    w = {"alerts": ["Winter Storm Warning", "Wind Advisory"]}
    assert app.build_alert_message(w, True, max_bytes=20) == "ALERT: Winter Storm "
    assert app.build_alert_message(w, False) == "Weather alert: Winter Storm Warning, Wind Advisory"


# build_message
def test_build_message_default_fields_compact() -> None:
    text = app.build_message(
        NOW, DENVER, weather(), {}, 400, 39.7392, -104.9903, datetime(2026, 12, 25, 20, 0, tzinfo=UTC)
    )
    assert text == (
        "2026-12-25 12:00 MST | GPS time | Pt Cldy 34F wind NW 10mph | PoP 20% | H41/L20"
        " | obs 30F RH61% G25 1018hPa rising | Tonight: Slt Chc Snow Shwrs | sun 07:19-16:40"
        " | moon Full 97% | next 13:00"
    )


def test_build_message_respects_field_order_and_selection() -> None:
    msg_cfg = {"fields": ["moon", "time"], "compact": False}
    assert (
        app.build_message(NOW, DENVER, weather(), msg_cfg) == "moon: full moon (97% illuminated) | 2026-12-25 12:00 MST"
    )


def test_build_message_skips_parts_that_overflow_but_keeps_later_ones_that_fit() -> None:
    nxt = datetime(2026, 12, 25, 20, 0, tzinfo=UTC)
    text = app.build_message(NOW, DENVER, weather(), {}, 160, 39.7392, -104.9903, nxt)
    # "sun 07:19-16:40" would overflow 160 bytes; the shorter moon field after it still fits, then next doesn't
    assert text == (
        "2026-12-25 12:00 MST | GPS time | Pt Cldy 34F wind NW 10mph | PoP 20% | H41/L20"
        " | obs 30F RH61% G25 1018hPa rising | Tonight: Slt Chc Snow Shwrs | moon Full 97%"
    )
    assert len(text.encode("utf-8")) == 160  # exactly at the limit: <= is inclusive


@pytest.mark.parametrize(("event_len", "keeps_alert"), [(170, True), (171, False)])
def test_build_message_default_limit_is_200_bytes(event_len: int, keeps_alert: bool) -> None:
    # "2026-12-25 12:00 MST" (20) + " | " (3) + "ALERT: " (7) + the event: 200 bytes at 170, 201 at 171
    event = "E" * event_len
    msg_cfg = {"fields": ["time"], "alerts": "inline"}
    text = app.build_message(NOW, DENVER, weather(alerts=[event]), msg_cfg)
    full = f"2026-12-25 12:00 MST | ALERT: {event}"
    if keeps_alert:
        assert len(full.encode("utf-8")) == 200
        assert text == full
    else:
        assert len(full.encode("utf-8")) == 201
        assert text == "2026-12-25 12:00 MST"


@pytest.mark.parametrize(("event_len", "expected_len"), [(193, 200), (194, 200)])
def test_build_alert_message_default_limit_is_200_bytes(event_len: int, expected_len: int) -> None:
    # "ALERT: " (7) + the event: 200 bytes is kept whole, 201 bytes is truncated to 200
    text = "ALERT: " + "E" * event_len
    assert app.build_alert_message({"alerts": ["E" * event_len]}, True) == text[:expected_len]


def test_inline_alert_goes_after_the_first_field() -> None:
    msg_cfg = {"fields": ["time", "precip"], "alerts": "inline"}
    assert app.build_message(NOW, DENVER, weather(), msg_cfg) == (
        "2026-12-25 12:00 MST | ALERT: Winter Storm Warning, Wind Advisory | PoP 20%"
    )


def test_inline_alert_with_no_other_fields() -> None:
    msg_cfg = {"fields": [], "alerts": "inline"}
    assert app.build_message(NOW, DENVER, weather(), msg_cfg) == "ALERT: Winter Storm Warning, Wind Advisory"


@pytest.mark.parametrize("mode", ["separate", "off"])
def test_alerts_not_inline_stay_out_of_the_main_message(mode: str) -> None:
    msg_cfg = {"fields": ["time"], "alerts": mode}
    assert app.build_message(NOW, DENVER, weather(), msg_cfg) == "2026-12-25 12:00 MST"


def test_weather_unavailable_when_every_wanted_dataset_is_missing() -> None:
    msg_cfg = {"fields": ["time", "conditions", "high_low"], "alerts": "inline"}
    empty = {"failed": ["hourly", "daily", "alerts"]}
    assert app.build_message(NOW, DENVER, empty, msg_cfg) == "2026-12-25 12:00 MST | weather unavailable"


def test_weather_unavailable_goes_before_an_inline_alert() -> None:
    msg_cfg = {"fields": ["time", "conditions"], "alerts": "inline"}
    w = {"failed": ["hourly"], "alerts": ["Wind Advisory"]}
    assert app.build_message(NOW, DENVER, w, msg_cfg) == (
        "2026-12-25 12:00 MST | weather unavailable | ALERT: Wind Advisory"
    )


def test_one_dataset_present_is_not_weather_unavailable() -> None:
    msg_cfg = {"fields": ["time", "conditions", "high_low"]}
    w = weather(hourly=None)
    assert app.build_message(NOW, DENVER, w, msg_cfg) == "2026-12-25 12:00 MST | H41/L20"


def test_no_weather_fields_never_says_unavailable() -> None:
    assert app.build_message(NOW, DENVER, {}, {"fields": ["time", "moon"]}) == "2026-12-25 12:00 MST | moon Full 97%"


# A renderer that fails on malformed NWS data omits only its own field
def test_a_period_missing_a_key_omits_only_that_field(caplog: pytest.LogCaptureFixture) -> None:
    hourly = [{k: v for k, v in p.items() if k != "windDirection"} for p in weather()["hourly"]]
    msg_cfg = {"fields": ["time", "conditions", "precip", "high_low"]}
    text = app.build_message(NOW, DENVER, weather(hourly=hourly), msg_cfg)
    assert text == "2026-12-25 12:00 MST | PoP 20% | H41/L20"
    assert [r.getMessage() for r in caplog.records] == ["message field conditions omitted: KeyError: 'windDirection'"]


def test_every_failing_renderer_is_skipped_and_logged(caplog: pytest.LogCaptureFixture) -> None:
    # Wrong types everywhere: each data-driven field fails on its own; time and moon still render
    broken = {"hourly": [{"shortForecast": None}], "daily": [{"isDaytime": True}, {}], "obs": {"temp_c": "cold"}}
    text = app.build_message(
        NOW, DENVER, broken, {"fields": ["time", "conditions", "high_low", "outlook", "observation", "moon"]}
    )
    assert text == "2026-12-25 12:00 MST | moon Full 97%"
    assert sorted(r.getMessage().split(":")[0] for r in caplog.records) == [
        "message field conditions omitted",
        "message field high_low omitted",
        "message field observation omitted",
        "message field outlook omitted",
    ]


# Control characters from NWS text never reach the mesh
def test_control_characters_in_nws_text_are_removed() -> None:
    hourly = [p | {"shortForecast": "Partly\r\nCloudy\tthen\x00 Snow\x1b[31m\x7f"} for p in weather()["hourly"]]
    text = app.build_message(NOW, DENVER, weather(hourly=hourly), {"fields": ["conditions"], "compact": False})
    assert text == "Partly Cloudy then Snow[31m, 34F, wind 10 mph NW"


def test_control_characters_in_alert_names_are_removed() -> None:
    w = weather(alerts=["Winter\nStorm Warning", "Wind\x07 Advisory"])
    assert app.build_alert_message(w, True) == "ALERT: Winter Storm Warning, Wind Advisory"
    inline = app.build_message(NOW, DENVER, w, {"fields": ["time"], "alerts": "inline"})
    assert inline == "2026-12-25 12:00 MST | ALERT: Winter Storm Warning, Wind Advisory"


# D8.9: C1 controls and Unicode bidi controls are dropped too; written as escapes so the test file shows them
@pytest.mark.parametrize(
    "char",
    [
        "\x80",
        "\x84",
        "\x86",
        "\x9b",
        "\x9f",
        "\u061c",
        "\u200e",
        "\u200f",
        "\u202a",
        "\u202b",
        "\u202c",
        "\u202d",
        "\u202e",
        "\u2066",
        "\u2067",
        "\u2068",
        "\u2069",
    ],
)
def test_clean_text_drops_c1_and_bidi_controls(char: str) -> None:
    assert app._clean_text(f"Winter{char}Storm {char}Warning{char}") == "WinterStorm Warning"


def test_bidi_override_in_alert_name_cannot_reorder_the_message() -> None:
    w = weather(alerts=["Tornado \u202eWarning\u202c", "\u2067Flood\u2069 Watch"])
    assert app.build_alert_message(w, True) == "ALERT: Tornado Warning, Flood Watch"


def test_clean_text_keeps_neighbours_of_the_removed_ranges() -> None:
    # The characters either side of each removed range stay (U+200D is the zero-width joiner emoji use)
    text = "a\x7e\xa0b\u061b\u061d\u200d\u2010\u2027\u202f\u2065\u206ac"
    assert app._clean_text(text) == text


def test_clean_text_still_turns_line_breaks_and_tabs_into_spaces() -> None:
    assert app._clean_text("a\r\nb\tc\x0bd\x0ce\x1bf\x7f") == "a b c d ef"


# Unicode line breaks become a space like LF: NEL (U+0085, a C1 code but a line break), U+2028 and U+2029
@pytest.mark.parametrize("char", ["\x85", "\u2028", "\u2029"])
def test_clean_text_turns_unicode_line_breaks_into_spaces(char: str) -> None:
    assert app._clean_text(f"Winter{char}Storm{char}{char}Warning") == "Winter Storm Warning"


def test_unicode_line_breaks_mixed_with_ascii_ones_become_one_space() -> None:
    assert app._clean_text("Snow\r\n\u2028\x85\tthen\u2029Rain") == "Snow then Rain"


def test_clean_text_leaves_ordinary_text_alone() -> None:
    text = "Pt Cldy 34F wind NW 10mph | PoP 20% | sun 07:19-16:40 | é € 😀"
    assert app._clean_text(text) == text
