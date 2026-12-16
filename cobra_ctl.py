#!/usr/bin/env python3
"""Set lighting and polling rate on the Rapture COBRA wireless mouse.

Examples:
    cobra_ctl.py light static --color 00ff00 --brightness 8
    cobra_ctl.py light breathing --color ff8800 --speed 3
    cobra_ctl.py light wave --speed 6 --direction left
    cobra_ctl.py light off
    cobra_ctl.py rate 500
    cobra_ctl.py show
"""
import argparse
import json
import sys

from cobra_device import ReceiverNotFound
from cobra_protocol import LEVELS, Color, Direction, Mode, PollingRate
from cobra_settings import Settings, apply_light, apply_rate, load_settings

LEVEL_METAVAR = f"{LEVELS[0]}-{LEVELS[-1]}"


def color_argument(text: str) -> Color:
    """argparse type for --color, so a bad value shows the real reason."""
    try:
        return Color.from_hex(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from error


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Rapture COBRA lighting and polling rate")
    commands = parser.add_subparsers(dest="command", required=True)

    light = commands.add_parser("light", help="set the lighting effect")
    light.add_argument("mode", choices=[m.cli_name for m in Mode])
    light.add_argument("--color", type=color_argument, metavar="RRGGBB",
                       help="colour for " + " and ".join(m.cli_name for m in Mode if m.uses_color))
    light.add_argument("--brightness", type=int, choices=LEVELS, metavar=LEVEL_METAVAR,
                       help="brightness for " + ", ".join(m.cli_name for m in Mode if m.uses_brightness))
    light.add_argument("--speed", type=int, choices=LEVELS, metavar=LEVEL_METAVAR,
                       help="speed of animated modes")
    light.add_argument("--direction", choices=[d.cli_name for d in Direction],
                       help="direction of wave and marquee")

    rate = commands.add_parser("rate", help="set the polling rate")
    rate.add_argument("hz", type=int, choices=[r.hz for r in PollingRate])

    commands.add_parser("show", help="print the last applied settings")
    return parser


def run(args: argparse.Namespace) -> Settings:
    if args.command == "light":
        changes = {
            "mode": Mode.from_cli_name(args.mode),
            "color": args.color,
            "brightness": args.brightness,
            "speed": args.speed,
            "direction": Direction.from_cli_name(args.direction) if args.direction else None,
        }
        return apply_light(**{key: value for key, value in changes.items() if value is not None})
    if args.command == "rate":
        return apply_rate(PollingRate.from_hz(args.hz))
    return load_settings()


def main() -> int:
    args = build_parser().parse_args()
    try:
        settings = run(args)
    except (ReceiverNotFound, ValueError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    print(json.dumps(settings.to_json_dict()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
