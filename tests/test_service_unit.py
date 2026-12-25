# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Andy Lievertz
# This program is free software: you can redistribute it and/or modify it under the terms of the
# GNU General Public License as published by the Free Software Foundation, version 3.
# This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without
# even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details. You should have received a copy of the GNU General Public
# License along with this program. If not, see <https://www.gnu.org/licenses/>.
import configparser
import unittest
from pathlib import Path

UNIT_PATH = Path(__file__).resolve().parent.parent / "systemd" / "ozo-meshtastic-tw.service"


def load_unit():
    # strict=False: systemd allows a key more than once (SystemCallFilter=), and configparser keeps the last
    unit = configparser.ConfigParser(interpolation=None, strict=False)
    unit.optionxform = str  # type: ignore[method-assign,assignment]  # systemd keys are case-sensitive
    with UNIT_PATH.open(encoding="utf-8") as file:
        unit.read_file(file)
    return unit


def load_service():
    return load_unit()["Service"]


def service_values(key):
    """Every value of key in the [Service] section, in order (systemd combines repeated keys)."""
    values = []
    section = None
    for line in UNIT_PATH.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1]
        elif section == "Service" and line.startswith(key + "="):
            values.append(line[len(key) + 1 :])
    return values


class ServiceUnitTests(unittest.TestCase):
    def test_description_names_the_product(self):
        # Cosmetic (D7): the description shows in systemctl status; the unit's file name stays
        self.assertEqual(load_unit()["Unit"]["Description"], "OZO Mesh Weather Beacon broadcaster")

    def test_service_has_config_and_serial_access_groups(self):
        service = load_service()
        self.assertEqual(service["User"], "ozo-meshtastic")
        self.assertEqual(service["Group"], "dialout")
        self.assertIn("ozo-meshtastic", service["SupplementaryGroups"].split())

    def test_installed_paths_and_state_directory_are_unchanged(self):
        # Existing installs upgrade by re-running install.sh, which relies on these paths.
        service = load_service()
        self.assertEqual(
            service["ExecStart"],
            "/opt/ozo-meshtastic-tw/venv/bin/python /opt/ozo-meshtastic-tw/ozo_meshtastic_tw.py"
            " --config /etc/ozo-meshtastic-tw/config.json",
        )
        self.assertEqual(service["StateDirectory"], "ozo-meshtastic-tw")

    def test_service_is_sandboxed(self):
        service = load_service()
        expected = {
            "NoNewPrivileges": "true",
            "ProtectSystem": "strict",
            "ProtectHome": "true",
            "PrivateTmp": "true",
            "ProtectKernelTunables": "true",
            "ProtectKernelModules": "true",
            "ProtectKernelLogs": "true",
            "ProtectControlGroups": "true",
            "RestrictNamespaces": "true",
            "RestrictSUIDSGID": "true",
            "LockPersonality": "true",
            "CapabilityBoundingSet": "",
            "SystemCallArchitectures": "native",
            "SocketBindDeny": "any",
        }
        for key, value in expected.items():
            with self.subTest(key=key):
                self.assertEqual(service.get(key), value)

    def test_system_calls_are_allow_listed_then_narrowed(self):
        # Allow the service set, then deny the privileged and resource-control calls inside it (checked with
        # systemd-analyze security on Debian 13).
        self.assertEqual(service_values("SystemCallFilter"), ["@system-service", "~@privileged @resources"])

    def test_network_families_allow_tcp_dns_and_local_sockets(self):
        families = load_service()["RestrictAddressFamilies"].split()
        for family in ("AF_UNIX", "AF_INET", "AF_INET6"):
            with self.subTest(family=family):
                self.assertIn(family, families)

    def test_serial_devices_are_not_blocked(self):
        # The radio is a serial device (/dev/ttyACM0, /dev/ttyUSB0, /dev/ttyAMA0, ...). These settings can hide
        # it: a device allow-list (ProtectClock is documented to imply DeviceAllow=char-rtc), a private /dev, or
        # a user namespace that drops the dialout group mapping.
        service = load_service()
        for key in ("PrivateDevices", "ProtectClock", "DevicePolicy", "DeviceAllow", "PrivateUsers"):
            with self.subTest(key=key):
                self.assertIn(service.get(key, "false"), ("false", "no", "0", "auto"))


if __name__ == "__main__":
    unittest.main()
