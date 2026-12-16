"""The Settings window: autostart, the top-bar label and the low-battery warning."""
from __future__ import annotations

import html

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402

from cobra_desktop import APP_ID  # noqa: E402
from cobra_preferences import LOW_BATTERY_CHOICES  # noqa: E402
from cobra_settings_menu import HelpWindow  # noqa: E402

MARGIN = 18


def _heading(text: str) -> Gtk.Label:
    label = Gtk.Label(xalign=0)
    label.set_markup(f"<b>{html.escape(text)}</b>")
    label.set_margin_top(12)
    return label


class SettingsWindow(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="COBRA Mouse – Settings")
        self._app = app
        self.set_icon_name(APP_ID)
        self.set_default_size(440, -1)
        self.set_resizable(False)
        preferences = app.preferences

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        for side in ("top", "bottom", "start", "end"):
            getattr(content, f"set_margin_{side}")(MARGIN)

        self._status_label = Gtk.Label(xalign=0)
        content.add(self._status_label)

        content.add(_heading("General"))
        content.add(self._preference_checkbox(
            "Start automatically when I log in", "autostart", preferences.autostart))
        content.add(self._preference_checkbox(
            "Show the battery percentage next to the icon", "show_percentage",
            preferences.show_percentage))

        content.add(_heading("Low battery"))
        warning = self._preference_checkbox(
            "Show a notification when the battery is low", "low_battery_warning",
            preferences.low_battery_warning)
        content.add(warning)
        threshold_row = self._threshold_row(preferences.low_battery_percent)
        threshold_row.set_sensitive(preferences.low_battery_warning)
        warning.connect("toggled", lambda box: threshold_row.set_sensitive(box.get_active()))
        content.add(threshold_row)

        content.add(_heading("Mouse"))
        note = Gtk.Label(label="Lighting, colour and polling rate are in the tray icon's menu.",
                         xalign=0)
        note.set_line_wrap(True)
        note.get_style_context().add_class("dim-label")
        content.add(note)

        content.add(self._buttons())
        self.add(content)
        self.show_all()

    def update_status(self, text: str) -> None:
        self._status_label.set_markup(f"<big><b>{html.escape(text)}</b></big>")

    def _preference_checkbox(self, label: str, preference: str, active: bool) -> Gtk.CheckButton:
        box = Gtk.CheckButton(label=label)
        box.set_active(active)
        box.connect("toggled", lambda b: self._app.update_preferences(**{preference: b.get_active()}))
        return box

    def _threshold_row(self, selected_percent: int) -> Gtk.Box:
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        row.set_margin_start(24)
        row.add(Gtk.Label(label="Warn at"))
        choices = Gtk.ComboBoxText()
        for percent in LOW_BATTERY_CHOICES:
            choices.append(str(percent), f"{percent}%")
        choices.set_active_id(str(selected_percent))
        choices.connect("changed", lambda combo: self._app.update_preferences(
            low_battery_percent=int(combo.get_active_id())))
        row.add(choices)
        return row

    def _buttons(self) -> Gtk.Box:
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        row.set_margin_top(18)
        row.set_halign(Gtk.Align.END)
        help_button = Gtk.Button(label="Help")
        help_button.connect("clicked", lambda *_: HelpWindow.show())
        close_button = Gtk.Button(label="Close")
        close_button.connect("clicked", lambda *_: self.destroy())
        row.add(help_button)
        row.add(close_button)
        return row
