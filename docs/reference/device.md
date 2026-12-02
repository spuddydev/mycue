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
| `Nexus.open() -> Nexus` | opens the first one found; raises `NexusNotFound` |
| `close()`, or `with Nexus.open() as n:` | release it |
| `info() -> dict` | manufacturer, product, serial and firmware |
| `set_brightness(level)` | 0 to 100; 0 is off |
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
