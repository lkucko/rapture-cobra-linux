"""Rapture COBRA HID protocol: settings types, report encoding and parsing.

Pure data and functions only; device access lives in cobra_device.py.
The byte layouts are documented in PROTOCOL.md.
"""
from __future__ import annotations

import string
from dataclasses import dataclass
from enum import Enum

VENDOR_ID, PRODUCT_ID = 0x1D57, 0xFA60   # the 2.4 GHz receiver
PROFILES = range(1, 6)                   # the mouse's onboard profiles 1-5
LEVELS = range(1, 9)                     # brightness and effect speed, as in the vendor app
FULL_BRIGHTNESS = LEVELS[-1]

BATTERY_REPORT_ID = 0x03
BATTERY_MESSAGE = 0x40
MAX_BATTERY_LEVEL = 10                   # the mouse reports 1-10; shown as level x 10 %

PRELUDE_REPORT = bytes([0x0C, 0x04, 0x01, 0x05])   # sent before any settings write
LIGHT_REPORT_ID, LIGHT_REPORT_LENGTH = 0x05, 0x0D
LIGHT_UNKNOWN_FLAG = 0x01                # always 1 in the vendor app; meaning unknown
RATE_REPORT_ID, RATE_REPORT_LENGTH = 0x06, 0x09


class _NamedChoice:
    """Enum mixin: names as used on the command line and in the settings file."""

    @property
    def cli_name(self) -> str:
        return self.name.lower().replace("_", "-")

    @classmethod
    def from_cli_name(cls, name: str):
        return cls[name.upper().replace("-", "_")]


class Mode(_NamedChoice, Enum):
    """Lighting effects: (mode byte, label, menu hint, help text, uses colour, animated)."""

    OFF = (0, "Off", "best battery",
           "LEDs off; likely the biggest single battery saver", False, False)
    STATIC = (1, "Static", "one steady colour",
              "one steady colour", True, False)
    BREATHING = (2, "Breathing", "colour fades in/out",
                 "one colour slowly fading in and out", True, True)
    NEON = (3, "Neon", "rainbow",
            "rainbow colours shifting across the LEDs", False, True)
    CYCLE_BREATHING = (4, "Cycle breathing", "rainbow fade",
                       "fading through the rainbow (the factory setting)", False, True)
    WAVE = (7, "Wave", "moving rainbow",
            "a rainbow pattern moving along the LEDs", False, True)
    MARQUEE = (8, "Marquee", "running colours",
               "colours running along the LEDs", False, True)

    def __init__(self, code, label, hint, description, uses_color, animated):
        self.code = code
        self.label = label
        self.hint = hint
        self.description = description
        self.uses_color = uses_color
        self.animated = animated

    @property
    def uses_brightness(self) -> bool:
        """Only still, lit modes honour brightness; animated ones always run at full."""
        return not self.animated and self is not Mode.OFF


class Direction(_NamedChoice, Enum):
    """Direction of the Wave and Marquee effects (the report byte)."""

    LEFT = 0
    RIGHT = 1


class PollingRate(Enum):
    """(Hz, report interval in ms, menu hint, help text)."""

    HZ_125 = (125, 8, "best battery", "office work and browsing; easiest on the battery")
    HZ_250 = (250, 4, "everyday", "everyday use")
    HZ_500 = (500, 2, "balanced", "a good all-round balance; smooth for most people")
    HZ_1000 = (1000, 1, "gaming", "fast games, where every millisecond counts")

    def __init__(self, hz, interval_ms, hint, description):
        self.hz = hz
        self.interval_ms = interval_ms
        self.hint = hint
        self.description = description

    @classmethod
    def from_hz(cls, hz: int) -> PollingRate:
        for rate in cls:
            if rate.hz == hz:
                return rate
        raise ValueError(f"polling rate must be one of {[r.hz for r in cls]}, got {hz}")

    def report(self, profile: int) -> bytes:
        header = bytes([RATE_REPORT_ID, RATE_REPORT_LENGTH, profile, self.interval_ms])
        return header.ljust(RATE_REPORT_LENGTH, b"\0")


def validate_level(value: int) -> int:
    """Check a brightness or speed value; return it as an int."""
    level = int(value)
    if level not in LEVELS:
        raise ValueError(f"must be {LEVELS[0]}-{LEVELS[-1]}, got {value}")
    return level


@dataclass(frozen=True)
class Color:
    red: int
    green: int
    blue: int

    def __post_init__(self):
        if not all(0 <= c <= 255 for c in (self.red, self.green, self.blue)):
            raise ValueError("colour components must be 0-255")

    @classmethod
    def from_hex(cls, text: str) -> Color:
        digits = text.strip().lstrip("#")
        if len(digits) != 6 or not all(c in string.hexdigits for c in digits):
            raise ValueError(f"colour must be RRGGBB hex, got {text!r}")
        return cls(*bytes.fromhex(digits))

    def to_hex(self) -> str:
        return f"{self.red:02x}{self.green:02x}{self.blue:02x}"


@dataclass(frozen=True)
class LightSettings:
    mode: Mode = Mode.CYCLE_BREATHING
    color: Color = Color(0xFF, 0x00, 0x00)
    brightness: int = FULL_BRIGHTNESS
    speed: int = 5
    direction: Direction = Direction.RIGHT

    def __post_init__(self):
        validate_level(self.brightness)
        validate_level(self.speed)

    def report(self, profile: int) -> bytes:
        brightness = FULL_BRIGHTNESS if self.mode.animated else self.brightness
        inverted_speed = LEVELS[-1] + 1 - self.speed   # the vendor app sends 9 - speed
        return bytes([LIGHT_REPORT_ID, LIGHT_REPORT_LENGTH, profile, self.mode.code,
                      inverted_speed, brightness,
                      self.color.red, self.color.green, self.color.blue,
                      LIGHT_UNKNOWN_FLAG, self.direction.value, 0x00, 0x00])


@dataclass(frozen=True)
class BatteryStatus:
    percent: int
    charging: bool   # True while the mouse is on the USB cable


def parse_battery_report(report: bytes) -> BatteryStatus | None:
    """Decode `03 ?? 40 <mode> <level>`; return None for any other report.

    Byte 1 is not checked: it has been seen as both 01 and 00, and the vendor app
    ignores it too.
    """
    if len(report) < 5 or report[0] != BATTERY_REPORT_ID or report[2] != BATTERY_MESSAGE:
        return None
    level = min(report[4], MAX_BATTERY_LEVEL)
    return BatteryStatus(percent=level * 10, charging=report[3] == 0)
