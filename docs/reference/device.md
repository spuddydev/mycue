# Device and protocol reference

## Hardware

| | |
| --- | --- |
| Device | Corsair iCUE Nexus companion touchscreen |
| USB IDs | vendor `0x1B1C` (Corsair), product `0x1B8E` |
| HID usage page | 12 (the interface mycue opens) |
| Screen | 640 x 48 pixels, BGRA on the wire (mycue takes RGBA and swaps) |
| Touch | one finger, x position only (no y) |
| Bus | USB high speed: about 0.29 ms per 1024-byte write |

## `mycue.Nexus`

| Member | Does |
| --- | --- |
| `Nexus.connected() -> bool` | whether one is plugged in (static) |
| `Nexus.open(calibration=None) -> Nexus` | opens the first one found, or raises `NexusNotFound` |
| `calibration` | the [Calibration](#calibration) correcting touch x (settable) |
| `close()`, or `with Nexus.open() as n:` | release it |
| `info() -> dict` | manufacturer, product, serial and firmware |
| `set_brightness(level)` | 0 to 100, where 0 is off |
| `blank()` | blank the screen |
| `stop_animation()` | stop the firmware's built-in animation |
| `show(rgba)` | show a 640x48 RGBA frame (122,880 bytes). Raises `OSError` if the write fails |
| `poll(timeout_ms=50, max_reports=256) -> Touch` | wait for input, then drain the queue |

`Touch.gestures` is the list of `Gesture(kind, x, dx)` that finished in this poll, and
`Touch.drag` is the travel so far while a finger is down (None when up). A `kind` is one of:

| kind | when the finger lifts after |
| --- | --- |
| `tap` | moving 25 px or less |
| `jitter` | moving more than 25 but less than 50 px |
| `swipe_left` | moving 50 px or more to the left |
| `swipe_right` | moving 50 px or more to the right |

The pure parts can be tested without hardware: `frame_packets(rgba)`, `parse_touch(report)`,
`classify(first, last)` and `GestureTracker`.

## Calibration

The touch panel's x does not line up with the screen's pixels. `Calibration(scale, offset)`
says how they relate: `reported = scale * screen + offset`. Every gesture's `x`, `dx` and
drag are in screen pixels, corrected with it.

The default, `Calibration(1.026, -19.75)`, was measured on one Nexus by tapping marked lines
(about 6 px of scatter left over, which is the finger). Without it the left half read up to
20 px short, enough to tap the neighbouring card. The leftmost 20 to 40 px register poorly
whatever the calibration, so keep tap targets off that edge.

Units may differ. `mycue calibrate` draws five lines, asks for two taps on each, and prints the
fit, which you pass on:

```python
ui = mc.Display(calibration=mc.Calibration(1.031, -18.4))
# or Nexus.open(calibration=...), or serve(app, calibration=...)
```

| Member | Does |
| --- | --- |
| `screen_x(raw) -> int` | the screen x for a panel x, clamped to 0..639 |
| `Calibration.fit(pairs)` | the least-squares fit to `(screen x, panel x)` pairs |
| `rms(pairs) -> float` | how far, in pixels, the pairs miss this calibration |
| `Calibration.identity()` | no correction: gestures carry the panel's own x |

## Protocol

Ported from [NexusTool](https://github.com/willneedit/NexusTool) (MIT).

**Frames.** A frame is 122,880 bytes of BGRA (blue first: `show` swaps red and blue in the
RGBA it is given), sent as output reports of 1024 bytes, each an
8-byte header followed by up to 1016 bytes of pixels, zero-padded. That makes 121 reports, the
last carrying 960 bytes.

| Byte | Value |
| --- | --- |
| 0 | `0x02` report ID |
| 1 | `0x05` command: frame data |
| 2 | `0x40` |
| 3 | 1 on the last report of a frame, else 0 |
| 4 | block number, low byte |
| 5 | `0x00` |
| 6-7 | payload length, little endian |

**Feature reports.**

| Report | Does |
| --- | --- |
| `03 01 LL` | brightness `LL`, 0 to 100 |
| `03 04` | blank |
| `03 0F` | stop the built-in animation |
| get report 5, 64 bytes | firmware version: an ASCII string from byte 6 |

**Touch.** Input reports starting `01 02 21`. Byte 5 is non-zero while a finger is down, and
bytes 6-7 are x, little endian, 0 to 639. A finger lifting is a report with byte 5 zero.
