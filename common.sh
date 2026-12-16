# Shared by install.sh and uninstall.sh (sourced, not run).

SHARE_DIR="$HOME/.local/share/cobra-battery"
BIN_DIR="$HOME/.local/bin"
TRAY_BIN="$BIN_DIR/cobra-battery"
CTL_BIN="$BIN_DIR/cobra-ctl"
AUTOSTART_FILE="$HOME/.config/autostart/cobra-battery.desktop"   # also in cobra_desktop.py
UDEV_RULE="/etc/udev/rules.d/70-rapture-cobra.rules"

# Stop the installed tray indicator only: the command line must be
# "<path/>python3[.x] $TRAY_BIN [args]", so scripts run from a checkout are left alone.
stop_indicator() {
    pkill -f "^([^ ]*/)?python3[.0-9]* $TRAY_BIN( |\$)"
}
