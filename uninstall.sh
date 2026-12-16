#!/usr/bin/env bash
# Remove the COBRA mouse tray indicator and cobra-ctl installed by install.sh.
set -uo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
source "$here/common.sh"

usage() {
    echo "Usage: $0 [--udev]"
    echo "  --udev   also remove $UDEV_RULE (asks for sudo)"
}

remove_udev_rule=false
case "$#:${1:-}" in
    0:) ;;
    1:--udev) remove_udev_rule=true ;;
    1:-h | 1:--help) usage; exit 0 ;;
    *) usage >&2; exit 2 ;;
esac

if stop_indicator; then
    echo "Stopped the running indicator."
fi

if [ -f "$SHARE_DIR/cobra_desktop.py" ]; then
    python3 "$SHARE_DIR/cobra_desktop.py" remove && echo "Removed the app launcher, icon and autostart entry"
fi

for path in "$TRAY_BIN" "$CTL_BIN" "$AUTOSTART_FILE" "$SHARE_DIR"; do
    if [ -e "$path" ] || [ -L "$path" ]; then
        rm -rf "$path" && echo "Removed $path"
    fi
done

if $remove_udev_rule; then
    if [ -e "$UDEV_RULE" ]; then
        sudo rm -f "$UDEV_RULE" \
            && sudo udevadm control --reload \
            && sudo udevadm trigger --subsystem-match=hidraw \
            && echo "Removed $UDEV_RULE"
    else
        echo "No udev rule at $UDEV_RULE"
    fi
elif [ -e "$UDEV_RULE" ]; then
    echo "Kept $UDEV_RULE (run with --udev to remove it too)."
fi

echo "Uninstalled. Your saved settings and preferences are kept in ~/.config/cobra-battery/."
