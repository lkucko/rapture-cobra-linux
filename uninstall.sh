#!/usr/bin/env bash
# Remove the COBRA mouse battery indicator installed by install.sh.
# Pass --udev to also remove the udev permission rule (asks for your sudo password).
set -uo pipefail

bin="$HOME/.local/bin/cobra-battery"
ctl="$HOME/.local/bin/cobra-ctl"
share="$HOME/.local/share/cobra-battery"
autostart="$HOME/.config/autostart/cobra-battery.desktop"
rule="/etc/udev/rules.d/70-rapture-cobra.rules"

if pkill -f '^python3 .*cobra[-_]battery' 2>/dev/null; then
    echo "Stopped the running indicator."
fi

for f in "$bin" "$ctl" "$autostart" "$share"; do
    if [ -e "$f" ] || [ -L "$f" ]; then
        rm -rf "$f" && echo "Removed $f"
    fi
done

if [ "${1:-}" = "--udev" ]; then
    if [ -e "$rule" ]; then
        sudo rm -f "$rule" \
            && sudo udevadm control --reload \
            && sudo udevadm trigger --subsystem-match=hidraw \
            && echo "Removed $rule"
    else
        echo "No udev rule at $rule"
    fi
elif [ -e "$rule" ]; then
    echo "Kept $rule (run with --udev to remove it too)."
fi

echo "Uninstalled. Saved light/polling settings are kept in ~/.config/cobra-battery/."
