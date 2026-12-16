"""The settings last applied to the mouse, saved because the mouse can't report them."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, replace

from cobra_device import send_feature_reports
from cobra_protocol import (PROFILES, Color, Direction, LightSettings, Mode, PollingRate,
                            validate_level)

CONFIG_DIR = os.path.join(
    os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "cobra-battery")
CONFIG_PATH = os.path.join(CONFIG_DIR, "settings.json")


@dataclass(frozen=True)
class Settings:
    light: LightSettings = LightSettings()
    rate: PollingRate = PollingRate.HZ_1000

    def to_json_dict(self) -> dict:
        return {
            "mode": self.light.mode.cli_name,
            "color": self.light.color.to_hex(),
            "brightness": self.light.brightness,
            "speed": self.light.speed,
            "direction": self.light.direction.cli_name,
            "rate": self.rate.hz,
        }

    @classmethod
    def from_json_dict(cls, data: dict) -> Settings:
        """Build settings from saved JSON; anything missing or invalid keeps its default."""
        defaults = cls()

        def field(key, convert, default):
            try:
                return convert(data[key])
            except (KeyError, ValueError, TypeError):
                return default

        light = LightSettings(
            mode=field("mode", Mode.from_cli_name, defaults.light.mode),
            color=field("color", Color.from_hex, defaults.light.color),
            brightness=field("brightness", validate_level, defaults.light.brightness),
            speed=field("speed", validate_level, defaults.light.speed),
            direction=field("direction", Direction.from_cli_name, defaults.light.direction),
        )
        rate = field("rate", lambda hz: PollingRate.from_hz(int(hz)), defaults.rate)
        return cls(light=light, rate=rate)


def load_settings() -> Settings:
    try:
        with open(CONFIG_PATH) as f:
            return Settings.from_json_dict(json.load(f))
    except (OSError, ValueError, AttributeError):
        return Settings()


def save_settings(settings: Settings) -> None:
    os.makedirs(os.path.dirname(CONFIG_PATH), exist_ok=True)
    with open(CONFIG_PATH, "w") as f:
        json.dump(settings.to_json_dict(), f, indent=2)


def apply_light(**changes) -> Settings:
    """Merge lighting changes into the saved settings, send them to every profile, save."""
    settings = load_settings()
    light = replace(settings.light, **changes)
    send_feature_reports(light.report(profile) for profile in PROFILES)
    updated = replace(settings, light=light)
    save_settings(updated)
    return updated


def apply_rate(rate: PollingRate) -> Settings:
    """Send a polling rate to every profile, then save it."""
    send_feature_reports(rate.report(profile) for profile in PROFILES)
    updated = replace(load_settings(), rate=rate)
    save_settings(updated)
    return updated
