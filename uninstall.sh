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
  echo "Warning: OZO_MTW_ROOT is set, so files are removed under $ROOT, not the real system paths (it is only for the automated tests)." >&2
fi

PURGE=0
case "${1:-}" in
  "") ;;
  --purge) PURGE=1 ;;
  *) echo "Usage: $0 [--purge]" >&2; exit 2 ;;
esac

# Determine if the script is running as root
if [ "$(id -u)" -ne 0 ]; then
  echo "Run this uninstaller as root, for example: sudo $0" >&2
  exit 1
fi

if systemctl list-unit-files "$UNIT" >/dev/null 2>&1; then
  systemctl disable --now "$UNIT" 2>/dev/null || true
fi
rm -f "$UNIT_DIR/$UNIT"
systemctl daemon-reload
systemctl reset-failed "$UNIT" 2>/dev/null || true

rm -rf "$DEST" "$STATE"
# Determine if a kept config belongs to the service group, which userdel is about to delete. Give it to root
# so it isn't left with a group ID that a later, unrelated group could reuse; install.sh gives it back.
if [ "$PURGE" -eq 0 ] && [ -f "$CONF/config.json" ] && [ "$(stat -c %G "$CONF/config.json")" = "ozo-meshtastic" ]; then
  chgrp root "$CONF/config.json"
  echo "Changed the group of $CONF/config.json from ozo-meshtastic to root; install.sh changes it back."
fi
if id ozo-meshtastic >/dev/null 2>&1; then
  userdel ozo-meshtastic
fi

if [ "$PURGE" -eq 1 ]; then
  rm -rf "$CONF"
  echo "Uninstalled, including $CONF."
else
  echo "Uninstalled. Kept $CONF (re-run with --purge to delete it)."
fi
