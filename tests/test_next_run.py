# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Andy Lievertz
# This program is free software: you can redistribute it and/or modify it under the terms of the
# GNU General Public License as published by the Free Software Foundation, version 3.
# This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without
# even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details. You should have received a copy of the GNU General Public
# License along with this program. If not, see <https://www.gnu.org/licenses/>.
"""next_run: fixed times, windows (including across midnight), interval anchoring and DST in America/Denver."""

from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest

import ozo_meshtastic_tw as app

DENVER = ZoneInfo("America/Denver")


def utc(year: int, month: int, day: int, hour: int = 0, minute: int = 0, second: int = 0) -> datetime:
    """An aware UTC datetime."""
    return datetime(year, month, day, hour, minute, second, tzinfo=UTC)


def local(year: int, month: int, day: int, hour: int = 0, minute: int = 0, second: int = 0) -> datetime:
    """An aware America/Denver datetime (fold 0)."""
    return datetime(year, month, day, hour, minute, second, tzinfo=DENVER)


def run(sched: dict[str, Any], now: datetime) -> datetime:
    """next_run in Denver, converted to UTC so comparisons are about the instant, not the wall clock."""
    return app.next_run(sched, now, DENVER).astimezone(UTC)


# Fixed times (Denver is UTC-7 in December)
@pytest.mark.parametrize(
    ("now", "expected"),
    [
        (local(2026, 12, 25, 6, 0), local(2026, 12, 25, 7, 0)),  # first time later today
        (local(2026, 12, 25, 7, 0), local(2026, 12, 25, 19, 30)),  # a time equal to now is not "next"
        (local(2026, 12, 25, 12, 0), local(2026, 12, 25, 19, 30)),
        (local(2026, 12, 25, 20, 0), local(2026, 12, 26, 7, 0)),  # all passed: earliest tomorrow
    ],
)
def test_times_today_and_tomorrow(now: datetime, expected: datetime) -> None:
    # Listed out of order on purpose: next_run must pick the earliest, not the first listed
    assert run({"times": ["19:30", "07:00"]}, now) == expected.astimezone(UTC)


def test_times_take_precedence_over_window_and_interval() -> None:
    sched = {"times": ["07:00"], "interval_minutes": 5, "broadcast_window": {"start": "00:00", "end": "23:00"}}
    assert run(sched, local(2026, 12, 25, 6, 0)) == utc(2026, 12, 25, 14, 0)


def test_times_result_is_on_the_wall_clock_of_the_zone() -> None:
    result = app.next_run({"times": ["07:00"]}, utc(2026, 12, 25, 12, 0), DENVER)
    assert (result.hour, result.minute, result.second, result.microsecond) == (7, 0, 0, 0)
    assert result.utcoffset() == timedelta(hours=-7)


# Interval with no window: relative to now
@pytest.mark.parametrize(("interval", "minutes"), [(60, 60), ("90", 90), (1, 1)])
def test_plain_interval_is_relative_to_now(interval: object, minutes: int) -> None:
    now = utc(2026, 12, 25, 12, 34, 56)
    assert app.next_run({"interval_minutes": interval}, now, DENVER) == now + timedelta(minutes=minutes)


# Window: slots anchored to the window start, the end is exclusive
@pytest.mark.parametrize(
    ("now", "expected"),
    [
        (local(2026, 12, 25, 5, 0), local(2026, 12, 25, 6, 0)),  # before the window: its start
        (local(2026, 12, 25, 7, 0), local(2026, 12, 25, 7, 30)),  # slots 06:00, 06:45, 07:30 (not 08:00)
        (local(2026, 12, 25, 6, 45), local(2026, 12, 25, 7, 30)),  # on a slot: the next one
        (local(2026, 12, 25, 7, 29, 59), local(2026, 12, 25, 7, 30)),
        (local(2026, 12, 25, 21, 0), local(2026, 12, 25, 21, 45)),  # last slot before 22:00
        (local(2026, 12, 25, 21, 46), local(2026, 12, 26, 6, 0)),  # 22:30 would be outside: tomorrow
    ],
)
def test_window_slots_are_anchored_to_the_start(now: datetime, expected: datetime) -> None:
    sched = {"interval_minutes": 45, "broadcast_window": {"start": "06:00", "end": "22:00"}}
    assert run(sched, now) == expected.astimezone(UTC)


def test_window_end_is_exclusive() -> None:
    sched = {"interval_minutes": 60, "broadcast_window": {"start": "06:00", "end": "08:00"}}
    assert run(sched, local(2026, 12, 25, 7, 30)) == local(2026, 12, 26, 6, 0).astimezone(UTC)


@pytest.mark.parametrize(
    ("now", "expected"),
    [
        (local(2026, 12, 25, 21, 0), local(2026, 12, 25, 22, 0)),
        (local(2026, 12, 25, 23, 10), local(2026, 12, 26, 0, 0)),  # crosses midnight
        (local(2026, 12, 26, 0, 30), local(2026, 12, 26, 1, 0)),  # slot belongs to yesterday's window
        (local(2026, 12, 26, 1, 30), local(2026, 12, 26, 22, 0)),  # 02:00 is the exclusive end
        (local(2026, 12, 26, 12, 0), local(2026, 12, 26, 22, 0)),
    ],
)
def test_window_across_midnight(now: datetime, expected: datetime) -> None:
    sched = {"interval_minutes": 60, "broadcast_window": {"start": "22:00", "end": "02:00"}}
    assert run(sched, now) == expected.astimezone(UTC)


def test_window_with_interval_longer_than_window_sends_once_at_start() -> None:
    sched = {"interval_minutes": 120, "broadcast_window": {"start": "06:00", "end": "06:30"}}
    assert run(sched, local(2026, 12, 25, 6, 0)) == local(2026, 12, 26, 6, 0).astimezone(UTC)


def test_window_with_no_future_slot_raises() -> None:
    # load_config refuses a non-positive interval; next_run's own guard is the last line of defence
    sched = {"interval_minutes": -5, "broadcast_window": {"start": "06:00", "end": "22:00"}}
    with pytest.raises(ValueError, match=r"^schedule\.broadcast_window contains no future broadcast$"):
        app.next_run(sched, utc(2026, 12, 25, 12, 0), DENVER)


# DST in America/Denver, 2026: spring forward Sun 8 March 02:00 MST -> 03:00 MDT; fall back Sun 1 November
# 02:00 MDT -> 01:00 MST (US rule, 15 U.S.C. 260a; tzdata America/Denver)
def test_spring_forward_time_in_the_gap_fires_once_an_hour_after_the_wall_clock_would() -> None:
    # 02:30 doesn't exist that night; zoneinfo reads it with the pre-transition offset (MST), i.e. 03:30 MDT
    now = utc(2026, 3, 8, 8, 0)  # 01:00 MST
    result = app.next_run({"times": ["02:30"]}, now, DENVER)
    assert result.astimezone(UTC) == utc(2026, 3, 8, 9, 30)
    # The result reads as the real local time; before the fix it was the non-existent "02:30 MST", which the
    # next_broadcast field showed as "next 02:30" (astimezone to the same zone doesn't normalize)
    assert result.strftime("%H:%M %Z") == "03:30 MDT"
    assert app.build_message(now, DENVER, {}, {"fields": ["next_broadcast"]}, next_time=result) == "next 03:30"


def test_spring_forward_window_slot_in_the_gap_reads_as_real_local_time() -> None:
    sched = {"interval_minutes": 60, "broadcast_window": {"start": "00:00", "end": "06:00"}}
    result = app.next_run(sched, utc(2026, 3, 8, 8, 30), DENVER)  # 01:30 MST; the 02:00 slot doesn't exist
    assert result.strftime("%H:%M %Z") == "03:00 MDT"


def test_spring_forward_times_after_the_gap_use_the_new_offset() -> None:
    now = utc(2026, 3, 8, 8, 0)  # 01:00 MST
    assert run({"times": ["07:00"]}, now) == utc(2026, 3, 8, 13, 0)  # 07:00 MDT = 13:00 UTC


def test_spring_forward_window_skips_the_missing_hour() -> None:
    sched = {"interval_minutes": 60, "broadcast_window": {"start": "00:00", "end": "06:00"}}
    # 01:30 MST: the 02:00 slot doesn't exist, and 03:00 MDT is the same instant, so the next broadcast is 09:00 UTC
    assert run(sched, utc(2026, 3, 8, 8, 30)) == utc(2026, 3, 8, 9, 0)
    # ...and after it, 04:00 MDT; the missing hour isn't sent twice
    assert run(sched, utc(2026, 3, 8, 9, 0)) == utc(2026, 3, 8, 10, 0)


def test_fall_back_ambiguous_time_fires_at_the_first_occurrence() -> None:
    now = utc(2026, 11, 1, 6, 0)  # 00:00 MDT
    result = app.next_run({"times": ["01:30"]}, now, DENVER)
    assert result.astimezone(UTC) == utc(2026, 11, 1, 7, 30)  # 01:30 MDT
    # From the service loop (now = that broadcast), the next one is tomorrow, not the repeated 01:30 MST
    assert run({"times": ["01:30"]}, result) == utc(2026, 11, 2, 8, 30)


# D8.6: a restart during the repeated hour (now is the second 01:xx, MST, fold 1) mustn't schedule it again
@pytest.mark.parametrize(
    "now",
    [
        utc(2026, 11, 1, 8, 0),  # 01:00 MST, before the repeated 01:30
        utc(2026, 11, 1, 8, 29, 59),  # 01:29:59 MST
        utc(2026, 11, 1, 8, 30),  # 01:30 MST itself
        utc(2026, 11, 1, 8, 45),  # 01:45 MST
    ],
)
def test_fall_back_restart_in_the_repeated_hour_does_not_fire_again(now: datetime) -> None:
    assert now.astimezone(DENVER).fold == 1  # the test really starts in the repeat
    assert run({"times": ["01:30"]}, now) == utc(2026, 11, 2, 8, 30)  # tomorrow 01:30 MST


def test_fall_back_restart_in_the_repeated_hour_keeps_later_times() -> None:
    # 01:10 MST: 01:30 has already fired (MDT); 02:15 and 07:00 come once each, at their only occurrence
    now = utc(2026, 11, 1, 8, 10)
    assert run({"times": ["01:30", "02:15", "07:00"]}, now) == utc(2026, 11, 1, 9, 15)
    assert run({"times": ["01:30", "07:00"]}, now) == utc(2026, 11, 1, 14, 0)


def test_fall_back_service_loop_fires_each_time_once_through_the_night() -> None:
    # Follow the service loop from 23:00 MDT for six hours; every 10 minutes, a restart (next_run from a fresh now)
    # must pick the same next broadcast as the loop that kept running
    sched = {"times": ["00:30", "01:30", "01:59", "02:00", "03:00"]}
    fired: list[datetime] = []
    target = run(sched, utc(2026, 11, 1, 5, 0))
    for step in range(6 * 6 + 1):
        now = utc(2026, 11, 1, 5, 0) + timedelta(minutes=10 * step)
        while target <= now:
            fired.append(target)
            target = run(sched, target)
        assert run(sched, now) == target, now
    assert fired == [
        utc(2026, 11, 1, 6, 30),  # 00:30 MDT
        utc(2026, 11, 1, 7, 30),  # 01:30 MDT; never 01:30 MST
        utc(2026, 11, 1, 7, 59),  # 01:59 MDT
        utc(2026, 11, 1, 9, 0),  # 02:00 MST (the clock never shows 02:00 MDT)
        utc(2026, 11, 1, 10, 0),  # 03:00 MST
    ]


def test_fall_back_window_sends_each_wall_clock_slot_once() -> None:
    sched = {"interval_minutes": 60, "broadcast_window": {"start": "00:00", "end": "06:00"}}
    # 01:00 MDT is sent; the repeated 01:00 (MST) isn't; the next slot is 02:00 MST
    assert run(sched, utc(2026, 11, 1, 6, 30)) == utc(2026, 11, 1, 7, 0)
    assert run(sched, utc(2026, 11, 1, 7, 0)) == utc(2026, 11, 1, 9, 0)


def test_fall_back_plain_interval_counts_real_minutes() -> None:
    now = utc(2026, 11, 1, 7, 30)  # 01:30 MDT
    assert app.next_run({"interval_minutes": 60}, now, DENVER) == utc(2026, 11, 1, 8, 30)  # 01:30 MST


def test_result_is_always_after_now_across_a_whole_dst_day() -> None:
    # Sweep both transition days in 10-minute steps; every schedule must give a strictly later instant
    schedules: list[dict[str, Any]] = [
        {"times": ["01:30", "02:30", "07:00"]},
        {"interval_minutes": 30, "broadcast_window": {"start": "00:30", "end": "03:30"}},
        {"interval_minutes": 60, "broadcast_window": {"start": "22:00", "end": "02:00"}},
    ]
    for start in (utc(2026, 3, 8, 5, 0), utc(2026, 11, 1, 5, 0)):
        for step in range(24 * 6):
            now = start + timedelta(minutes=10 * step)
            for sched in schedules:
                result = app.next_run(sched, now, DENVER)
                assert now < result <= now + timedelta(days=1, hours=1), (sched, now, result)
