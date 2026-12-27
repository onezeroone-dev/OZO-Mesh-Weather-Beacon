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
# Get the folder this script is in, which holds the release's files
SRC="$(cd "$(dirname "$0")" && pwd)"
# OZO_MTW_ROOT prefixes every installed path; it is only for the automated tests and is empty otherwise.
ROOT="${OZO_MTW_ROOT:-}"
DEST="$ROOT/opt/ozo-meshtastic-tw"
CONF="$ROOT/etc/ozo-meshtastic-tw"
UNIT_DIR="$ROOT/etc/systemd/system"
# Determine if OZO_MTW_ROOT is set; it is never needed for a real install
if [ -n "$ROOT" ]; then
  # OZO_MTW_ROOT is set; warn that files go under it
  echo "Warning: OZO_MTW_ROOT is set, so files go under $ROOT, not the real system paths (it is only for the automated tests)." >&2
fi

# Determine if the script is running as root
if [ "$(id -u)" -ne 0 ]; then
  # Not root; stop
  echo "Run this installer as root, for example: sudo $0" >&2
  exit 1
fi

# Install the system packages the service needs
apt-get update
apt-get install -y python3 python3-venv gpsd
# Determine if the service user exists
if ! id ozo-meshtastic >/dev/null 2>&1; then
  # User does not exist; determine if its group survived (userdel keeps a group with other members, so useradd needs -g)
  if getent group ozo-meshtastic >/dev/null; then
    # Group exists; create the user with that group as its primary group
    useradd --system --no-create-home --shell /usr/sbin/nologin -g ozo-meshtastic -G dialout ozo-meshtastic
  else
    # Group does not exist; create the user and its group
    useradd --system --no-create-home --shell /usr/sbin/nologin -G dialout ozo-meshtastic
  fi
fi
# Use the usual umask from here on; under a stricter one the service user could not read the virtual environment
umask 022
# Create the code and config folders; mkdir leaves an existing folder's mode alone, so one the operator tightened stays tight
mkdir -p "$DEST" "$CONF"
# Remove write access for group and others, which an existing folder may have; root runs pip inside $DEST
chmod go-w "$DEST" "$CONF"
# Determine if a venv already exists
if [ -d "$DEST/venv" ]; then
  # Venv exists; remove write access for group and others inside it too, before root runs its Python and pip; skip links
  find "$DEST/venv" ! -type l -perm /022 -exec chmod go-w {} +
fi
# Copy the code and create the virtual environment
install -m 0644 "$SRC/ozo_meshtastic_tw.py" "$SRC/check_radios.py" "$SRC/requirements.txt" "$DEST/"
python3 -m venv "$DEST/venv"
# Upgrade pip first; the venv's bundled pip is often older than PyPI's, with known vulnerabilities, and runs as root next
"$DEST/venv/bin/pip" install --upgrade pip
# Install the dependencies; --upgrade takes the newest versions requirements.txt allows, security fixes included
"$DEST/venv/bin/pip" install --upgrade -r "$DEST/requirements.txt"
# Repair a venv made under a stricter umask; skip links, which lead to the system's Python, and the operator's own groups
find "$DEST/venv" ! -type l -group "$(id -g)" -exec chmod go+rX {} +
# Record the exact versions now in the venv (pip included), for pip-audit and to show what an upgrade changed
FREEZE="$DEST/requirements-installed.txt"
"$DEST/venv/bin/pip" freeze --all > "$FREEZE.new"
# Make the record readable by everyone; it holds only package names and versions
chmod 0644 "$FREEZE.new"
# Determine if this run changed the installed versions
if [ -f "$FREEZE" ] && ! cmp -s "$FREEZE" "$FREEZE.new"; then
  # Versions changed; keep the old record as .previous and say so
  mv -f "$FREEZE" "$FREEZE.previous"
  echo "The installed Python packages changed; the old list is in $FREEZE.previous."
fi
# Put the new record in place
mv -f "$FREEZE.new" "$FREEZE"
# Determine if a config already exists
if [ ! -f "$CONF/config.json" ]; then
  # No config; install the example, readable by the service group only
  install -m 0640 -o root -g ozo-meshtastic "$SRC/config.example.json" "$CONF/config.json"
else
  # Config exists; determine if the service has lost group access (a kept config may be root's, or an old group ID's)
  CONF_GROUP="$(stat -c %G "$CONF/config.json")"
  if [ "$CONF_GROUP" != "ozo-meshtastic" ] && [ "$CONF_GROUP" != "dialout" ]; then
    # Wrong group; give the config back to the service group and say so
    chgrp ozo-meshtastic "$CONF/config.json"
    echo "Changed the group of $CONF/config.json from $CONF_GROUP to ozo-meshtastic so the service can read it."
  fi
  # Determine if other users have any access to the config (it holds the location, an email address and any API key)
  if [ -n "$(find "$CONF/config.json" -maxdepth 0 -perm /o=rwx)" ]; then
    # Other users have access; remove it (write access would let them change what is sent and where the key goes)
    chmod o-rwx "$CONF/config.json"
    echo "Other users had access to $CONF/config.json; removed it (chmod o-rwx)."
  fi
fi
# Determine if the GPS and LoRa check fails as the service user
if ! runuser -u ozo-meshtastic -- "$DEST/venv/bin/python" "$DEST/check_radios.py" --config "$CONF/config.json"; then
  # Check failed; determine if the service user can run Python and read the check and the config
  if runuser -u ozo-meshtastic -- test -x "$DEST/venv/bin/python" -a -r "$DEST/check_radios.py" -a -r "$CONF/config.json"; then
    # Service user has access, so the check itself failed
    echo "Radio check failed; the service was not installed. Fix the problem (see above) and re-run." >&2
  else
    # Service user is locked out, for example by a folder mode of 0700; say how to see the permissions
    echo "The service user ozo-meshtastic can't read or run its files; the service was not installed. Fix the permissions and re-run. To see them: sudo namei -l $DEST/venv/bin/python $DEST/check_radios.py $CONF/config.json" >&2
  fi
  # Stop before installing the service
  exit 1
fi
# Install and enable the unit; it is not started
install -m 0644 "$SRC/systemd/ozo-meshtastic-tw.service" "$UNIT_DIR/"
systemctl daemon-reload
systemctl enable ozo-meshtastic-tw.service
# Tell the operator what to do next
echo "Edit $CONF/config.json, then: systemctl start ozo-meshtastic-tw"
echo "To run the full check: sudo -u ozo-meshtastic $DEST/venv/bin/python $DEST/ozo_meshtastic_tw.py --config $CONF/config.json --check"
