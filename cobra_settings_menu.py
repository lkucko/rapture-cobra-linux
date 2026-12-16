"""Tray-menu settings controls, the Help window, and desktop notifications."""
from __future__ import annotations

import html
import subprocess
import threading

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

from cobra_protocol import LEVELS, Color, Mode, PollingRate  # noqa: E402
from cobra_settings import apply_light, apply_rate, load_settings  # noqa: E402

COLOR_MODES = " / ".join(m.label for m in Mode if m.uses_color)
BRIGHTNESS_MODES = " / ".join(m.label for m in Mode if m.uses_brightness)
BRIGHTNESS_HINTS = {LEVELS[0]: "dim, saves battery", LEVELS[-1]: "full"}


def notify(title: str, body: str, icon: str = "input-mouse-symbolic") -> None:
    """Show a desktop notification; skip it quietly if notify-send isn't installed."""
    try:
        subprocess.Popen(["notify-send", "-i", icon, title, body])
    except OSError:
        pass


def _notify_error_from_idle(message: str) -> bool:
    notify("COBRA mouse", message, "dialog-error-symbolic")
    return False   # run once


class SettingsMenu:
    """Lighting, colour, brightness, speed and polling-rate submenus.

    Applying a change takes about 2.5 s, so it runs in a worker thread; a failure
    shows a notification.
    """

    def __init__(self, menu: Gtk.Menu):
        self._settings = load_settings()
        self._lock = threading.Lock()
        light = self._settings.light

        self._add_radio_submenu(
            menu, "Lighting", [(f"{m.label} – {m.hint}", m) for m in Mode], light.mode,
            lambda mode: self._apply(apply_light, mode=mode))

        color_item = Gtk.MenuItem(label=f"Colour… ({COLOR_MODES})")
        color_item.connect("activate", self._pick_color)
        menu.append(color_item)

        self._add_radio_submenu(
            menu, f"Brightness ({BRIGHTNESS_MODES} only)",
            [(f"{i} – {BRIGHTNESS_HINTS[i]}" if i in BRIGHTNESS_HINTS else str(i), i) for i in LEVELS],
            light.brightness, lambda level: self._apply(apply_light, brightness=level))
        self._add_radio_submenu(
            menu, "Effect speed (animated modes)", [(str(i), i) for i in LEVELS], light.speed,
            lambda level: self._apply(apply_light, speed=level))
        self._add_radio_submenu(
            menu, "Polling rate", [(f"{r.hz} Hz – {r.hint}", r) for r in PollingRate],
            self._settings.rate, lambda rate: self._apply(apply_rate, rate=rate))

    @staticmethod
    def _add_radio_submenu(menu, title, options, selected, on_pick):
        item = Gtk.MenuItem(label=title)
        submenu = Gtk.Menu()
        group = None
        for label, value in options:
            radio = Gtk.RadioMenuItem.new_with_label_from_widget(group, label)
            group = radio
            radio.set_active(value == selected)
            # connected after set_active, so building the menu sends nothing to the mouse
            radio.connect("toggled", lambda widget, v=value: widget.get_active() and on_pick(v))
            submenu.append(radio)
        item.set_submenu(submenu)
        menu.append(item)

    def _apply(self, apply_function, **change):
        def work():
            with self._lock:
                try:
                    self._settings = apply_function(**change)
                except Exception as error:  # noqa: BLE001 - reported to the user
                    GLib.idle_add(_notify_error_from_idle, f"Could not apply setting: {error}")
        threading.Thread(target=work, daemon=True).start()

    def _pick_color(self, _item):
        dialog = Gtk.ColorChooserDialog(title="Mouse light colour")
        dialog.set_use_alpha(False)
        current = Gdk.RGBA()
        current.parse("#" + self._settings.light.color.to_hex())
        dialog.set_rgba(current)
        if dialog.run() == Gtk.ResponseType.OK:
            rgba = dialog.get_rgba()
            color = Color(*(round(c * 255) for c in (rgba.red, rgba.green, rgba.blue)))
            self._apply(apply_light, color=color)
        dialog.destroy()


def help_markup() -> str:
    """Help text in Pango markup, built from the same tables as the menu."""
    escape = html.escape
    rates = "\n".join(f"  <b>{r.hz} Hz</b>  (every {r.interval_ms} ms) – {escape(r.description)}"
                      for r in PollingRate)
    modes = "\n".join(f"  <b>{escape(m.label)}</b> – {escape(m.description)}" for m in Mode)
    return f"""\
<big><b>COBRA mouse settings</b></big>

The mouse can't report its settings, so the menu shows what was last applied from here.
Each change takes about 2.5 seconds to reach the mouse.

<b>Polling rate</b>
How often the mouse reports its position to the computer, per second.
{rates}
Higher is slightly smoother but uses more battery. On a 60 Hz screen, most
people can't tell 500 Hz from 1000 Hz.

<b>Lighting</b>
{modes}

<b>Colour</b>
Used by {escape(COLOR_MODES)}. The other modes use their own colours.

<b>Brightness</b>
{LEVELS[0]} (dim) to {LEVELS[-1]} (full). Only affects {escape(BRIGHTNESS_MODES)}; animated modes always run at full brightness.

<b>Effect speed</b>
How fast animated modes run, {LEVELS[0]}–{LEVELS[-1]}. It has no effect on still modes.

<b>Longest battery life</b>
Lighting → Off (or Static at brightness 1–2), and Polling rate → 125 or 250 Hz.

<b>Command line</b>
<tt>cobra-ctl light wave --speed 6 --direction left</tt>
<tt>cobra-ctl rate 500</tt>
<tt>cobra-battery --once</tt>   (print the battery level)
"""


class HelpWindow:
    """A single Help window; asking again brings the open one to the front."""

    _window = None

    @classmethod
    def show(cls) -> None:
        if cls._window is not None:
            cls._window.present()
            return
        window = Gtk.Window(title="COBRA mouse – Help")
        window.set_default_size(560, 620)
        window.set_icon_name("input-mouse")
        label = Gtk.Label()
        label.set_markup(help_markup())
        label.set_xalign(0)
        label.set_yalign(0)
        label.set_line_wrap(True)
        label.set_selectable(True)
        for side in ("top", "bottom", "start", "end"):
            getattr(label, f"set_margin_{side}")(18)
        scroll = Gtk.ScrolledWindow()
        scroll.add(label)
        window.add(scroll)
        window.connect("destroy", cls._forget)
        cls._window = window
        window.show_all()

    @classmethod
    def _forget(cls, *_args) -> None:
        cls._window = None
