"""App preferences (how the app behaves), separate from the mouse's own settings."""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, fields, replace

from cobra_settings import CONFIG_DIR

PREFERENCES_PATH = os.path.join(CONFIG_DIR, "preferences.json")
LOW_BATTERY_CHOICES = (10, 20, 30, 40)   # percent
LOW_BATTERY_REARM_MARGIN = 10            # warn again only after rising this far above


@dataclass(frozen=True)
class Preferences:
    autostart: bool = True
    show_percentage: bool = True
    low_battery_warning: bool = True
    low_battery_percent: int = 20


def load_preferences() -> Preferences:
    """Read saved preferences; anything missing or of the wrong type keeps its default."""
    defaults = Preferences()
    try:
        with open(PREFERENCES_PATH) as f:
            data = json.load(f)
    except (OSError, ValueError):
        return defaults
    if not isinstance(data, dict):
        return defaults
    saved = {f.name: data[f.name] for f in fields(Preferences)
             if type(data.get(f.name)) is type(getattr(defaults, f.name))}
    preferences = replace(defaults, **saved)
    if preferences.low_battery_percent not in LOW_BATTERY_CHOICES:
        preferences = replace(preferences, low_battery_percent=defaults.low_battery_percent)
    return preferences


def save_preferences(preferences: Preferences) -> None:
    os.makedirs(CONFIG_DIR, exist_ok=True)
    with open(PREFERENCES_PATH, "w") as f:
        json.dump(asdict(preferences), f, indent=2)
