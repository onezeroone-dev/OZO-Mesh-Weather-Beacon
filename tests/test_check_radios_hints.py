# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Andy Lievertz
# This program is free software: you can redistribute it and/or modify it under the terms of the
# GNU General Public License as published by the Free Software Foundation, version 3.
# This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without
# even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details. You should have received a copy of the GNU General Public
# License along with this program. If not, see <https://www.gnu.org/licenses/>.
"""Failure hints and details printed by check_radios; every radio and gpsd call is mocked."""

import errno
from unittest.mock import patch

import pytest
import serial

import check_radios

SERIAL_CFG = {"meshtastic": {"connection": "serial", "serial_port": "/dev/ozotest-zz-tty"}}


def test_dialout_hint_for_pyserial_permission_denied() -> None:
    # What pyserial raises on Linux when the user isn't in dialout (serialposix.py, Serial.open)
    exc = serial.SerialException(errno.EACCES, "could not open port /dev/ozotest-zz-tty: [Errno 13] Permission denied")
    assert not isinstance(exc, PermissionError)
    assert "dialout" in check_radios.lora_hint(exc, SERIAL_CFG)


def test_dialout_hint_for_permission_error() -> None:
    assert "dialout" in check_radios.lora_hint(PermissionError(errno.EACCES, "Permission denied"), SERIAL_CFG)


def test_dialout_hint_for_permission_error_without_errno() -> None:
    # A PermissionError raised with a message only has errno None; its type alone must give the hint
    exc = PermissionError("Permission denied")
    assert exc.errno is None
    assert "dialout" in check_radios.lora_hint(exc, SERIAL_CFG)


@pytest.mark.parametrize(
    "exc",
    [
        serial.SerialException(errno.ENOENT, "could not open port /dev/ozotest-zz-tty: No such file"),
        serial.SerialException("Port must be configured before it can be used."),
        RuntimeError("no device"),
    ],
)
def test_other_serial_failures_get_the_device_hint(exc: Exception) -> None:
    hint = check_radios.lora_hint(exc, SERIAL_CFG)
    assert "dialout" not in hint
    assert "/dev/ozotest-zz-tty" in hint


def test_tcp_hint_ignores_permission_errors() -> None:
    cfg = {"meshtastic": {"connection": "tcp", "tcp_host": "ozotest-zz-host"}}
    hint = check_radios.lora_hint(serial.SerialException(errno.EACCES, "denied"), cfg)
    assert "meshtasticd at ozotest-zz-host" in hint


def test_gps_hint_does_not_demand_a_3d_fix() -> None:
    # read_gpsd accepts mode 2 (2D) and above, so the hint mustn't ask for a 3D fix
    hint = check_radios.gps_hint(RuntimeError("no GPS fix/time received from gpsd"), {})
    assert "3D-quality" not in hint
    assert "2D" in hint


@pytest.mark.parametrize("exc", [RuntimeError(), SystemExit()])
def test_details_name_the_exception_when_its_message_is_empty(
    exc: BaseException, capsys: pytest.CaptureFixture[str]
) -> None:
    with (
        patch.object(check_radios, "check_gps", side_effect=exc),
        patch.object(check_radios, "check_lora", return_value=None),
    ):
        assert check_radios.run_checks({}) == 1
    assert f"(details: {type(exc).__name__})" in capsys.readouterr().err


def test_fixed_location_warning_names_an_exception_with_empty_message(capsys: pytest.CaptureFixture[str]) -> None:
    cfg = {"location": {"latitude": 1.0, "longitude": 2.0}}
    with (
        patch.object(check_radios, "check_gps", side_effect=RuntimeError()),
        patch.object(check_radios, "check_lora", return_value=None),
    ):
        assert check_radios.run_checks(cfg) == 0
    assert "(RuntimeError)" in capsys.readouterr().err
