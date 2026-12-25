# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Andy Lievertz
# This program is free software: you can redistribute it and/or modify it under the terms of the
# GNU General Public License as published by the Free Software Foundation, version 3.
# This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without
# even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details. You should have received a copy of the GNU General Public
# License along with this program. If not, see <https://www.gnu.org/licenses/>.
"""read_gpsd against a fake gpsd socket: split lines, non-JSON lines, fix quality and the timeout."""

import json
from collections.abc import Iterable
from typing import Any, Self

import pytest

import ozo_meshtastic_tw as app


class FakeGpsdSocket:
    """A socket that returns scripted recv() chunks; an exception in the script is raised instead."""

    def __init__(self, chunks: Iterable[bytes | BaseException]) -> None:
        self.chunks = list(chunks)
        self.sent: list[bytes] = []
        self.timeouts: list[float] = []
        self.closed = False

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        self.closed = True

    def sendall(self, data: bytes) -> None:
        self.sent.append(data)

    def settimeout(self, value: float) -> None:
        self.timeouts.append(value)

    def recv(self, size: int) -> bytes:
        assert size == 4096
        # An exhausted script behaves like gpsd closing the connection
        item = self.chunks.pop(0) if self.chunks else b""
        if isinstance(item, BaseException):
            raise item
        return item


def report(**fields: Any) -> bytes:
    """One gpsd JSON line."""
    return json.dumps(fields).encode() + b"\n"


TPV_FIX = {"class": "TPV", "mode": 3, "time": "2026-12-25T19:00:00.000Z", "lat": 39.7392, "lon": -104.9903}


@pytest.fixture
def gpsd(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """Patches socket.create_connection; set state["chunks"] before calling read_gpsd. Records the arguments."""
    state: dict[str, Any] = {"chunks": [], "calls": []}

    def create_connection(address: tuple[str, int], timeout: float | None = None) -> FakeGpsdSocket:
        state["calls"].append((address, timeout))
        state["sock"] = FakeGpsdSocket(state["chunks"])
        return state["sock"]

    monkeypatch.setattr("ozo_meshtastic_tw.socket.create_connection", create_connection)
    return state


def test_returns_the_first_tpv_with_a_fix(gpsd: dict[str, Any]) -> None:
    gpsd["chunks"] = [
        report(**{"class": "VERSION", "release": "3.25"}),
        report(**{"class": "DEVICES", "devices": []}),
        report(**TPV_FIX),
        report(**(TPV_FIX | {"time": "2026-12-25T19:00:01.000Z"})),
    ]
    assert app.read_gpsd({}) == TPV_FIX


def test_sends_watch_and_uses_configured_connection(gpsd: dict[str, Any]) -> None:
    gpsd["chunks"] = [report(**TPV_FIX)]
    app.read_gpsd({"gpsd_host": "ozotest-zz-gpsd", "gpsd_port": 12947, "timeout_seconds": 3})
    assert gpsd["calls"] == [(("ozotest-zz-gpsd", 12947), 3)]
    assert gpsd["sock"].sent == [b'?WATCH={"enable":true,"json":true};\n']
    assert gpsd["sock"].closed


def test_default_connection(gpsd: dict[str, Any]) -> None:
    gpsd["chunks"] = [report(**TPV_FIX)]
    app.read_gpsd({})
    assert gpsd["calls"] == [(("127.0.0.1", 2947), 15)]


def test_reassembles_a_report_split_across_chunks(gpsd: dict[str, Any]) -> None:
    line = report(**TPV_FIX)
    gpsd["chunks"] = [line[:7], line[7:30], line[30:]]
    assert app.read_gpsd({}) == TPV_FIX


def test_several_reports_in_one_chunk(gpsd: dict[str, Any]) -> None:
    gpsd["chunks"] = [report(**{"class": "SKY"}) + report(**TPV_FIX) + b'{"class":"TP']
    assert app.read_gpsd({}) == TPV_FIX


def test_skips_non_json_and_blank_lines(gpsd: dict[str, Any]) -> None:
    gpsd["chunks"] = [b"\n", b"$GPGGA,190000.00,3944.352,N,10459.418,W,1,08*5B\r\n", b"{broken json\n", b"\xff\xfe\n"]
    gpsd["chunks"].append(report(**TPV_FIX))
    assert app.read_gpsd({}) == TPV_FIX


@pytest.mark.parametrize(
    "unusable",
    [
        {"class": "TPV", "mode": 1, "time": "2026-12-25T19:00:00.000Z"},  # no fix
        {"class": "TPV", "mode": 0, "time": "2026-12-25T19:00:00.000Z"},
        {"class": "TPV", "time": "2026-12-25T19:00:00.000Z"},  # mode missing
        {"class": "TPV", "mode": 3},  # time missing
        {"class": "TPV", "mode": 3, "time": ""},
        {"class": "SKY", "mode": 3, "time": "2026-12-25T19:00:00.000Z"},  # not a TPV
    ],
)
def test_skips_reports_without_a_usable_fix(gpsd: dict[str, Any], unusable: dict[str, Any]) -> None:
    gpsd["chunks"] = [report(**unusable), report(**TPV_FIX)]
    assert app.read_gpsd({}) == TPV_FIX


def test_a_2d_fix_is_enough(gpsd: dict[str, Any]) -> None:
    fix_2d = TPV_FIX | {"mode": 2}
    gpsd["chunks"] = [report(**fix_2d)]
    assert app.read_gpsd({}) == fix_2d


def test_recv_timeout_raises_runtime_error(gpsd: dict[str, Any]) -> None:
    gpsd["chunks"] = [report(**{"class": "TPV", "mode": 1, "time": "2026-12-25T19:00:00Z"}), TimeoutError()]
    with pytest.raises(RuntimeError, match=r"^no GPS fix/time received from gpsd$"):
        app.read_gpsd({})


def test_connection_closed_raises_runtime_error(gpsd: dict[str, Any]) -> None:
    gpsd["chunks"] = [report(**{"class": "VERSION"})]
    with pytest.raises(RuntimeError, match="no GPS fix"):
        app.read_gpsd({})


def test_deadline_stops_reading(gpsd: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    # The clock: deadline set at 100 + 5; the loop sees 101, then 106 (past the deadline)
    clock = iter([100.0, 101.0, 101.0, 106.0])
    monkeypatch.setattr("ozo_meshtastic_tw.time.monotonic", lambda: next(clock))
    gpsd["chunks"] = [report(**{"class": "SKY"}), report(**TPV_FIX)]
    with pytest.raises(RuntimeError, match="no GPS fix"):
        app.read_gpsd({"timeout_seconds": 5})
    # Only one chunk was read; the per-read timeout was the time left until the deadline
    assert gpsd["sock"].chunks == [report(**TPV_FIX)]
    assert gpsd["sock"].timeouts == [4.0]


def test_connection_error_propagates(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(address: tuple[str, int], timeout: float | None = None) -> FakeGpsdSocket:
        raise ConnectionRefusedError(111, "Connection refused")

    monkeypatch.setattr("ozo_meshtastic_tw.socket.create_connection", refuse)
    with pytest.raises(ConnectionRefusedError):
        app.read_gpsd({})
