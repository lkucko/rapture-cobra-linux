#!/usr/bin/env python3
"""Desktop integration: the app-grid launcher, its icon, and the login autostart entry.

Run by install.sh / uninstall.sh:
    cobra_desktop.py install ICON.svg   install launcher + icon; autostart per preferences
    cobra_desktop.py remove             remove launcher, icon and autostart entry
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys

from cobra_preferences import load_preferences

APP_ID = "io.github.lkucko.CobraBattery"
BACKGROUND_FLAG = "--background"          # start in the tray without opening a window

_DATA_HOME = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
_CONFIG_HOME = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
INSTALLED_COMMAND = os.path.expanduser("~/.local/bin/cobra-battery")   # see common.sh
LAUNCHER_PATH = os.path.join(_DATA_HOME, "applications", f"{APP_ID}.desktop")
ICON_PATH = os.path.join(_DATA_HOME, "icons", "hicolor", "scalable", "apps", f"{APP_ID}.svg")
AUTOSTART_PATH = os.path.join(_CONFIG_HOME, "autostart", "cobra-battery.desktop")


def _desktop_entry(command: str, extra: str = "") -> str:
    return f"""\
[Desktop Entry]
Type=Application
Name=COBRA Mouse
Comment=Battery, lighting and polling rate for the Rapture COBRA mouse
Exec={command}
Icon={APP_ID}
Keywords=mouse;battery;rapture;cobra;lighting;
{extra}"""


def _write(path: str, text: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


def _remove(path: str) -> None:
    try:
        os.remove(path)
    except FileNotFoundError:
        pass


def set_autostart(enabled: bool) -> None:
    """Add or remove the login autostart entry (it starts the app in the tray only)."""
    if enabled:
        _write(AUTOSTART_PATH, _desktop_entry(
            f"{INSTALLED_COMMAND} {BACKGROUND_FLAG}", "X-GNOME-Autostart-enabled=true\n"))
    else:
        _remove(AUTOSTART_PATH)


def install(icon_source: str) -> None:
    os.makedirs(os.path.dirname(ICON_PATH), exist_ok=True)
    shutil.copyfile(icon_source, ICON_PATH)
    _write(LAUNCHER_PATH, _desktop_entry(
        INSTALLED_COMMAND, "Categories=Utility;Settings;HardwareSettings;\nStartupNotify=true\n"))
    set_autostart(load_preferences().autostart)
    _refresh_desktop_caches()


def remove() -> None:
    for path in (LAUNCHER_PATH, ICON_PATH, AUTOSTART_PATH):
        _remove(path)
    _refresh_desktop_caches()


def _refresh_desktop_caches() -> None:
    """Best effort: make the launcher and icon show up without logging out."""
    for command in (["update-desktop-database", os.path.dirname(LAUNCHER_PATH)],
                    ["gtk-update-icon-cache", "-qtf", os.path.join(_DATA_HOME, "icons", "hicolor")]):
        try:
            subprocess.run(command, check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            pass


def main(argv: list[str]) -> int:
    if len(argv) == 3 and argv[1] == "install":
        install(argv[2])
    elif len(argv) == 2 and argv[1] == "remove":
        remove()
    else:
        print(__doc__, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
