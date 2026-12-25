#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Andy Lievertz
# This program is free software: you can redistribute it and/or modify it under the terms of the
# GNU General Public License as published by the Free Software Foundation, version 3.
# This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without
# even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details. You should have received a copy of the GNU General Public
# License along with this program. If not, see <https://www.gnu.org/licenses/>.
# Reverse install.sh. Run with sudo. Pass --purge to also delete /etc/ozo-meshtastic-tw (your config).
# The apt packages (python3, python3-venv, gpsd) are left installed; other software may depend on them.
set -euo pipefail
# OZO_MTW_ROOT prefixes every installed path; it is only for the automated tests and is empty otherwise.
ROOT="${OZO_MTW_ROOT:-}"
DEST="$ROOT/opt/ozo-meshtastic-tw"
CONF="$ROOT/etc/ozo-meshtastic-tw"
STATE="$ROOT/var/lib/ozo-meshtastic-tw"
UNIT_DIR="$ROOT/etc/systemd/system"
UNIT=ozo-meshtastic-tw.service
# Determine if OZO_MTW_ROOT is set; it is never needed for a real uninstall
if [ -n "$ROOT" ]; then
  # OZO_MTW_ROOT is set; warn that files are removed under it
  echo "Warning: OZO_MTW_ROOT is set, so files are removed under $ROOT, not the real system paths (it is only for the automated tests)." >&2
fi

# Control variable
PURGE=0
# Switch on the first argument: none keeps the config, --purge deletes it, anything else prints usage and exits 2
case "${1:-}" in
  "") ;;
  --purge) PURGE=1 ;;
  *) echo "Usage: $0 [--purge]" >&2; exit 2 ;;
esac

# Determine if the script is running as root
if [ "$(id -u)" -ne 0 ]; then
  # Not root; stop
  echo "Run this uninstaller as root, for example: sudo $0" >&2
  exit 1
fi

# Determine if systemd knows the unit
if systemctl list-unit-files "$UNIT" >/dev/null 2>&1; then
  # Unit is known; stop and disable it
  systemctl disable --now "$UNIT" 2>/dev/null || true
fi
# Remove the unit file and reload systemd
rm -f "$UNIT_DIR/$UNIT"
systemctl daemon-reload
systemctl reset-failed "$UNIT" 2>/dev/null || true

# Remove the code, the virtual environment, the version record and the state directory
rm -rf "$DEST" "$STATE"
# Determine if a kept config belongs to the service group, which userdel is about to delete
if [ "$PURGE" -eq 0 ] && [ -f "$CONF/config.json" ] && [ "$(stat -c %G "$CONF/config.json")" = "ozo-meshtastic" ]; then
  # Service group; give it to root so a later, unrelated group can't reuse its ID (install.sh gives it back)
  chgrp root "$CONF/config.json"
  echo "Changed the group of $CONF/config.json from ozo-meshtastic to root; install.sh changes it back."
fi
# Determine if the service user exists
if id ozo-meshtastic >/dev/null 2>&1; then
  # User exists; delete it
  userdel ozo-meshtastic
fi

# Determine if --purge was given
if [ "$PURGE" -eq 1 ]; then
  # Purge; delete the config folder
  rm -rf "$CONF"
  echo "Uninstalled, including $CONF."
else
  # No purge; keep the config folder
  echo "Uninstalled. Kept $CONF (re-run with --purge to delete it)."
fi
