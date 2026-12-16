#!/usr/bin/env bash
# Install the COBRA mouse battery indicator for the current user and start it.
# Installs the udev rule first if it is missing (asks for sudo once).
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"

rule="/etc/udev/rules.d/70-rapture-cobra.rules"
if [ ! -e "$rule" ]; then
    echo "Installing udev rule so your user can talk to the mouse receiver (needs sudo)..."
    sudo install -m644 "$here/70-rapture-cobra.rules" "$rule"
    sudo udevadm control --reload
    sudo udevadm trigger --subsystem-match=hidraw
fi

share="$HOME/.local/share/cobra-battery"
install -Dm755 "$here/cobra_battery.py" "$share/cobra_battery.py"
install -Dm755 "$here/cobra_ctl.py" "$share/cobra_ctl.py"
mkdir -p "$HOME/.local/bin"
rm -f "$HOME/.local/bin/cobra-battery" "$HOME/.local/bin/cobra-ctl"
ln -s "$share/cobra_battery.py" "$HOME/.local/bin/cobra-battery"
ln -s "$share/cobra_ctl.py" "$HOME/.local/bin/cobra-ctl"

mkdir -p "$HOME/.config/autostart"
cat > "$HOME/.config/autostart/cobra-battery.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=COBRA Mouse Battery
Comment=Shows the Rapture COBRA mouse battery in the top bar
Exec=$HOME/.local/bin/cobra-battery
Icon=input-mouse
X-GNOME-Autostart-enabled=true
NoDisplay=false
EOF

pkill -f '^python3 .*cobra[-_]battery' 2>/dev/null || true
nohup "$HOME/.local/bin/cobra-battery" >/dev/null 2>&1 &
echo "Installed. The indicator is running and will start on every login."
