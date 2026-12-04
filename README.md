# mycue

**Drive the Corsair iCUE Nexus touchscreen from Python, without iCUE, and build your own
glanceable display on it in a few lines.**

[![PyPI](https://img.shields.io/pypi/v/mycue)](https://pypi.org/project/mycue/)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue)](https://www.python.org)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](https://github.com/spuddydev/mycue/blob/main/LICENSE)
[![Docs](https://img.shields.io/badge/docs-spuddydev.github.io%2Fmycue-blue)](https://spuddydev.github.io/mycue/)

![Two screens drawn by mycue: a home tab with a clock and issue count, and a website check](https://raw.githubusercontent.com/spuddydev/mycue/main/docs/images/screens.png)

The iCUE Nexus is a 640x48 touchscreen that clips onto a Corsair keyboard, right where your
eyes drop while you type. mycue talks to it directly over HID and gives you tabs to swipe
between, cards for live numbers, and alerts for when something goes wrong, so a display of
your own is a short script instead of a project.

## Install

```sh
pip install mycue        # or: uv add mycue
```

Python 3.12 or later. Close iCUE first: only one program can hold the Nexus. Linux needs a
udev rule; see [install](https://github.com/spuddydev/mycue/blob/main/docs/how-to/install.md).

## Quickstart

```python
import shutil

import mycue as mc

ui = mc.Display()


@ui.every(30)  # polls on its own thread; disk() returns the latest result at once
def disk():
    u = shutil.disk_usage("/")
    return {"used": u.used / u.total, "free_gb": u.free / 1e9}


with ui.tab("home", home=True):
    ui.clock()
    ui.issues()

with ui.tab("disk", source=disk):
    ui.stat("USED", lambda: disk()["used"], fmt="{:.0%}", meter=True)
    ui.stat("FREE", lambda: disk()["free_gb"], fmt="{:.0f}", unit=" GB", warn=50, bad=10)

ui.alert("Disk nearly full", when=lambda: disk()["free_gb"] < 5)
ui.run(exit=True)
```

Run it with `python app.py` and swipe between the tabs. No Nexus to hand?
`ui.preview("preview.png")` renders every tab to an image. `mycue test` and `mycue touch 10`
check that the device answers.

## What else it does

- **Taps**: buttons that run a function, and cards that open scrolling logs or popups.
- **Alerts and issues**: banners while a condition holds, app-wide or for one tab, and one
  issue list fed from anywhere.
- **Pictures and art**: images and GIFs on cards, as whole pages or as the background, and
  a canvas for drawing your own pixels.
- **Themes**: every colour, font, size, spacing and timing is a
  [Theme](https://github.com/spuddydev/mycue/blob/main/docs/reference/theme.md) field, set
  once and overridable per tab or card.
- **Runs on plug-in** (macOS): `mycue launchd install` starts your app when the Nexus is
  plugged in. It exits when the Nexus is unplugged.
- **Room to grow**: write your own widget with Pillow, or skip `Display` and use the classes
  under it, down to raw frames and touches.

Stale data greys out, and a failing source or card never takes the display down.

The [examples](https://github.com/spuddydev/mycue/tree/main/examples) include system
stats, a website check, a Pomodoro timer, a stopwatch, now-playing buttons and generated art.

## Documentation

**[spuddydev.github.io/mycue](https://spuddydev.github.io/mycue/)** has a
[tutorial](https://github.com/spuddydev/mycue/blob/main/docs/tutorial.md), how-to guides,
the full reference, and
[troubleshooting](https://github.com/spuddydev/mycue/blob/main/docs/how-to/install.md#troubleshooting).

## Contributing

Issues and pull requests are welcome, especially reports from Linux, Windows and other
Corsair devices. See [CONTRIBUTING.md](https://github.com/spuddydev/mycue/blob/main/CONTRIBUTING.md).

## Credits and license

[NexusTool](https://github.com/willneedit/NexusTool) by willneedit worked out the Nexus HID
protocol; mycue's device layer is a port of it. [hidapi](https://github.com/libusb/hidapi)
handles USB and [Pillow](https://python-pillow.org) the drawing.

[MIT](https://github.com/spuddydev/mycue/blob/main/LICENSE) © 2026 spuddydev. It includes
MIT-licensed work from NexusTool; see
[NOTICE.md](https://github.com/spuddydev/mycue/blob/main/NOTICE.md).
