#!/usr/bin/env python3
"""Set lighting and polling rate on the Rapture COBRA wireless mouse (dongle 1d57:fa60).

Byte layouts reverse-engineered from the vendor's Windows Config.exe. They are the
exact HID feature reports that app sends; it never reads settings back from the mouse,
so neither can we - the last applied settings are remembered in a JSON file instead.

    polling : 06 09 <profile 1-5> <interval ms: 8|4|2|1> 00 00 00 00 00
    lighting: 05 0d <profile 1-5> <mode> <9-speed> <brightness> R G B 01 <direction> 00 00
    prelude : 0c 04 01 05   (sent first; selects profile 1, needed for writes to stick)

Each report needs ~400 ms before the next one, or the dongle drops it - the vendor
app sleeps the same amount. Writing all 5 profiles therefore takes ~2.5 s.

Usage examples:
    cobra_ctl.py light static --color 00ff00 --brightness 8
    cobra_ctl.py light breathing --color ff8800 --speed 3
    cobra_ctl.py light wave --speed 6 --direction left
    cobra_ctl.py light off
    cobra_ctl.py rate 500
    cobra_ctl.py show
"""
import argparse
import fcntl
import json
import os
import sys
import time

VID, PID = 0x1D57, 0xFA60
PROFILES = range(1, 6)
PRELUDE = [0x0C, 0x04, 0x01, 0x05]
GAP = 0.4   # seconds between reports
CONFIG = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")),
                      "cobra-battery", "settings.json")

MODES = {            # name -> mode byte (index in the vendor app's mode list)
    "off": 0,
    "static": 1,
    "breathing": 2,
    "neon": 3,
    "cycle-breathing": 4,
    "wave": 7,
    "marquee": 8,
}
COLOR_MODES = {"static", "breathing"}      # modes that use the chosen colour
FULL_BRIGHT_MODES = {2, 3, 4, 7, 8}       # the app always sends brightness 8 for these
RATES = {125: 8, 250: 4, 500: 2, 1000: 1}  # Hz -> report interval in ms

DEFAULTS = {"mode": "cycle-breathing", "color": "ff0000", "brightness": 8,
            "speed": 5, "direction": "right", "rate": 1000}


def _ioc_set_feature(length):
    return (3 << 30) | (length << 16) | (ord("H") << 8) | 0x06


def find_control_device():
    """Return the hidraw node of the dongle's vendor (feature-report) interface."""
    base = "/sys/class/hidraw"
    for name in sorted(os.listdir(base)):
        dev = f"{base}/{name}/device"
        try:
            with open(f"{dev}/uevent") as f:
                if f"HID_ID=0003:{VID:08X}:{PID:08X}" not in f.read():
                    continue
            with open(f"{dev}/report_descriptor", "rb") as f:
                desc = f.read()
        except OSError:
            continue
        if b"\x85\x05" in desc and b"\x85\x06" in desc and b"\xb1" in desc:
            return f"/dev/{name}"
    return None


def send(reports):
    path = find_control_device()
    if not path:
        raise RuntimeError("COBRA dongle not found - is it plugged in?")
    fd = os.open(path, os.O_RDWR)
    try:
        for rep in [PRELUDE, *reports]:
            buf = bytearray(rep)
            fcntl.ioctl(fd, _ioc_set_feature(len(buf)), buf)
            time.sleep(GAP)
    finally:
        os.close(fd)


def light_report(profile, mode, color, brightness, speed, direction):
    m = MODES[mode]
    r, g, b = bytes.fromhex(color)
    bright = 8 if m in FULL_BRIGHT_MODES else brightness
    return [0x05, 0x0D, profile, m, 9 - speed, bright, r, g, b,
            0x01, 1 if direction == "right" else 0, 0x00, 0x00]


def rate_report(profile, hz):
    return [0x06, 0x09, profile, RATES[hz], 0, 0, 0, 0, 0]


def load():
    try:
        with open(CONFIG) as f:
            return {**DEFAULTS, **json.load(f)}
    except (OSError, ValueError):
        return dict(DEFAULTS)


def save(settings):
    os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
    with open(CONFIG, "w") as f:
        json.dump(settings, f, indent=2)


def apply_light(**changes):
    """Merge changes into the saved settings, send lighting to all profiles, save."""
    s = {**load(), **{k: v for k, v in changes.items() if v is not None}}
    s["color"] = s["color"].lower().lstrip("#")
    if s["mode"] not in MODES or len(s["color"]) != 6:
        raise ValueError("bad mode or colour")
    if not (1 <= s["brightness"] <= 8 and 1 <= s["speed"] <= 8):
        raise ValueError("brightness and speed must be 1-8")
    send([light_report(p, s["mode"], s["color"], s["brightness"], s["speed"], s["direction"])
          for p in PROFILES])
    save(s)
    return s


def apply_rate(hz):
    if hz not in RATES:
        raise ValueError(f"rate must be one of {sorted(RATES)}")
    s = load()
    send([rate_report(p, hz) for p in PROFILES])
    s["rate"] = hz
    save(s)
    return s


def main():
    ap = argparse.ArgumentParser(description="Rapture COBRA lighting / polling rate")
    sub = ap.add_subparsers(dest="cmd", required=True)
    lp = sub.add_parser("light", help="set the lighting effect")
    lp.add_argument("mode", choices=list(MODES))
    lp.add_argument("--color", help="RRGGBB hex (static/breathing only)")
    lp.add_argument("--brightness", type=int, help="1-8 (static only)")
    lp.add_argument("--speed", type=int, help="1-8 (animated modes)")
    lp.add_argument("--direction", choices=["left", "right"], help="wave/marquee")
    rp = sub.add_parser("rate", help="set the polling rate")
    rp.add_argument("hz", type=int, choices=sorted(RATES))
    sub.add_parser("show", help="print the last applied settings")
    a = ap.parse_args()
    try:
        if a.cmd == "light":
            s = apply_light(mode=a.mode, color=a.color, brightness=a.brightness,
                            speed=a.speed, direction=a.direction)
        elif a.cmd == "rate":
            s = apply_rate(a.hz)
        else:
            s = load()
    except (RuntimeError, ValueError, OSError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    print(json.dumps(s))
    return 0


if __name__ == "__main__":
    sys.exit(main())
