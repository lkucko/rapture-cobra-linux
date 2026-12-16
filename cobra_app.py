"""The tray application: one running copy, the battery indicator and the Settings window.

Launching the app again (e.g. from its icon) doesn't start a second copy: the running
one opens its Settings window instead.
"""
from __future__ import annotations

import os
import sys
from dataclasses import replace

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gio, Gtk  # noqa: E402

from cobra_desktop import APP_ID, BACKGROUND_FLAG, set_autostart  # noqa: E402
from cobra_preferences import load_preferences, save_preferences  # noqa: E402
from cobra_settings_window import SettingsWindow  # noqa: E402
from cobra_tray import BatteryIndicator  # noqa: E402


class CobraApp(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID,
                         flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.preferences = load_preferences()
        self._indicator = None
        self._settings_window = None

    def do_startup(self):
        Gtk.Application.do_startup(self)
        self.hold()                      # keep running with no windows open
        self._indicator = BatteryIndicator(self)

    def do_command_line(self, command_line):
        if BACKGROUND_FLAG not in command_line.get_arguments()[1:]:
            self.show_settings()
        return 0

    def show_settings(self) -> None:
        if self._settings_window is None:
            self._settings_window = SettingsWindow(self)
            self._settings_window.connect("destroy", self._forget_settings_window)
            self._settings_window.update_status(self._indicator.status_text)
        self._settings_window.present()

    def _forget_settings_window(self, *_args) -> None:
        self._settings_window = None

    def update_preferences(self, **changes) -> None:
        previous = self.preferences
        self.preferences = replace(previous, **changes)
        save_preferences(self.preferences)
        if self.preferences.autostart != previous.autostart:
            set_autostart(self.preferences.autostart)
        self._indicator.refresh()

    def battery_status_changed(self, text: str) -> None:
        if self._settings_window is not None:
            self._settings_window.update_status(text)

    def restart(self) -> None:
        """Replace this process with a fresh copy; also picks up a newly installed version."""
        os.execv(sys.executable, [sys.executable, sys.argv[0], BACKGROUND_FLAG])


def main(argv: list[str]) -> int:
    return CobraApp().run(argv)
