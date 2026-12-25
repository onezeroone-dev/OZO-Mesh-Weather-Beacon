# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Andy Lievertz
# This program is free software: you can redistribute it and/or modify it under the terms of the
# GNU General Public License as published by the Free Software Foundation, version 3.
# This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without
# even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details. You should have received a copy of the GNU General Public
# License along with this program. If not, see <https://www.gnu.org/licenses/>.
import configparser
from pathlib import Path
import unittest


class ServiceUnitTests(unittest.TestCase):
    def test_service_has_config_and_serial_access_groups(self):
        unit = configparser.ConfigParser(interpolation=None)
        path = Path(__file__).resolve().parent.parent / "systemd" / "ozo-meshtastic-tw.service"
        with path.open(encoding="utf-8") as file:
            unit.read_file(file)

        service = unit["Service"]
        self.assertEqual(service["User"], "ozo-meshtastic")
        self.assertEqual(service["Group"], "dialout")
        self.assertIn("ozo-meshtastic", service["SupplementaryGroups"].split())


if __name__ == "__main__":
    unittest.main()
