#!/usr/bin/env python3
"""Rapture COBRA wireless mouse battery: top-bar indicator, or a one-off reading.

Usage:
    cobra_battery.py               start the tray indicator and open the Settings window
                                   (if it's already running, just open the Settings window)
    cobra_battery.py --background  start in the tray only (used at login)
    cobra_battery.py --once        print the battery level once and exit (for scripts)
"""
import os
import select
import sys
import time

from cobra_device import find_vendor_hidraw, open_report_stream, read_report
from cobra_protocol import parse_battery_report

ONCE_TIMEOUT_S = 8.0     # the mouse reports about every 3 s
SELECT_TIMEOUT_S = 0.5


def print_battery_once(timeout: float = ONCE_TIMEOUT_S) -> int:
    path = find_vendor_hidraw()
    if path is None:
        print("receiver not found", file=sys.stderr)
        return 2
    try:
        fd = open_report_stream(path)
    except OSError:
        print("receiver found but not readable (is the udev rule installed?)", file=sys.stderr)
        return 3
    deadline = time.monotonic() + timeout
    try:
        while time.monotonic() < deadline:
            ready, _, _ = select.select([fd], [], [], SELECT_TIMEOUT_S)
            if not ready:
                continue
            status = parse_battery_report(read_report(fd))
            if status:
                print(f"{status.percent}%" + (" (charging)" if status.charging else ""))
                return 0
    except OSError:
        print("receiver disconnected", file=sys.stderr)
        return 2
    finally:
        os.close(fd)
    print("no battery report (mouse asleep or off?)", file=sys.stderr)
    return 1


def main() -> int:
    if "--once" in sys.argv[1:]:
        return print_battery_once()
    from cobra_app import main as run_app     # GTK is only needed for the tray
    return run_app(sys.argv)


if __name__ == "__main__":
    sys.exit(main())
