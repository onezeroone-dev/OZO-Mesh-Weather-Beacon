# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Andy Lievertz
# This program is free software: you can redistribute it and/or modify it under the terms of the
# GNU General Public License as published by the Free Software Foundation, version 3.
# This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without
# even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details. You should have received a copy of the GNU General Public
# License along with this program. If not, see <https://www.gnu.org/licenses/>.
"""Tests for install.sh and uninstall.sh.

The scripts run under bash with every system command they call (apt-get, useradd, install, systemctl and
the rest) replaced by a stub that records its arguments, and with OZO_MTW_ROOT pointing at a temporary
folder, so nothing on the test machine is changed. Linux only: the scripts target Debian.
"""

import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = ("install.sh", "uninstall.sh")
STUBBED = (
    "id",
    "getent",
    "apt-get",
    "useradd",
    "userdel",
    "install",
    "python3",
    "runuser",
    "systemctl",
    "stat",
    "chgrp",
)

# Each stub logs its name and arguments; a few answer from environment variables the test sets. useradd copies
# Debian's: with the user's group already there and no -g, it refuses with status 9 (seen on Debian 13).
STUB = """#!/bin/sh
printf '%s\\n' "$(basename "$0") $*" >> "$STUB_LOG"
case "$(basename "$0")" in
  id) if [ "$1" = "-u" ]; then echo "$STUB_UID"; else exit "$STUB_USER_MISSING"; fi ;;
  getent) exit "$STUB_GROUP_MISSING" ;;
  useradd)
    case " $* " in
      *" -g "*) ;;
      *) if [ "$STUB_GROUP_MISSING" -eq 0 ]; then echo "useradd: group exists, use -g" >&2; exit 9; fi ;;
    esac ;;
  stat) echo "$STUB_STAT_GROUP" ;;
  runuser) exit "$STUB_RUNUSER_RC" ;;
  pip) if [ "$1" = "freeze" ]; then printf '%s\\n' "$STUB_FREEZE"; fi ;;
  systemctl) if [ "$1" = "list-unit-files" ]; then exit "$STUB_UNIT_MISSING"; fi ;;
esac
exit 0
"""

LINUX_BASH = sys.platform.startswith("linux") and shutil.which("bash") is not None


class ScriptTextTests(unittest.TestCase):
    def test_scripts_use_bash_strict_mode_and_lf_endings(self):
        for name in SCRIPTS:
            data = (REPO / name).read_bytes()
            with self.subTest(script=name):
                self.assertNotIn(b"\r", data, "shell scripts must keep LF line endings")
                self.assertTrue(data.startswith(b"#!/usr/bin/env bash\n"))
                self.assertIn(b"\nset -euo pipefail\n", data)

    def test_scripts_carry_the_licence_header(self):
        for name in SCRIPTS:
            lines = (REPO / name).read_text(encoding="utf-8").splitlines()
            with self.subTest(script=name):
                self.assertEqual(lines[1], "# SPDX-License-Identifier: GPL-3.0-only")
                self.assertEqual(lines[2], "# Copyright (C) 2026 Andy Lievertz")

    @unittest.skipUnless(shutil.which("shellcheck"), "shellcheck not installed")
    def test_shellcheck_clean(self):
        result = subprocess.run(["shellcheck", *SCRIPTS], check=False, cwd=REPO, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


@unittest.skipUnless(LINUX_BASH, "needs Linux and bash")
class ScriptBehaviourTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="ozo-mtw-test-"))
        self.addCleanup(shutil.rmtree, self.tmp)
        self.root = self.tmp / "root"
        self.bin = self.tmp / "bin"
        self.log = self.tmp / "calls.log"
        self.bin.mkdir()
        for name in STUBBED:
            self._executable(self.bin / name, STUB)
        # The venv's pip is called by path, so it needs a stub inside the fake root.
        self._executable(self.root / "opt/ozo-meshtastic-tw/venv/bin/pip", STUB)
        self.env = {
            "PATH": f"{self.bin}{os.pathsep}{os.environ.get('PATH', '/usr/bin:/bin')}",
            "OZO_MTW_ROOT": str(self.root),
            "STUB_LOG": str(self.log),
            "STUB_UID": "0",
            "STUB_USER_MISSING": "0",
            "STUB_GROUP_MISSING": "2",
            "STUB_STAT_GROUP": "ozo-meshtastic",
            "STUB_RUNUSER_RC": "0",
            "STUB_UNIT_MISSING": "0",
            "STUB_FREEZE": "meshtastic==2.7.0\nrequests==2.33.0",
        }

    def _executable(self, path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
        path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    def _run(self, script, *args, umask=-1, **env):
        # umask: the script's umask (-1 keeps the test process's own), so a mode the script must set itself
        # doesn't pass by luck of the default 022.
        result = subprocess.run(
            ["bash", str(REPO / script), *args],
            check=False,
            env={**self.env, **env},
            capture_output=True,
            text=True,
            umask=umask,
        )
        calls = self.log.read_text(encoding="utf-8").splitlines() if self.log.exists() else []
        return result, calls

    def _existing_config(self, mode=0o640):
        config = self.root / "etc/ozo-meshtastic-tw/config.json"
        config.parent.mkdir(parents=True)
        config.write_text('{"kept": true}', encoding="utf-8")
        config.chmod(mode)
        return config

    def test_scripts_warn_when_root_prefix_is_set(self):
        for script in SCRIPTS:
            with self.subTest(script=script):
                result, _ = self._run(script, STUB_UID="1000")
                self.assertIn("OZO_MTW_ROOT is set", result.stderr)
                # Unset, there is no warning; not root, the script stops before touching any path.
                result, _ = self._run(script, STUB_UID="1000", OZO_MTW_ROOT="")
                self.assertEqual(result.returncode, 1)
                self.assertNotIn("OZO_MTW_ROOT", result.stderr)

    def test_install_refuses_to_run_without_root(self):
        result, calls = self._run("install.sh", STUB_UID="1000")
        self.assertEqual(result.returncode, 1)
        self.assertIn("as root", result.stderr)
        self.assertFalse([c for c in calls if not c.startswith("id ")], "nothing may run before the root check")

    def test_uninstall_refuses_to_run_without_root(self):
        result, calls = self._run("uninstall.sh", STUB_UID="1000")
        self.assertEqual(result.returncode, 1)
        self.assertIn("as root", result.stderr)
        self.assertFalse([c for c in calls if not c.startswith("id ")], "nothing may run before the root check")

    def test_uninstall_rejects_unknown_argument_with_status_2(self):
        result, _ = self._run("uninstall.sh", "--bogus")
        self.assertEqual(result.returncode, 2)

    def test_fresh_install_installs_config_then_unit(self):
        result, calls = self._run("install.sh", STUB_USER_MISSING="1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(any(c.startswith("useradd --system") and "-G dialout ozo-meshtastic" in c for c in calls))
        config_installs = [c for c in calls if c.startswith("install -m 0640 -o root -g ozo-meshtastic")]
        self.assertEqual(len(config_installs), 1)
        self.assertTrue(config_installs[0].endswith("/etc/ozo-meshtastic-tw/config.json"))
        self.assertIn("systemctl enable ozo-meshtastic-tw.service", calls)
        self.assertFalse([c for c in calls if c.startswith("useradd") and " -g " in c])

    def test_install_upgrades_pip_before_the_requirements(self):
        # The venv starts with the system's bundled pip (Debian 13: 25.1.1, with known vulnerabilities), which
        # runs as root; upgrade it first so the dependency install, and the version record, use the current one.
        result, calls = self._run("install.sh")
        self.assertEqual(result.returncode, 0, result.stderr)
        pip_calls = [c for c in calls if c.startswith("pip install")]
        self.assertEqual(pip_calls[0], "pip install --upgrade pip")
        self.assertEqual(len(pip_calls), 2)
        self.assertIn("-r", pip_calls[1].split())

    def test_install_upgrades_requirements(self):
        # Re-running install.sh must pick up newer releases (security fixes) that requirements.txt allows.
        result, calls = self._run("install.sh")
        self.assertEqual(result.returncode, 0, result.stderr)
        pip_calls = [c for c in calls if c.startswith("pip install") and "-r" in c.split()]
        self.assertEqual(len(pip_calls), 1)
        self.assertIn("--upgrade", pip_calls[0].split())

    def test_reinstall_reuses_a_surviving_group(self):
        # userdel keeps the ozo-meshtastic group while it has other members; useradd must then be given -g.
        result, calls = self._run("install.sh", STUB_USER_MISSING="1", STUB_GROUP_MISSING="0")
        self.assertEqual(result.returncode, 0, result.stderr)
        useradds = [c for c in calls if c.startswith("useradd")]
        self.assertEqual(len(useradds), 1)
        self.assertIn("-g ozo-meshtastic -G dialout ozo-meshtastic", useradds[0])

    def test_upgrade_keeps_existing_config_and_user(self):
        self._existing_config()
        result, calls = self._run("install.sh")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse([c for c in calls if c.startswith("useradd")])
        self.assertFalse([c for c in calls if "config.json" in c and c.startswith(("install ", "chgrp "))])

    def test_reinstall_after_uninstall_restores_config_group(self):
        # uninstall.sh keeps the config but deletes the group; the re-created group may get another GID, and
        # the old GID may be unused (stat prints UNKNOWN) or reused by another group.
        config = self._existing_config()
        for old_group in ("UNKNOWN", "someothergroup"):
            with self.subTest(old_group=old_group):
                self.log.unlink(missing_ok=True)
                result, calls = self._run("install.sh", STUB_STAT_GROUP=old_group)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(f"chgrp ozo-meshtastic {config}", calls)

    def test_upgrade_leaves_a_readable_config_group_alone(self):
        self._existing_config()
        for group in ("ozo-meshtastic", "dialout"):
            with self.subTest(group=group):
                self.log.unlink(missing_ok=True)
                result, calls = self._run("install.sh", STUB_STAT_GROUP=group)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertFalse([c for c in calls if c.startswith("chgrp")])

    def test_upgrade_removes_other_users_access_to_the_config(self):
        # The config holds the location, an email address and any API key: other users lose all access (write
        # would let them change what is sent and where the key goes), and the installer says so. Owner and group
        # bits stay as they were.
        for before, after in (
            (0o644, 0o640),
            (0o604, 0o600),
            (0o664, 0o660),
            (0o646, 0o640),
            (0o607, 0o600),
            (0o642, 0o640),
            (0o641, 0o640),
        ):
            with self.subTest(mode=oct(before)):
                config = self._existing_config(mode=before)
                result, _ = self._run("install.sh")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(stat.S_IMODE(config.stat().st_mode), after)
                self.assertIn(f"Other users had access to {config}; removed it (chmod o-rwx)", result.stdout)
                shutil.rmtree(config.parent)

    def test_upgrade_leaves_a_private_config_mode_alone(self):
        config = self._existing_config(mode=0o640)
        result, _ = self._run("install.sh")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(stat.S_IMODE(config.stat().st_mode), 0o640)
        self.assertNotIn("Other users had access", result.stdout + result.stderr)

    def test_world_readable_config_after_uninstall_gets_both_repairs(self):
        # A config kept by uninstall.sh may have lost its group; both the group repair and the o-r repair apply.
        config = self._existing_config(mode=0o644)
        result, calls = self._run("install.sh", STUB_STAT_GROUP="UNKNOWN")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"chgrp ozo-meshtastic {config}", calls)
        self.assertEqual(stat.S_IMODE(config.stat().st_mode), 0o640)

    def _record(self, suffix=""):
        return self.root / f"opt/ozo-meshtastic-tw/requirements-installed.txt{suffix}"

    def test_install_records_the_installed_versions(self):
        record = self._record()
        # Readable by everyone, writable only by its owner (root on a real install), whatever root's umask is.
        for umask in (0o077, 0o000):
            with self.subTest(umask=oct(umask)):
                record.unlink(missing_ok=True)
                result, _ = self._run("install.sh", umask=umask)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(stat.S_IMODE(record.stat().st_mode), 0o644)
        self.log.unlink()
        record.unlink()
        result, calls = self._run("install.sh")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(record.read_text(encoding="utf-8"), "meshtastic==2.7.0\nrequests==2.33.0\n")
        # --all keeps pip itself in the record; pip runs as root, so its own fixes matter.
        self.assertIn("pip freeze --all", calls)
        pip_install = max(i for i, c in enumerate(calls) if c.startswith("pip install"))
        self.assertLess(pip_install, calls.index("pip freeze --all"))
        self.assertFalse(self._record(".previous").exists(), "a first install has nothing to compare")
        self.assertFalse(self._record(".new").exists())

    def test_install_record_replaces_a_world_writable_record(self):
        # Whatever mode an old record had, and whatever root's umask is, the new one is 0644 (not group- or
        # world-writable).
        record = self._record()
        record.parent.mkdir(parents=True, exist_ok=True)
        for umask in (0o077, 0o000):
            with self.subTest(umask=oct(umask)):
                record.write_text("old==1\n", encoding="utf-8")
                record.chmod(0o666)
                result, _ = self._run("install.sh", umask=umask, STUB_FREEZE="old==1")
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(stat.S_IMODE(record.stat().st_mode), 0o644)

    def test_upgrade_keeps_the_record_from_before_the_last_change(self):
        result, _ = self._run("install.sh", STUB_FREEZE="requests==2.33.0")
        self.assertEqual(result.returncode, 0, result.stderr)
        result, _ = self._run("install.sh", STUB_FREEZE="requests==2.34.0")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("The installed Python packages changed", result.stdout)
        self.assertEqual(self._record().read_text(encoding="utf-8"), "requests==2.34.0\n")
        self.assertEqual(self._record(".previous").read_text(encoding="utf-8"), "requests==2.33.0\n")
        # A re-run that changes nothing keeps .previous, so it still shows what the last upgrade changed.
        result, _ = self._run("install.sh", STUB_FREEZE="requests==2.34.0")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("packages changed", result.stdout)
        self.assertEqual(self._record(".previous").read_text(encoding="utf-8"), "requests==2.33.0\n")
        self.assertFalse(self._record(".new").exists())

    def test_failed_radio_check_does_not_install_unit(self):
        result, calls = self._run("install.sh", STUB_RUNUSER_RC="1")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Radio check failed", result.stderr)
        self.assertFalse([c for c in calls if c.startswith("systemctl") or "ozo-meshtastic-tw.service" in c])

    def test_uninstall_keeps_config_unless_purged(self):
        config = self._existing_config()
        state = self.root / "var/lib/ozo-meshtastic-tw"
        state.mkdir(parents=True)
        result, calls = self._run("uninstall.sh")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(config.exists())
        self.assertFalse(state.exists())
        self.assertIn("userdel ozo-meshtastic", calls)
        result, _ = self._run("uninstall.sh", "--purge")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(config.exists())

    def test_uninstall_gives_kept_config_to_root_before_deleting_the_group(self):
        # Otherwise the kept config keeps the deleted group's ID, which a later, unrelated group could reuse.
        config = self._existing_config()
        result, calls = self._run("uninstall.sh")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"chgrp root {config}", calls)
        self.assertLess(calls.index(f"chgrp root {config}"), calls.index("userdel ozo-meshtastic"))
        self.assertIn("to root", result.stdout)

    def test_uninstall_leaves_other_config_groups_and_purges_alone(self):
        self._existing_config()
        for args, group in (((), "dialout"), ((), "UNKNOWN"), (("--purge",), "ozo-meshtastic")):
            with self.subTest(args=args, group=group):
                self.log.unlink(missing_ok=True)
                result, calls = self._run("uninstall.sh", *args, STUB_STAT_GROUP=group)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertFalse([c for c in calls if c.startswith("chgrp")])

    def test_install_installs_the_listed_packages(self):
        result, calls = self._run("install.sh")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("apt-get install -y python3 python3-venv gpsd", calls)

    def test_fresh_install_copies_unit_before_reload_and_enable(self):
        result, calls = self._run("install.sh", STUB_USER_MISSING="1")
        self.assertEqual(result.returncode, 0, result.stderr)
        unit_copy = f"install -m 0644 {REPO}/systemd/ozo-meshtastic-tw.service {self.root}/etc/systemd/system/"
        self.assertIn(unit_copy, calls)
        self.assertLess(calls.index(unit_copy), calls.index("systemctl daemon-reload"))
        self.assertLess(
            calls.index("systemctl daemon-reload"), calls.index("systemctl enable ozo-meshtastic-tw.service")
        )

    def test_radio_check_runs_as_the_service_user(self):
        # As root, the check would hide the dialout permission problem it exists to find.
        result, calls = self._run("install.sh")
        self.assertEqual(result.returncode, 0, result.stderr)
        dest = f"{self.root}/opt/ozo-meshtastic-tw"
        expected = (
            f"runuser -u ozo-meshtastic -- {dest}/venv/bin/python {dest}/check_radios.py"
            f" --config {self.root}/etc/ozo-meshtastic-tw/config.json"
        )
        self.assertEqual([c for c in calls if c.startswith("runuser")], [expected])

    def test_uninstall_stops_and_disables_an_installed_service(self):
        result, calls = self._run("uninstall.sh")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("systemctl disable --now ozo-meshtastic-tw.service", calls)
        # With no unit file known to systemd, there is nothing to disable.
        self.log.unlink()
        result, calls = self._run("uninstall.sh", STUB_UNIT_MISSING="1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse([c for c in calls if c.startswith("systemctl disable")])


if __name__ == "__main__":
    unittest.main()
