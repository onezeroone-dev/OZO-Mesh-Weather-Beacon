# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Andy Lievertz
# This program is free software: you can redistribute it and/or modify it under the terms of the
# GNU General Public License as published by the Free Software Foundation, version 3.
# This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without
# even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details. You should have received a copy of the GNU General Public
# License along with this program. If not, see <https://www.gnu.org/licenses/>.
"""check_radios: the GPS and LoRa checks, gpsd hints, run_checks counting and main's exit code (all mocked)."""

import json
from pathlib import Path
from typing import Any
from unittest.mock import Mock, patch

import pytest

import check_radios

GPS_CFG = {"gps": {"gpsd_host": "ozotest-zz-gpsd", "gpsd_port": 12947, "timeout_seconds": 4}}
FIX = {"class": "TPV", "mode": 3, "time": "2026-12-25T19:00:00.000Z"}


# check_gps
def test_check_gps_success_prints_the_fix(capsys: pytest.CaptureFixture[str]) -> None:
    conn = Mock()
    with (
        patch.object(check_radios.socket, "create_connection", return_value=conn) as create,
        patch.object(check_radios.app, "read_gpsd", return_value=FIX) as read,
    ):
        check_radios.check_gps(GPS_CFG)
    create.assert_called_once_with(("ozotest-zz-gpsd", 12947), timeout=4)
    conn.close.assert_called_once_with()
    read.assert_called_once_with(GPS_CFG["gps"])
    assert capsys.readouterr().out == "OK   GPS: gpsd returned a fix (time 2026-12-25T19:00:00.000Z, mode 3)\n"


def test_check_gps_defaults() -> None:
    with (
        patch.object(check_radios.socket, "create_connection") as create,
        patch.object(check_radios.app, "read_gpsd", return_value=FIX),
    ):
        check_radios.check_gps({})
    create.assert_called_once_with(("127.0.0.1", 2947), timeout=15)


def test_check_gps_unreachable_wraps_the_os_error() -> None:
    refused = ConnectionRefusedError(111, "Connection refused")
    with (
        patch.object(check_radios.socket, "create_connection", side_effect=refused),
        patch.object(check_radios.app, "read_gpsd") as read,
        pytest.raises(check_radios.GpsdUnreachable) as info,
    ):
        check_radios.check_gps(GPS_CFG)
    assert info.value.args[0] is refused
    assert info.value.__cause__ is refused
    read.assert_not_called()


def test_check_gps_no_fix_propagates_runtime_error() -> None:
    with (
        patch.object(check_radios.socket, "create_connection"),
        patch.object(check_radios.app, "read_gpsd", side_effect=RuntimeError("no GPS fix/time received from gpsd")),
        pytest.raises(RuntimeError, match="no GPS fix"),
    ):
        check_radios.check_gps(GPS_CFG)


# gps_hint
def test_gps_hint_refused_means_gpsd_not_running() -> None:
    exc = check_radios.GpsdUnreachable(ConnectionRefusedError(111, "Connection refused"))
    hint = check_radios.gps_hint(exc, GPS_CFG)
    assert hint.startswith("nothing is listening on gpsd at ozotest-zz-gpsd:12947.")
    assert "systemctl status gpsd" in hint
    assert "/etc/default/gpsd" in hint


@pytest.mark.parametrize("cause", [TimeoutError("timed out"), OSError(113, "No route to host")])
def test_gps_hint_other_connection_failures_name_host_and_port(cause: OSError) -> None:
    hint = check_radios.gps_hint(check_radios.GpsdUnreachable(cause), GPS_CFG)
    assert hint == (
        "could not connect to gpsd at ozotest-zz-gpsd:12947; check gps.gpsd_host/gpsd_port and that gpsd is running."
    )


def test_gps_hint_defaults_when_gps_section_missing() -> None:
    hint = check_radios.gps_hint(check_radios.GpsdUnreachable(TimeoutError()), {})
    assert "127.0.0.1:2947" in hint


def test_gps_hint_reachable_but_no_fix() -> None:
    hint = check_radios.gps_hint(RuntimeError("no GPS fix/time received from gpsd"), GPS_CFG)
    assert hint.startswith("gpsd is reachable but gave no fix (2D or better) with time.")
    assert "gps.timeout_seconds" in hint


# check_lora
def test_check_lora_names_the_node_and_closes(capsys: pytest.CaptureFixture[str]) -> None:
    iface = Mock()
    iface.getMyNodeInfo.return_value = {"num": 1234, "user": {"longName": "ozotest-zz-node"}}
    with patch.object(check_radios.app, "open_interface", return_value=iface) as open_interface:
        check_radios.check_lora({"meshtastic": {"connection": "tcp", "tcp_host": "ozotest-zz-host"}})
    open_interface.assert_called_once_with({"connection": "tcp", "tcp_host": "ozotest-zz-host"})
    iface.close.assert_called_once_with()
    assert capsys.readouterr().out == "OK   LoRa: connected to Meshtastic node ozotest-zz-node\n"


@pytest.mark.parametrize(
    ("info", "name"),
    [({"num": 1234}, "1234"), ({"num": 1234, "user": {}}, "1234"), ({"num": 1234, "user": None}, "1234")],
)
def test_check_lora_falls_back_to_the_node_number(
    info: dict[str, Any], name: str, capsys: pytest.CaptureFixture[str]
) -> None:
    iface = Mock()
    iface.getMyNodeInfo.return_value = info
    with patch.object(check_radios.app, "open_interface", return_value=iface):
        check_radios.check_lora({})
    assert capsys.readouterr().out == f"OK   LoRa: connected to Meshtastic node {name}\n"


LORA_NO_INFO = (
    "WARN LoRa: the radio opened but returned no node information; it may still be starting up. "
    "Run the check again in a minute.\n"
)


# D8.8: no node information is a warning (printed to stderr like the GPS warning), not "OK ... node None"
@pytest.mark.parametrize("info", [None, {}, {"user": {}}, {"user": {"longName": ""}, "num": None}])
def test_check_lora_without_node_information_warns_and_closes(
    info: dict[str, Any] | None, capsys: pytest.CaptureFixture[str]
) -> None:
    iface = Mock()
    iface.getMyNodeInfo.return_value = info
    with patch.object(check_radios.app, "open_interface", return_value=iface):
        check_radios.check_lora({})
    iface.close.assert_called_once_with()
    out = capsys.readouterr()
    assert out.out == ""
    assert out.err == LORA_NO_INFO


def test_run_checks_lora_warning_is_not_a_failure(capsys: pytest.CaptureFixture[str]) -> None:
    iface = Mock()
    iface.getMyNodeInfo.return_value = None
    with patch.object(check_radios, "check_gps"), patch.object(check_radios.app, "open_interface", return_value=iface):
        assert check_radios.run_checks({}) == 0
    out = capsys.readouterr()
    assert "OK   LoRa" not in out.out
    assert out.err == LORA_NO_INFO


def test_main_exits_0_when_lora_only_warns(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "ozotest-zz-config.json"
    path.write_text(json.dumps({"schedule": {"interval_minutes": 60}}), encoding="utf-8")
    iface = Mock()
    iface.getMyNodeInfo.return_value = None
    with patch.object(check_radios, "check_gps"), patch.object(check_radios.app, "open_interface", return_value=iface):
        assert check_radios.main(["--config", str(path)]) == 0
    assert capsys.readouterr().err == LORA_NO_INFO


def test_check_lora_closes_the_radio_when_the_query_fails() -> None:
    iface = Mock()
    iface.getMyNodeInfo.side_effect = RuntimeError("ozotest-zz-no-answer")
    with (
        patch.object(check_radios.app, "open_interface", return_value=iface),
        pytest.raises(RuntimeError, match="ozotest-zz-no-answer"),
    ):
        check_radios.check_lora({})
    iface.close.assert_called_once_with()


def test_lora_hint_serial_autodetect_when_no_port_configured() -> None:
    hint = check_radios.lora_hint(RuntimeError("no device"), {})
    assert hint.startswith("no usable Meshtastic serial device (serial_port: autodetect).")


def test_lora_hint_tcp_default_host() -> None:
    hint = check_radios.lora_hint(ConnectionRefusedError(), {"meshtastic": {"connection": "tcp"}})
    assert hint.startswith("could not reach meshtasticd at localhost;")


# run_checks
def test_run_checks_both_pass(capsys: pytest.CaptureFixture[str]) -> None:
    with patch.object(check_radios, "check_gps") as gps, patch.object(check_radios, "check_lora") as lora:
        assert check_radios.run_checks({"ozotest": 1}) == 0
    gps.assert_called_once_with({"ozotest": 1})
    lora.assert_called_once_with({"ozotest": 1})
    assert capsys.readouterr().err == ""


def test_run_checks_reports_both_failures_with_hints(capsys: pytest.CaptureFixture[str]) -> None:
    refused = check_radios.GpsdUnreachable(ConnectionRefusedError(111, "Connection refused"))
    with (
        patch.object(check_radios, "check_gps", side_effect=refused),
        patch.object(check_radios, "check_lora", side_effect=PermissionError(13, "Permission denied")),
    ):
        assert check_radios.run_checks({}) == 2
    err = capsys.readouterr().err.splitlines()
    assert err[0].startswith("FAIL GPS: nothing is listening on gpsd at 127.0.0.1:2947.")
    assert err[1] == "     (details: [Errno 111] Connection refused)"
    assert err[2] == "FAIL LoRa: permission denied on the serial port; the service user must be in the 'dialout' group."
    assert err[3] == "     (details: [Errno 13] Permission denied)"
    assert len(err) == 4


def test_run_checks_fixed_location_does_not_excuse_a_lora_failure(capsys: pytest.CaptureFixture[str]) -> None:
    cfg = {"location": {"latitude": 39.7392, "longitude": -104.9903}}
    with (
        patch.object(check_radios, "check_gps", side_effect=RuntimeError("no GPS fix/time received from gpsd")),
        patch.object(check_radios, "check_lora", side_effect=RuntimeError("ozotest-zz-no-radio")),
    ):
        assert check_radios.run_checks(cfg) == 1
    err = capsys.readouterr().err
    assert "WARN GPS: unavailable, but a fixed location is configured" in err
    assert "(no GPS fix/time received from gpsd)" in err
    assert "FAIL GPS" not in err
    assert "FAIL LoRa:" in err


def test_run_checks_half_a_location_is_not_a_fixed_location(capsys: pytest.CaptureFixture[str]) -> None:
    cfg = {"location": {"latitude": 39.7392, "longitude": None}}
    with (
        patch.object(check_radios, "check_gps", side_effect=RuntimeError("ozotest-zz")),
        patch.object(check_radios, "check_lora"),
    ):
        assert check_radios.run_checks(cfg) == 1
    assert "FAIL GPS:" in capsys.readouterr().err


def test_run_checks_survives_meshtastic_sys_exit(capsys: pytest.CaptureFixture[str]) -> None:
    # meshtastic calls sys.exit when it finds no serial device; that mustn't end the check run
    with patch.object(check_radios, "check_gps"), patch.object(check_radios, "check_lora", side_effect=SystemExit(1)):
        assert check_radios.run_checks({}) == 1
    assert "FAIL LoRa: no usable Meshtastic serial device" in capsys.readouterr().err


# main
@pytest.mark.parametrize(("failures", "code"), [(0, 0), (1, 1), (2, 1)])
def test_main_exit_code(tmp_path: Path, failures: int, code: int) -> None:
    path = tmp_path / "ozotest-zz-config.json"
    path.write_text(json.dumps({"schedule": {"interval_minutes": 60}}), encoding="utf-8")
    with patch.object(check_radios, "run_checks", return_value=failures) as run:
        assert check_radios.main(["--config", str(path)]) == code
    run.assert_called_once_with({"schedule": {"interval_minutes": 60}})


def test_main_invalid_config_raises_before_any_check(tmp_path: Path) -> None:
    path = tmp_path / "ozotest-zz-config.json"
    path.write_text(json.dumps({"schedule": {}}), encoding="utf-8")
    with patch.object(check_radios, "run_checks") as run, pytest.raises(ValueError, match="schedule needs"):
        check_radios.main(["--config", str(path)])
    run.assert_not_called()
