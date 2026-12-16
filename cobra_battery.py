#!/usr/bin/env python3
"""Top-bar battery indicator for the Rapture COBRA wireless mouse (dongle 1d57:fa60).

Protocol (reverse-engineered from the vendor's Windows Config.exe):
the dongle's vendor HID interface sends an input report every ~3 s:

    03 01 40 <mode> <level>

    mode  : 01 = 2.4 GHz wireless, 00 = USB cable (charging)
    level : 1..10, shown as level*10 percent

Usage:
    cobra_battery.py          run the tray indicator
    cobra_battery.py --once   print the battery once and exit (for scripts)
"""
import os
import select
import subprocess
import sys
import time

VID, PID = 0x1D57, 0xFA60
REPORT_ID, MSG_BATTERY = 0x03, 0x40
STALE_AFTER = 15        # seconds without a report -> mouse asleep / off
RESCAN_EVERY = 5        # seconds between looking for the dongle when it's gone
LOW_PERCENT = 20        # notify once when the battery drops to this


def find_hidraw():
    """Return the /dev/hidraw* paths belonging to the dongle."""
    paths = []
    base = "/sys/class/hidraw"
    for name in sorted(os.listdir(base)) if os.path.isdir(base) else []:
        try:
            with open(f"{base}/{name}/device/uevent") as f:
                uevent = f.read()
        except OSError:
            continue
        if f"HID_ID=0003:{VID:08X}:{PID:08X}" in uevent:
            paths.append(f"/dev/{name}")
    return paths


def parse(report):
    """Return (percent, charging) for a battery report, else None."""
    if len(report) >= 5 and report[0] == REPORT_ID and report[2] == MSG_BATTERY:
        level = max(0, min(report[4], 10))
        return level * 10, report[3] == 0
    return None


def open_dongle():
    fds = []
    for path in find_hidraw():
        try:
            fds.append(os.open(path, os.O_RDONLY | os.O_NONBLOCK))
        except OSError:
            pass
    return fds


def once(timeout=8.0):
    paths = find_hidraw()
    if not paths:
        print("dongle not found", file=sys.stderr)
        return 2
    fds = open_dongle()
    if not fds:
        print("dongle found but not readable (is the udev rule installed?)", file=sys.stderr)
        return 3
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        ready, _, _ = select.select(fds, [], [], 0.5)
        for fd in ready:
            try:
                result = parse(os.read(fd, 64))
            except OSError:
                continue
            if result:
                pct, charging = result
                print(f"{pct}%" + (" (charging)" if charging else ""))
                return 0
    print("no battery report (mouse asleep or off?)", file=sys.stderr)
    return 1


def build_settings_menu(menu, Gtk, GLib):
    """Lighting / colour / brightness / speed / polling-rate submenus (via cobra_ctl)."""
    import threading
    sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
    import cobra_ctl as ctl

    lock = threading.Lock()
    current = ctl.load()
    building = True   # ignore "toggled" signals while the menu is being set up

    def apply(fn, **kw):
        """Run a cobra_ctl apply_* call in a thread; it takes ~2.5 s."""
        if building:
            return

        def work():
            with lock:
                try:
                    current.update(fn(**kw))
                except Exception as e:  # noqa: BLE001 - shown to the user
                    GLib.idle_add(lambda: subprocess.Popen(
                        ["notify-send", "-i", "dialog-error-symbolic",
                         "COBRA mouse", f"Could not apply setting: {e}"]) and False)
        threading.Thread(target=work, daemon=True).start()

    def radio_submenu(title, options, selected, on_pick):
        item = Gtk.MenuItem(label=title)
        sub = Gtk.Menu()
        group = None
        for label, value in options:
            r = Gtk.RadioMenuItem.new_with_label_from_widget(group, label)
            group = r
            r.set_active(value == selected)
            r.connect("toggled", lambda w, v=value: w.get_active() and on_pick(v))
            sub.append(r)
        item.set_submenu(sub)
        menu.append(item)

    mode_names = [("Off – best battery", "off"),
                  ("Static – one steady colour", "static"),
                  ("Breathing – colour fades in/out", "breathing"),
                  ("Neon – rainbow", "neon"),
                  ("Cycle breathing – rainbow fade", "cycle-breathing"),
                  ("Wave – moving rainbow", "wave"),
                  ("Marquee – running colours", "marquee")]
    radio_submenu("Lighting", mode_names, current["mode"],
                  lambda v: apply(ctl.apply_light, mode=v))

    def pick_color(_item):
        from gi.repository import Gdk
        dlg = Gtk.ColorChooserDialog(title="Mouse light colour")
        dlg.set_use_alpha(False)
        rgba = Gdk.RGBA()
        rgba.parse("#" + current["color"])
        dlg.set_rgba(rgba)
        if dlg.run() == Gtk.ResponseType.OK:
            c = dlg.get_rgba()
            hexcol = "%02x%02x%02x" % tuple(round(x * 255) for x in (c.red, c.green, c.blue))
            apply(ctl.apply_light, color=hexcol)
        dlg.destroy()

    color_item = Gtk.MenuItem(label="Colour… (Static / Breathing)")
    color_item.connect("activate", pick_color)
    menu.append(color_item)

    bright_levels = [("1 – dim, saves battery" if i == 1 else "8 – full" if i == 8 else str(i), i)
                     for i in range(1, 9)]
    radio_submenu("Brightness (Static only)", bright_levels, current["brightness"],
                  lambda v: apply(ctl.apply_light, brightness=v))
    radio_submenu("Effect speed (animated modes)", [(str(i), i) for i in range(1, 9)],
                  current["speed"], lambda v: apply(ctl.apply_light, speed=v))
    rate_hints = {125: "best battery", 250: "everyday", 500: "balanced", 1000: "gaming"}
    radio_submenu("Polling rate", [(f"{hz} Hz – {rate_hints[hz]}", hz) for hz in sorted(ctl.RATES)],
                  current["rate"], lambda v: apply(ctl.apply_rate, hz=v))
    building = False


HELP_TEXT = """<big><b>COBRA mouse settings</b></big>

The mouse can't report its settings, so the menu shows what was last applied from here.
Each change takes about 2.5 seconds to reach the mouse.

<b>Polling rate</b>
How often the mouse reports its position to the computer, per second.
  <b>125 Hz</b>  (every 8 ms) – office work and browsing; easiest on the battery
  <b>250 Hz</b>  (every 4 ms) – everyday use
  <b>500 Hz</b>  (every 2 ms) – a good all-round balance; smooth for most people
  <b>1000 Hz</b> (every 1 ms) – fast games, where every millisecond counts
Higher is slightly smoother but uses more battery. On a 60 Hz screen, most
people can't tell 500 Hz from 1000 Hz.

<b>Lighting</b>
  <b>Off</b> – LEDs off; likely the biggest single battery saver
  <b>Static</b> – one steady colour
  <b>Breathing</b> – one colour slowly fading in and out
  <b>Neon / Cycle breathing</b> – rainbow effects (Cycle breathing is the factory setting)
  <b>Wave / Marquee</b> – animated rainbow patterns moving along the LEDs

<b>Colour</b>
Used by Static and Breathing. The rainbow modes use their own colours.

<b>Brightness</b>
1 (dim) to 8 (full). Only affects Static; animated modes always run at full brightness.

<b>Effect speed</b>
How fast animated modes run, 1–8. It has no effect in Static or Off.

<b>Longest battery life</b>
Lighting → Off (or Static at brightness 1–2), and Polling rate → 125 or 250 Hz.

<b>Command line</b>
<tt>cobra-ctl light wave --speed 6 --direction left</tt>
<tt>cobra-ctl rate 500</tt>
<tt>cobra-battery --once</tt>   (print the battery level)
"""


def show_help(Gtk, _state={}):
    win = _state.get("win")
    if win is not None:
        win.present()
        return
    win = Gtk.Window(title="COBRA mouse – Help")
    win.set_default_size(560, 620)
    win.set_icon_name("input-mouse")
    label = Gtk.Label()
    label.set_markup(HELP_TEXT)
    label.set_xalign(0)
    label.set_yalign(0)
    label.set_line_wrap(True)
    label.set_selectable(True)
    for side in ("top", "bottom", "start", "end"):
        getattr(label, f"set_margin_{side}")(18)
    scroll = Gtk.ScrolledWindow()
    scroll.add(label)
    win.add(scroll)
    win.connect("destroy", lambda *_: _state.pop("win", None))
    _state["win"] = win
    win.show_all()


def run_indicator():
    import gi
    gi.require_version("Gtk", "3.0")
    try:                                    # Debian/Ubuntu ship the Ayatana fork
        gi.require_version("AyatanaAppIndicator3", "0.1")
        from gi.repository import AyatanaAppIndicator3 as AppIndicator3
    except (ValueError, ImportError):       # Fedora/Arch: classic libappindicator
        gi.require_version("AppIndicator3", "0.1")
        from gi.repository import AppIndicator3
    from gi.repository import GLib, Gtk

    state = {"fds": [], "watches": [], "pct": None, "charging": False,
             "last": 0.0, "warned": False}

    ind = AppIndicator3.Indicator.new(
        "cobra-battery", "input-mouse-symbolic",
        AppIndicator3.IndicatorCategory.HARDWARE)
    ind.set_status(AppIndicator3.IndicatorStatus.ACTIVE)
    ind.set_title("COBRA mouse battery")

    menu = Gtk.Menu()
    status_item = Gtk.MenuItem(label="Looking for mouse…")
    status_item.set_sensitive(False)
    menu.append(status_item)
    menu.append(Gtk.SeparatorMenuItem())
    build_settings_menu(menu, Gtk, GLib)
    menu.append(Gtk.SeparatorMenuItem())
    help_item = Gtk.MenuItem(label="Help…")
    help_item.connect("activate", lambda *_: show_help(Gtk))
    menu.append(help_item)
    quit_item = Gtk.MenuItem(label="Quit")
    quit_item.connect("activate", lambda *_: Gtk.main_quit())
    menu.append(quit_item)
    menu.show_all()
    ind.set_menu(menu)

    def show(icon, label, text):
        ind.set_icon_full(icon, text)
        ind.set_label(label, "100%")
        status_item.set_label(text)

    def refresh():
        if not state["fds"]:
            show("input-mouse-symbolic", "", "Mouse dongle not connected")
        elif state["pct"] is None:
            show("input-mouse-symbolic", "", "Waiting for mouse…")
        elif time.monotonic() - state["last"] > STALE_AFTER:
            show("battery-missing-symbolic", f"{state['pct']}%",
                 f"Mouse asleep — last seen at {state['pct']}%")
        else:
            pct, chg = state["pct"], state["charging"]
            suffix = ("-charged" if pct == 100 else "-charging") if chg else ""
            icon = f"battery-level-{pct}{suffix}-symbolic"
            show(icon, f"{pct}%",
                 f"COBRA mouse: {pct}%" + (" (charging via cable)" if chg else ""))

    def close_all():
        for w in state["watches"]:
            GLib.source_remove(w)
        for fd in state["fds"]:
            try:
                os.close(fd)
            except OSError:
                pass
        state["fds"], state["watches"] = [], []

    def on_data(fd, _cond):
        try:
            data = os.read(fd, 64)
        except BlockingIOError:
            return True
        except OSError:          # dongle unplugged
            close_all()
            refresh()
            return False
        result = parse(data)
        if result:
            state["pct"], state["charging"] = result
            state["last"] = time.monotonic()
            if state["pct"] <= LOW_PERCENT and not state["charging"]:
                if not state["warned"]:
                    state["warned"] = True
                    subprocess.Popen(["notify-send", "-i", "battery-caution-symbolic",
                                      "Mouse battery low",
                                      f"COBRA mouse is at {state['pct']}%"])
            elif state["pct"] > LOW_PERCENT + 10 or state["charging"]:
                state["warned"] = False
            refresh()
        return True

    def tick():
        if not state["fds"]:
            state["fds"] = open_dongle()
            state["watches"] = [
                GLib.io_add_watch(fd, GLib.PRIORITY_DEFAULT,
                                  GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR, on_data)
                for fd in state["fds"]]
        refresh()
        return True

    tick()
    GLib.timeout_add_seconds(RESCAN_EVERY, tick)
    Gtk.main()


if __name__ == "__main__":
    if "--once" in sys.argv:
        sys.exit(once())
    run_indicator()
