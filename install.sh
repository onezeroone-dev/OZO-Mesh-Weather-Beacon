#!/usr/bin/env bash
# Install as a systemd service on Debian-based Linux. Run with sudo.
# Re-running it upgrades an existing install and keeps the existing config.
set -euo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)"
# OZO_MTW_ROOT prefixes every installed path; it is only for the automated tests and is empty otherwise.
ROOT="${OZO_MTW_ROOT:-}"
DEST="$ROOT/opt/ozo-meshtastic-tw"
CONF="$ROOT/etc/ozo-meshtastic-tw"
UNIT_DIR="$ROOT/etc/systemd/system"

# Determine if the script is running as root
if [ "$(id -u)" -ne 0 ]; then
  echo "Run this installer as root, for example: sudo $0" >&2
  exit 1
fi

apt-get update
apt-get install -y python3 python3-venv gpsd
id ozo-meshtastic >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin -G dialout ozo-meshtastic
install -d "$DEST" "$CONF"
install -m 0644 "$SRC/ozo_meshtastic_tw.py" "$SRC/check_radios.py" "$SRC/requirements.txt" "$DEST/"
python3 -m venv "$DEST/venv"
"$DEST/venv/bin/pip" install -r "$DEST/requirements.txt"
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
