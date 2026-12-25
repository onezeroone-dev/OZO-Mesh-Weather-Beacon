# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Andy Lievertz
# This program is free software: you can redistribute it and/or modify it under the terms of the
# GNU General Public License as published by the Free Software Foundation, version 3.
# This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without
# even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details. You should have received a copy of the GNU General Public
# License along with this program. If not, see <https://www.gnu.org/licenses/>.
"""Sunrise, sunset and moon phase against published values from the US Naval Observatory."""

import itertools
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

import ozo_meshtastic_tw as app

DENVER = ZoneInfo("America/Denver")
LAT, LON = 39.7392, -104.9903  # the example configuration's location
TOLERANCE = timedelta(minutes=2)


# Published values: US Naval Observatory, "Sun and Moon Data for One Day" API, retrieved 2026-12-25:
#   https://aa.usno.navy.mil/api/rstt/oneday?date=2026-06-21&coords=39.7392,-104.9903&tz=-7&dst=true
#     Rise 05:32 DT, Set 20:31 DT (MDT, UTC-6)
#   https://aa.usno.navy.mil/api/rstt/oneday?date=2026-12-21&coords=39.7392,-104.9903&tz=-7&dst=true
#     Rise 07:18 ST, Set 16:39 ST (MST, UTC-7)
@pytest.mark.parametrize(
    ("day", "rising", "published"),
    [
        (date(2026, 6, 21), True, datetime(2026, 6, 21, 5, 32, tzinfo=DENVER)),
        (date(2026, 6, 21), False, datetime(2026, 6, 21, 20, 31, tzinfo=DENVER)),
        (date(2026, 12, 21), True, datetime(2026, 12, 21, 7, 18, tzinfo=DENVER)),
        (date(2026, 12, 21), False, datetime(2026, 12, 21, 16, 39, tzinfo=DENVER)),
    ],
)
def test_sun_event_matches_usno_for_denver(day: date, rising: bool, published: datetime) -> None:
    event = app._sun_event(day, LAT, LON, rising, DENVER)
    assert isinstance(event, datetime)
    assert abs(event - published) <= TOLERANCE, (event.astimezone(DENVER), published)
    # The event falls on the requested local date
    assert event.astimezone(DENVER).date() == day


def test_sun_event_lands_on_the_local_date_east_of_greenwich() -> None:
    # Tokyo: sunrise is the previous evening in UTC, which must still be reported on the local date
    tokyo = ZoneInfo("Asia/Tokyo")
    day = date(2026, 12, 21)
    rise = app._sun_event(day, 35.6895, 139.6917, True, tokyo)
    sset = app._sun_event(day, 35.6895, 139.6917, False, tokyo)
    assert isinstance(rise, datetime)
    assert isinstance(sset, datetime)
    assert rise.astimezone(tokyo).date() == day
    assert sset.astimezone(tokyo).date() == day
    assert rise < sset


@pytest.mark.parametrize(
    ("day", "lat", "lon", "tz", "expected"),
    [
        # Tromso, Norway (69.65 N): midnight sun around the June solstice, polar night around the December one
        (date(2026, 6, 21), 69.65, 18.96, "Europe/Oslo", "up"),
        (date(2026, 12, 21), 69.65, 18.96, "Europe/Oslo", "down"),
        # McMurdo Station, Antarctica (77.85 S): the reverse
        (date(2026, 6, 21), -77.85, 166.67, "Antarctica/McMurdo", "down"),
        (date(2026, 12, 21), -77.85, 166.67, "Antarctica/McMurdo", "up"),
    ],
)
def test_polar_day_and_night(day: date, lat: float, lon: float, tz: str, expected: str) -> None:
    zone = ZoneInfo(tz)
    assert app._sun_event(day, lat, lon, True, zone) == expected
    assert app._sun_event(day, lat, lon, False, zone) == expected


# Published moon phases: US Naval Observatory, "Phases of the Moon" API, retrieved 2026-12-25:
#   https://aa.usno.navy.mil/api/moon/phases/date?date=2026-01-01&nump=8
#   Full Moon 2026-01-03 10:03 UT, Last Quarter 01-10 15:48, New Moon 01-18 19:52, First Quarter 01-26 04:47
# The code uses the mean synodic month, so the quarters land within a few percent of 50%.
@pytest.mark.parametrize(
    ("when", "phase", "low", "high"),
    [
        (datetime(2026, 1, 3, 10, 3, tzinfo=UTC), "Full", 99, 100),
        (datetime(2026, 1, 18, 19, 52, tzinfo=UTC), "New", 0, 1),
        (datetime(2026, 1, 26, 4, 47, tzinfo=UTC), "1st Qtr", 40, 60),
        (datetime(2026, 1, 10, 15, 48, tzinfo=UTC), "Last Qtr", 40, 60),
        (datetime(2026, 2, 1, 22, 9, tzinfo=UTC), "Full", 99, 100),
    ],
)
def test_moon_phase_at_published_phases(when: datetime, phase: str, low: int, high: int) -> None:
    index, percent = app.moon_phase(when)
    assert app.MOON_PHASES[index][0] == phase
    assert low <= percent <= high


def test_moon_phase_names() -> None:
    assert app.MOON_PHASES == [
        ("New", "new moon"),
        ("Wax Cres", "waxing crescent"),
        ("1st Qtr", "first quarter"),
        ("Wax Gib", "waxing gibbous"),
        ("Full", "full moon"),
        ("Wan Gib", "waning gibbous"),
        ("Last Qtr", "last quarter"),
        ("Wan Cres", "waning crescent"),
    ]


def test_moon_phase_cycles_through_every_phase_in_order() -> None:
    # Sample a synodic month in 6-hour steps (30 days) from the published new moon; the index only ever steps forward
    start = datetime(2026, 1, 18, 19, 52, tzinfo=UTC)
    seen = [app.moon_phase(start + timedelta(hours=6 * k))[0] for k in range(120)]
    assert [index for index, _ in itertools.groupby(seen)] == [0, 1, 2, 3, 4, 5, 6, 7, 0]


def test_moon_phase_works_before_the_reference_new_moon() -> None:
    # Full Moon 1999-12-22 17:31 UT (USNO, https://aa.usno.navy.mil/api/moon/phases/date?date=1999-12-15&nump=2):
    # the age wraps around correctly for dates before the 2000 reference new moon
    index, percent = app.moon_phase(datetime(1999, 12, 22, 17, 31, tzinfo=UTC))
    assert app.MOON_PHASES[index][0] == "Full"
    assert percent >= 98
