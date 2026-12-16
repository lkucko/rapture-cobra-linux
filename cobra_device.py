"""Find the COBRA receiver's vendor HID interface and exchange reports with it."""
from __future__ import annotations

import fcntl
import os
import time
from typing import Iterable

from cobra_protocol import PRELUDE_REPORT, PRODUCT_ID, VENDOR_ID

HIDRAW_SYSFS = "/sys/class/hidraw"
REPORT_DELAY_S = 0.4      # the receiver drops a report that follows another too quickly
MAX_REPORT_SIZE = 64

_HID_ID = f"HID_ID=0003:{VENDOR_ID:08X}:{PRODUCT_ID:08X}"
# "Report ID 5", "Report ID 6" and a Feature item: only the vendor interface declares them.
_VENDOR_DESCRIPTOR_MARKERS = (b"\x85\x05", b"\x85\x06", b"\xb1")


class ReceiverNotFound(RuntimeError):
    pass


def find_vendor_hidraw() -> str | None:
    """Return /dev/hidrawN of the receiver's vendor interface, or None if it isn't plugged in."""
    try:
        names = sorted(os.listdir(HIDRAW_SYSFS))
    except FileNotFoundError:
        return None
    for name in names:
        device_dir = f"{HIDRAW_SYSFS}/{name}/device"
        try:
            with open(f"{device_dir}/uevent") as f:
                uevent = f.read()
            with open(f"{device_dir}/report_descriptor", "rb") as f:
                descriptor = f.read()
        except OSError:
            continue
        if _HID_ID in uevent and all(m in descriptor for m in _VENDOR_DESCRIPTOR_MARKERS):
            return f"/dev/{name}"
    return None


def open_report_stream(path: str) -> int:
    """Open the interface for non-blocking reads of the reports the mouse sends."""
    return os.open(path, os.O_RDONLY | os.O_NONBLOCK)


def read_report(fd: int) -> bytes:
    return os.read(fd, MAX_REPORT_SIZE)


def send_feature_reports(reports: Iterable[bytes]) -> None:
    """Send the prelude, then each report, pausing after each as the vendor app does."""
    path = find_vendor_hidraw()
    if path is None:
        raise ReceiverNotFound("COBRA receiver not found - is it plugged in?")
    fd = os.open(path, os.O_RDWR)
    try:
        for report in (PRELUDE_REPORT, *reports):
            buffer = bytearray(report)
            fcntl.ioctl(fd, _hidiocsfeature(len(buffer)), buffer)
            time.sleep(REPORT_DELAY_S)
    finally:
        os.close(fd)


def _hidiocsfeature(length: int) -> int:
    """HIDIOCSFEATURE(length) from <linux/hidraw.h>."""
    return (3 << 30) | (length << 16) | (ord("H") << 8) | 0x06
