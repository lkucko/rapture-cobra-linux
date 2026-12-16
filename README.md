<img src="cobra-battery.svg" alt="" width="96" align="right">

# Rapture COBRA for Linux

Battery indicator and settings tool for the **Rapture COBRA** wireless gaming mouse
(sold by Alza) on Linux. The official configuration software exists only for Windows.

> **Unofficial.** This project has no connection to, and no endorsement from, Alza
> or the makers of the Rapture COBRA. It was written by studying how the Windows
> app talks to the mouse. Use at your own risk.

## Screenshots

| Tray menu | Settings | Help |
|---|---|---|
| <img src="docs/screenshots/tray-menu.png" alt="Tray icon menu" width="240"> | <img src="docs/screenshots/settings.png" alt="Settings window" width="300"> | <img src="docs/screenshots/help.png" alt="Help window" width="300"> |

## Features

- **Battery level in the top bar:** an icon plus a percentage, updated every few seconds
  - Shows when the mouse is charging over the cable, asleep, or the receiver is unplugged
  - Sends one desktop notification when the battery runs low (20 % by default; adjustable in Settings)
- **Lighting:** Off, Static, Breathing, Neon, Cycle breathing, Wave, Marquee, with colour, brightness and speed
- **Polling rate:** 125 / 250 / 500 / 1000 Hz
- **App icon** ("COBRA Mouse") in your app grid. It starts the tray, or opens Settings if it's already running.
- **Settings window:** start at login, show/hide the percentage, low-battery warning on/off and its level
- **Help window** that explains every setting
- **`cobra-ctl` command-line tool** for scripts

## Supported hardware

| Device | USB ID | Status |
|---|---|---|
| Rapture COBRA wireless receiver | `1d57:fa60` | ✅ Tested |
| Rapture COBRA on USB cable | other | ⚠️ Battery only; settings not supported yet |
| Rapture COBRA Stealth | unknown | ❓ Untested; may use different hardware |

Check which receiver you have with `lsusb | grep -i 1d57`.

## Requirements

You need Python 3, GTK 3, AppIndicator bindings, and a desktop that shows tray icons.

| Distro | Packages |
|---|---|
| Fedora | `python3-gobject gtk3 libappindicator-gtk3 libnotify gnome-shell-extension-appindicator` |
| Debian / Ubuntu | `python3-gi gir1.2-gtk-3.0 gir1.2-ayatanaappindicator3-0.1 libnotify-bin gnome-shell-extension-appindicator` |
| Arch | `python-gobject gtk3 libappindicator-gtk3 libnotify gnome-shell-extension-appindicator` |

On **GNOME**, the *AppIndicator and KStatusNotifierItem Support* extension must be enabled.
Run `gnome-extensions enable appindicatorsupport@rgcjonas.gmail.com`, then log out and back in.
KDE Plasma shows tray icons without any extension.

It was tested on Fedora 45 with GNOME 51 (Wayland). The other rows are the expected package names, but they haven't been tested.

## Install

```bash
git clone https://github.com/lkucko/rapture-cobra-linux.git
cd rapture-cobra-linux
./install.sh
```

The installer:

1. Adds the udev rule `/etc/udev/rules.d/70-rapture-cobra.rules`, if it's missing, so your user can access the receiver. It asks for sudo once.
2. Copies the scripts to `~/.local/share/cobra-battery/` and links `cobra-battery` and `cobra-ctl` into `~/.local/bin/`.
3. Adds a "COBRA Mouse" app icon and a login autostart entry (you can turn autostart off in Settings).
4. Starts the indicator.

## Usage

Click the battery icon in the top bar to change lighting and polling rate. The menu also has **Settings…**, **Help…**, **Restart** and **Quit**.

Open **COBRA Mouse** from your apps (or choose **Settings…**) for app preferences:

| Option | Default |
|---|---|
| Start automatically when I log in | On |
| Show the battery percentage next to the icon | On |
| Show a notification when the battery is low | On, at 20 % (choose 10–40 %) |

Preferences are saved in `~/.config/cobra-battery/preferences.json`.

From a terminal:

```bash
cobra-battery --once                              # print the battery level, e.g. "90%"
cobra-ctl light static --color 00ff00 --brightness 8
cobra-ctl light breathing --color ff8800 --speed 3
cobra-ctl light wave --speed 6 --direction left
cobra-ctl light off
cobra-ctl rate 500
cobra-ctl show                                    # last applied settings
```

**For the longest battery life:** set lighting to Off and polling rate to 125 or 250 Hz.

## Good to know

- **The mouse can't report its settings back.** The menu shows the last settings applied from Linux, saved in `~/.config/cobra-battery/settings.json`.
- **A change takes about 2.5 seconds.** Every setting is written to all 5 of the mouse's onboard profiles, and the mouse needs a pause between messages.
- **Applying a setting switches the mouse to profile 1.**
- **Brightness only affects Static.** The animated modes always run at full brightness, as they do in the Windows app.

## Uninstall

```bash
./uninstall.sh          # remove the app and its autostart entry
./uninstall.sh --udev   # also remove the udev rule (asks for sudo)
```

## Troubleshooting

| Problem | Fix |
|---|---|
| No icon in the top bar | Enable the AppIndicator GNOME extension (see Requirements) and log in again. |
| "dongle found but not readable" | The udev rule is missing; run `./install.sh` again. Then unplug the receiver and plug it back in. |
| Battery shows "asleep" | The mouse sleeps after a few idle minutes. Move it to wake it up. |
| Settings don't change | Use the wireless receiver; settings over the USB cable aren't supported yet. |

## How it works

See [PROTOCOL.md](PROTOCOL.md) for the HID report formats. They were worked out by studying the Windows configuration app. None of the vendor's code or files are included in this project.

| File | Purpose |
|---|---|
| `cobra_protocol.py` | Settings types, report encoding, battery parsing (no I/O) |
| `cobra_device.py` | Finding the receiver and sending and reading reports |
| `cobra_settings.py` | Saved settings; apply-then-save |
| `cobra_ctl.py` | `cobra-ctl` command line |
| `cobra_battery.py` | `cobra-battery` entry point (`--once`, or start the tray) |
| `cobra_tray.py` | Top-bar battery indicator and its menu |
| `cobra_settings_menu.py` | Tray settings submenus, Help window, notifications |
| `cobra_app.py` | The application: one running copy, tray, Settings window |
| `cobra_settings_window.py` | Settings window |
| `cobra_preferences.py` | App preferences (autostart, label, low-battery warning) |
| `cobra_desktop.py` | App launcher, icon and autostart entry |
| `cobra-battery.svg` | App icon |
| `common.sh` | Paths shared by `install.sh` and `uninstall.sh` |

Lighting modes and polling rates are defined once, in `cobra_protocol.py`. The menu, the Help window and the command line are all built from those definitions.

## License

[MIT](LICENSE)
