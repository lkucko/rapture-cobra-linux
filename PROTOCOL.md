# Rapture COBRA HID protocol

These notes come from studying the vendor's Windows configuration app (`Config.exe` plus
`hiddriver_1.dll`), then checking the results against a real mouse. Everything here
applies to the 2.4 GHz wireless receiver, `1d57:fa60`.

## Interfaces

The receiver shows up as four HID interfaces:

| Interface | Purpose |
|---|---|
| 0 | Keyboard (used by button macros) |
| 1 | Mouse movement and buttons |
| **2** | **Vendor interface: battery input report, settings feature reports** |
| 3 | Keyboard bitmap |

Everything below uses interface 2. It's the one whose report descriptor declares
feature reports `0x04`–`0x2e` (usage page `0x0b`).

## Battery (input report, sent by the mouse)

The mouse sends this report on its own about every 3 seconds while it's awake:

```
03 ?? 40 <mode> <level>
```

| Byte | Meaning |
|---|---|
| `03` | Report ID |
| ?? | Unknown; seen as both `01` and `00`. The vendor app ignores it. |
| `40` | Message type: battery status |
| mode | `01` = wireless, `00` = USB cable (charging) |
| level | 1–10; the vendor app shows `level × 10` % |

The mouse stops sending reports when it goes to sleep.

## Settings (feature reports, sent with SET_FEATURE)

There's no way to read settings back: reading a feature report just returns stale
buffer contents. The vendor app keeps its own copy of the settings for the same reason.

**Timing matters.** Wait about 400 ms after each report, or the receiver drops the next one.
The vendor app waits the same amount.

### Prelude: always sent first

```
0c 04 01 05
```

The vendor app sends this before applying settings. Writes don't take effect without it.
The third byte appears to select the active profile (1–5).

### Lighting: report `0x05`, 13 bytes

```
05 0d <profile> <mode> <9-speed> <brightness> R G B 01 <direction> 00 00
```

| Field | Values |
|---|---|
| profile | 1–5 |
| mode | `0` off, `1` static, `2` breathing, `3` neon, `4` cycle breathing, `7` wave, `8` marquee. Modes `5` and `6` (DPI-colour variants) are hidden in the vendor app. |
| speed | UI value 1–8, sent as `9 - speed` |
| brightness | 1–8. The vendor app always sends `8` for modes 2, 3, 4, 7 and 8. |
| R G B | Colour, used by modes 1 and 2 |
| `01` | Unknown; the vendor app's default is `1` |
| direction | `0` / `1`, for wave and marquee |

### Polling rate: report `0x06`, 9 bytes

```
06 09 <profile> <interval-ms> 00 00 00 00 00
```

| Rate | Interval byte |
|---|---|
| 125 Hz | `08` |
| 250 Hz | `04` |
| 500 Hz | `02` |
| 1000 Hz | `01` |

Verified by timing movement reports on interface 1: they arrive 8.00 ms apart at
125 Hz and 1.00 ms apart at 1000 Hz.

## Not decoded yet

- **DPI stages:** the vendor function at `0x4119c0`.
- **Button mapping:** report `0x08`, 77 bytes.
- **Macros:** report `0x09`.
- **Wired-mode settings:** over the cable, the vendor app uses a second copy of the driver DLL, which probably talks to a different USB ID.
