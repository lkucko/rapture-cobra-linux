#!/usr/bin/env bash
# Install the COBRA mouse tray indicator and cobra-ctl for the current user, and start it.
# Installs the udev rule first if it is missing (asks for sudo once).
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
source "$here/common.sh"

if [ ! -e "$UDEV_RULE" ]; then
    echo "Installing udev rule so your user can talk to the mouse receiver (needs sudo)..."
    sudo install -m644 "$here/70-rapture-cobra.rules" "$UDEV_RULE"
    sudo udevadm control --reload
    sudo udevadm trigger --subsystem-match=hidraw
fi

mkdir -p "$SHARE_DIR" "$BIN_DIR"
rm -f "$SHARE_DIR"/*.py                      # drop modules left by older versions
install -m644 "$here"/cobra_*.py "$SHARE_DIR"/
chmod 755 "$SHARE_DIR/cobra_battery.py" "$SHARE_DIR/cobra_ctl.py"
ln -sfn "$SHARE_DIR/cobra_battery.py" "$TRAY_BIN"
ln -sfn "$SHARE_DIR/cobra_ctl.py" "$CTL_BIN"

# App-grid launcher + icon, and the login autostart entry (unless turned off in Settings)
python3 "$SHARE_DIR/cobra_desktop.py" install "$here/cobra-battery.svg"

stop_indicator || true
nohup "$TRAY_BIN" --background >/dev/null 2>&1 &
echo "Installed. The indicator is running; open \"COBRA Mouse\" from your apps for Settings."
