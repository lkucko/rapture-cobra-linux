"""Top-bar battery indicator (AppIndicator) with the settings menu."""
from __future__ import annotations

import os
import time

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

from cobra_device import find_vendor_hidraw, open_report_stream, read_report  # noqa: E402
from cobra_preferences import LOW_BATTERY_REARM_MARGIN  # noqa: E402
from cobra_protocol import BatteryStatus, parse_battery_report  # noqa: E402
from cobra_settings_menu import HelpWindow, SettingsMenu, notify  # noqa: E402

STALE_AFTER_S = 15             # no report for this long -> mouse asleep or off
RESCAN_EVERY_S = 5             # how often to look for the receiver when it's gone
NO_RECEIVER_ICON = "input-mouse-symbolic"
ASLEEP_ICON = "battery-missing-symbolic"


def _load_appindicator():
    try:                                    # Debian/Ubuntu ship the Ayatana fork
        gi.require_version("AyatanaAppIndicator3", "0.1")
        from gi.repository import AyatanaAppIndicator3 as appindicator
    except (ValueError, ImportError):       # Fedora/Arch: classic libappindicator
        gi.require_version("AppIndicator3", "0.1")
        from gi.repository import AppIndicator3 as appindicator
    return appindicator


AppIndicator3 = _load_appindicator()


def battery_icon(status: BatteryStatus) -> str:
    if not status.charging:
        suffix = ""
    elif status.percent == 100:
        suffix = "-charged"            # Adwaita has no "100-charging" icon
    else:
        suffix = "-charging"
    return f"battery-level-{status.percent}{suffix}-symbolic"


class BatteryIndicator:
    """Top-bar icon and label that follow the receiver's battery reports.

    `app` is the CobraApp it belongs to: it provides the preferences and the
    Settings / Restart / Quit actions, and is told when the status text changes.
    """

    def __init__(self, app):
        self._app = app
        self._fd = None
        self._watch = None
        self._status = None
        self._last_report_at = 0.0
        self._low_battery_warned = False
        self.status_text = "Looking for mouse…"

        self._indicator = AppIndicator3.Indicator.new(
            "cobra-battery", NO_RECEIVER_ICON, AppIndicator3.IndicatorCategory.HARDWARE)
        self._indicator.set_status(AppIndicator3.IndicatorStatus.ACTIVE)
        self._indicator.set_title("COBRA mouse battery")
        self._indicator.set_menu(self._build_menu())

        self._connect()
        self.refresh()
        GLib.timeout_add_seconds(RESCAN_EVERY_S, self._on_timer)

    def _build_menu(self) -> Gtk.Menu:
        menu = Gtk.Menu()
        self._status_item = Gtk.MenuItem(label=self.status_text)
        self._status_item.set_sensitive(False)
        menu.append(self._status_item)
        menu.append(Gtk.SeparatorMenuItem())
        SettingsMenu(menu)
        menu.append(Gtk.SeparatorMenuItem())
        for label, action in (("Settings…", self._app.show_settings),
                              ("Help…", HelpWindow.show),
                              ("Restart", self._app.restart),
                              ("Quit", self._app.quit)):
            item = Gtk.MenuItem(label=label)
            item.connect("activate", lambda _item, run=action: run())
            menu.append(item)
        menu.show_all()
        return menu

    def _connect(self) -> None:
        """Start watching the receiver, if it's plugged in and readable."""
        path = find_vendor_hidraw()
        if path is None:
            return
        try:
            self._fd = open_report_stream(path)
        except OSError:
            return
        self._watch = GLib.io_add_watch(
            self._fd, GLib.PRIORITY_DEFAULT, GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR,
            self._on_readable)

    def _disconnect(self) -> None:
        if self._watch is not None:
            GLib.source_remove(self._watch)
            self._watch = None
        if self._fd is not None:
            try:
                os.close(self._fd)
            except OSError:
                pass
            self._fd = None

    def _on_readable(self, fd, _condition) -> bool:
        try:
            report = read_report(fd)
        except BlockingIOError:
            return True
        except OSError:
            report = b""
        if not report:                     # receiver unplugged
            self._watch = None             # returning False removes this watch
            self._disconnect()
            self.refresh()
            return False
        status = parse_battery_report(report)
        if status:
            self._status = status
            self._last_report_at = time.monotonic()
            self._warn_if_low(status)
            self.refresh()
        return True

    def _on_timer(self) -> bool:
        if self._fd is None:
            self._connect()
        self.refresh()
        return True

    def _warn_if_low(self, status: BatteryStatus) -> None:
        preferences = self._app.preferences
        threshold = preferences.low_battery_percent
        if status.charging or status.percent > threshold + LOW_BATTERY_REARM_MARGIN:
            self._low_battery_warned = False
        elif (preferences.low_battery_warning and status.percent <= threshold
              and not self._low_battery_warned):
            self._low_battery_warned = True
            notify("Mouse battery low", f"COBRA mouse is at {status.percent}%",
                   "battery-caution-symbolic")

    def refresh(self) -> None:
        status = self._status
        if self._fd is None:
            self._set_display(NO_RECEIVER_ICON, "", "Mouse receiver not connected")
        elif status is None:
            self._set_display(NO_RECEIVER_ICON, "", "Waiting for mouse…")
        elif time.monotonic() - self._last_report_at > STALE_AFTER_S:
            self._set_display(ASLEEP_ICON, f"{status.percent}%",
                              f"Mouse asleep — last seen at {status.percent}%")
        else:
            charging = " (charging via cable)" if status.charging else ""
            self._set_display(battery_icon(status), f"{status.percent}%",
                              f"COBRA mouse: {status.percent}%{charging}")

    def _set_display(self, icon: str, label: str, description: str) -> None:
        if not self._app.preferences.show_percentage:
            label = ""
        self._indicator.set_icon_full(icon, description)
        self._indicator.set_label(label, "100%")
        self._status_item.set_label(description)
        if description != self.status_text:
            self.status_text = description
            self._app.battery_status_changed(description)
