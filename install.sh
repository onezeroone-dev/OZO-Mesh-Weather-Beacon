#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Andy Lievertz
# This program is free software: you can redistribute it and/or modify it under the terms of the
# GNU General Public License as published by the Free Software Foundation, version 3.
# This program is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY; without
# even the implied warranty of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU
# General Public License for more details. You should have received a copy of the GNU General Public
# License along with this program. If not, see <https://www.gnu.org/licenses/>.
# Install as a systemd service on Debian-based Linux. Run with sudo.
# Re-running it upgrades an existing install and keeps the existing config.
set -euo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)"
# OZO_MTW_ROOT prefixes every installed path; it is only for the automated tests and is empty otherwise.
ROOT="${OZO_MTW_ROOT:-}"
DEST="$ROOT/opt/ozo-meshtastic-tw"
CONF="$ROOT/etc/ozo-meshtastic-tw"
UNIT_DIR="$ROOT/etc/systemd/system"
# Determine if OZO_MTW_ROOT is set; it is never needed for a real install
if [ -n "$ROOT" ]; then
  echo "Warning: OZO_MTW_ROOT is set, so files go under $ROOT, not the real system paths (it is only for the automated tests)." >&2
fi

# Determine if the script is running as root
if [ "$(id -u)" -ne 0 ]; then
  echo "Run this installer as root, for example: sudo $0" >&2
  exit 1
fi

apt-get update
apt-get install -y python3 python3-venv gpsd
# Determine if the service user exists
if ! id ozo-meshtastic >/dev/null 2>&1; then
  # Determine if the ozo-meshtastic group already exists. userdel keeps a user's group while the group has other
  # members, and useradd then refuses to create the user unless it is told to use that group.
  if getent group ozo-meshtastic >/dev/null; then
    useradd --system --no-create-home --shell /usr/sbin/nologin -g ozo-meshtastic -G dialout ozo-meshtastic
  else
    useradd --system --no-create-home --shell /usr/sbin/nologin -G dialout ozo-meshtastic
  fi
fi
install -d "$DEST" "$CONF"
install -m 0644 "$SRC/ozo_meshtastic_tw.py" "$SRC/check_radios.py" "$SRC/requirements.txt" "$DEST/"
python3 -m venv "$DEST/venv"
# pip first: the venv starts with the system's bundled pip, which is often older than PyPI's and has known
# vulnerabilities, and that pip runs as root for the next step.
"$DEST/venv/bin/pip" install --upgrade pip
# --upgrade: re-running the installer takes the newest versions requirements.txt allows, security fixes included.
"$DEST/venv/bin/pip" install --upgrade -r "$DEST/requirements.txt"
# Record the exact versions now in the venv (pip included), for pip-audit and to show what an upgrade changed.
# The record is root's and readable by everyone (it holds only package names and versions); the record from
# before the last change is kept beside it as .previous.
FREEZE="$DEST/requirements-installed.txt"
"$DEST/venv/bin/pip" freeze --all > "$FREEZE.new"
chmod 0644 "$FREEZE.new"
# Determine if this run changed the installed versions
if [ -f "$FREEZE" ] && ! cmp -s "$FREEZE" "$FREEZE.new"; then
  mv -f "$FREEZE" "$FREEZE.previous"
  echo "The installed Python packages changed; the old list is in $FREEZE.previous."
fi
mv -f "$FREEZE.new" "$FREEZE"
# Determine if a config already exists
if [ ! -f "$CONF/config.json" ]; then
  install -m 0640 -o root -g ozo-meshtastic "$SRC/config.example.json" "$CONF/config.json"
else
  # Determine if the service can still read the config through its group. A config kept by uninstall.sh
  # keeps the deleted group's ID, which a re-created ozo-meshtastic group may not get back (the ID may be
  # unused, or reused by another group); give it back to the service group.
  CONF_GROUP="$(stat -c %G "$CONF/config.json")"
  if [ "$CONF_GROUP" != "ozo-meshtastic" ] && [ "$CONF_GROUP" != "dialout" ]; then
    chgrp ozo-meshtastic "$CONF/config.json"
    echo "Changed the group of $CONF/config.json from $CONF_GROUP to ozo-meshtastic so the service can read it."
  fi
  # Determine if other users have any access to the config (it holds the location, an email address and any API
  # key; write access would let them change what the service sends and where the key goes)
  if [ -n "$(find "$CONF/config.json" -maxdepth 0 -perm /o=rwx)" ]; then
    chmod o-rwx "$CONF/config.json"
    echo "Other users had access to $CONF/config.json; removed it (chmod o-rwx)."
  fi
fi
# Verify GPS and LoRa access as the service user; abort before installing the service if it fails.
if ! runuser -u ozo-meshtastic -- "$DEST/venv/bin/python" "$DEST/check_radios.py" --config "$CONF/config.json"; then
  echo "Radio check failed; the service was not installed. Fix the problem (see above) and re-run." >&2
  exit 1
fi
install -m 0644 "$SRC/systemd/ozo-meshtastic-tw.service" "$UNIT_DIR/"
systemctl daemon-reload
systemctl enable ozo-meshtastic-tw.service
echo "Edit $CONF/config.json, then: systemctl start ozo-meshtastic-tw"
echo "To run the full check: sudo -u ozo-meshtastic $DEST/venv/bin/python $DEST/ozo_meshtastic_tw.py --config $CONF/config.json --check"
