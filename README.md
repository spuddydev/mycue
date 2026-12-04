# mycue

**Drive the Corsair iCUE Nexus touchscreen from Python, without iCUE, and build your own
glanceable display on it in a few lines.**

[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue)](https://www.python.org)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](https://github.com/spuddydev/mycue/blob/main/LICENSE)
![Status: alpha](https://img.shields.io/badge/status-alpha-orange)
[![Docs](https://img.shields.io/badge/docs-spuddydev.github.io%2Fmycue-blue)](https://spuddydev.github.io/mycue/)

![Two screens drawn by mycue: a home tab with a clock and issue count, and a website check](https://raw.githubusercontent.com/spuddydev/mycue/main/docs/images/screens.png)

```python
import mycue as mc

ui = mc.Display()


@ui.every(10)  # runs on its own thread; nas() returns the latest result at once
def nas():
    return fetch_nas()


with ui.tab("home", home=True):
    ui.clock()
    ui.issues()

with ui.tab("nas", "homelab", source=nas):
    ui.stat("CPU", lambda: nas()["cpu"], fmt="{:.0%}", meter=True)
    ui.stat("TEMP", lambda: nas()["temp"], unit="°C", warn=70, bad=85)

ui.alert("Backup failed", when=lambda: not nas()["backup_ok"])
ui.run()
```

## Motivation

The iCUE Nexus is a 640x48 touchscreen that clips onto the top of a Corsair keyboard. It sits
right where your eyes drop for a second while you type, which makes it a good place for the
few things you want to know at a glance: whether the build passed, whether the server is
healthy, whether the backup ran.

Officially it is driven by iCUE, Corsair's large application built mostly around RGB
lighting. Using it as *your* display means drawing its pixels and reading its touches
yourself. [NexusTool](https://github.com/willneedit/NexusTool) worked out how to do that
and made a small command-line tool. mycue builds on that protocol work and turns it into a
Python library, so a display of your own is a short script instead of a project:

- **No iCUE.** mycue talks to the device directly over HID.
- **Easy by default.** One line per card, and functions for anything live.
- **Configurable all the way down.** Every colour, font, size and timing is a theme field,
  and every Display call is a thin layer over public classes you can use or subclass.
- **Built for a glance.** The defaults come from running it all day: calm cards, status as
  dots rather than coloured numbers, and stale data greyed out rather than shown as current.

## The device and compatibility

| | |
| --- | --- |
| Device | Corsair **iCUE Nexus** companion touchscreen |
| USB IDs | `1b1c:1b8e` (Corsair, iCUE Nexus), HID usage page 12 |
| Screen | 640 x 48 pixels, full colour, brightness 0 to 100 |
| Touch | one finger, horizontal position only: taps and left/right swipes |
| Speed | about 40 ms to upload a frame, so up to about 20 fps for animation |

| Platform | Status |
| --- | --- |
| macOS 15 (Apple silicon) | **Tested.** Includes a launchd agent that runs your app when the Nexus is plugged in |
| Linux | Expected to work (plain HID; NexusTool runs there). Needs the [udev rule](https://github.com/spuddydev/mycue/blob/main/udev/99-icuenexus.rules). Untested |
| Windows | Untested. hidapi supports it, but Corsair's services may hold the device |

| Python | Status |
| --- | --- |
| 3.12, 3.13, 3.14 | Tests pass |

iCUE (or anything else holding the device) must be closed: only one program can drive the
Nexus at a time. mycue has not been tested with other Corsair displays, and they almost
certainly speak a different protocol. If you try one, please open an issue.

## Features

- **Device layer**: frames, brightness, blanking, device info, and touch with tap and swipe
  detection (`mycue.Nexus`).
- **Display**: a declarative, Streamlit-style API. Tabs you swipe between, stat cards with
  formatting, meters and status dots, clocks, text, and custom widgets.
- **Live data**: sources poll on their own threads. Stale data greys out, and a failing source
  or card never takes the display down.
- **Taps**: scrolling log popups, multi-tab popups, and a home tab the screen returns to.
- **Alerts and issues**: banners while a condition holds, and one issue list fed from
  anywhere.
- **Theme**: colours, fonts (any TTF or OTF, including variable-font styles), sizes, spacing,
  meter thresholds and animation, with dark and light presets.
- **Preview without the device**: render every tab to a PNG.
- **Runs on plug-in** (macOS): one command installs a launchd agent.
- **Typed**, with two runtime dependencies: `hidapi` and `Pillow`.

## Install

```sh
pip install mycue        # or: uv add mycue
```

You need Python 3.12 or later. The `hidapi` wheel includes the native library, so there is
usually nothing else to install. On Linux, also install the udev rule:

```sh
sudo cp udev/99-icuenexus.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules && sudo udevadm trigger   # then replug the Nexus
```

The rule file is in the [repository](https://github.com/spuddydev/mycue/blob/main/udev/99-icuenexus.rules).

## Quickstart

1. **Close iCUE.** Stop it starting at login too.
2. **Check that the device answers:**

   ```sh
   mycue info        # manufacturer, product, serial, firmware
   mycue test        # colour bars on the strip
   mycue touch 10    # tap and swipe; each gesture prints
   mycue calibrate   # optional: if taps land off, measure your panel
   mycue demo        # a demo app; Ctrl-C to stop
   ```

3. **Write `app.py`:**

   ```python
   import shutil

   import mycue as mc

   ui = mc.Display()


   @ui.every(30)
   def disk():
       u = shutil.disk_usage("/")
       return {"used": u.used / u.total, "free_gb": u.free / 1e9}


   with ui.tab("home", home=True):
       ui.clock()
       ui.issues()

   with ui.tab("disk", source=disk):
       ui.stat("USED", lambda: disk()["used"], fmt="{:.0%}", meter=True)
       ui.stat("FREE", lambda: disk()["free_gb"], fmt="{:.0f}", unit=" GB", warn=50, bad=10)

   ui.issue("disk", lambda: ["under 10 GB free"] if disk()["free_gb"] < 10 else [])
   ui.run(exit=True)
   ```

4. **Run it:** `python app.py`. Swipe between the tabs. The screen returns home after 30 s.

5. **See it without the device:** `ui.preview("preview.png")`.

The [tutorial](https://github.com/spuddydev/mycue/blob/main/docs/tutorial.md) walks through this step by step, and
[examples/](https://github.com/spuddydev/mycue/blob/main/examples) has more.

## Examples

Each runs with `uv run python examples/<name>.py`, and each one's `build()` renders without a
Nexus (`build().preview("out.png")`).

| Example | What it shows |
| --- | --- |
| `hello.py` | the smallest app: a clock and one number |
| `system_stats.py` | this Mac's load, disk and uptime from the standard library |
| `website_check.py` | a source with retries, a popup log of checks, and an alert |
| `custom_widget.py` | a widget of your own, drawn into its box |
| `theming.py` | colours, fonts and spacing |
| `pomodoro.py` | a button that starts and stops a 25/5 loop, clocked cards, and a tab alert at each phase change |
| `now_playing.py` | a track card and one-tap play/pause and next buttons, over a stub player |
| `stopwatch.py` | the smallest clocked card, with a one-tap start/stop and a two-tap reset |
| `art.py` | generated art: a pixel heart and a wave on cards, and a starfield page, each painted on a canvas |

## Make it yours

Every visual choice is a [Theme](https://github.com/spuddydev/mycue/blob/main/docs/reference/theme.md) field:

```python
ui = mc.Display(
    theme=mc.Theme.dark(
        accent="#f97316",
        font="~/Library/Fonts/Inter.ttf",
        radius=10,
        gap=6,
        meter_warn=0.6,
        title_width=0,  # no header card
    ),
    brightness=60,
    home_after=20,
    banner_timeout=None,  # alerts stay until tapped
)
```

The tap mark that shows a card opens something is themeable too: `tap_mark="star"` (or
`ring`, `square`, `diamond`, `finger`, `none`, or your own function), `tap_colour`, `tap_size`.

Cards take keyword arguments for everything: `fmt`, `unit`, `meter`, `lo`/`hi`,
`tone`, `warn`/`bad` (which can run downward), `size`, `visible`, `tap` and
`source`. Tabs take `sub`, `tone`, `visible`, `message`, `tap`, `home` and `head`.
For anything Display doesn't cover:

- write a [custom widget](https://github.com/spuddydev/mycue/blob/main/docs/how-to/custom-widgets.md) by drawing with Pillow,
- subclass `Page` to own the whole screen,
- or skip Display and use [the framework](https://github.com/spuddydev/mycue/blob/main/docs/reference/framework.md) (`App`, `Tab`,
  `Popup`, `Poller`) or [the device](https://github.com/spuddydev/mycue/blob/main/docs/reference/device.md) directly.

## Run it whenever the Nexus is plugged in

On macOS:

```sh
mycue launchd install com.example.mydisplay -- /absolute/path/to/python /absolute/path/to/app.py
mycue launchd uninstall com.example.mydisplay
```

launchd starts your app when the Nexus attaches, and the app exits when it is unplugged.
Nothing runs in between. The log is `~/Library/Logs/<label>.log`. You need the Xcode command
line tools, which compile a tiny launcher. [More](https://github.com/spuddydev/mycue/blob/main/docs/how-to/run-on-plug-in.md).

## Command line

```
mycue info | brightness LEVEL | test | image PATH | touch SECONDS | calibrate | demo
mycue launchd install LABEL -- COMMAND... | launchd uninstall LABEL
```

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| `iCUE Nexus not connected` | Plug it in, quit iCUE, and stop any other mycue app or launchd agent: only one program can hold it |
| Permission denied (Linux) | Install the udev rule and replug |
| `write to Nexus failed` | It was unplugged, or a hub dropped it. Plug it straight into the computer |
| Plain or blocky text | No system font found. Set `font=` in the Theme |
| Card shows `--` | Its value was None or raised. Check the value function, or the source's `.error` |
| Tab header says `stale` | Its source hasn't answered for 3 intervals plus 10 s. See the log (logger `mycue.poll`) |

[Full troubleshooting](https://github.com/spuddydev/mycue/blob/main/docs/how-to/install.md#troubleshooting).

## Documentation

The full docs are at **[spuddydev.github.io/mycue](https://spuddydev.github.io/mycue/)**, with the source in
[docs/](https://github.com/spuddydev/mycue/tree/main/docs):

- **Tutorial**: [your first display](https://github.com/spuddydev/mycue/blob/main/docs/tutorial.md)
- **How-to**: [install](https://github.com/spuddydev/mycue/blob/main/docs/how-to/install.md), [live data](https://github.com/spuddydev/mycue/blob/main/docs/how-to/data-sources.md),
  [theming](https://github.com/spuddydev/mycue/blob/main/docs/how-to/theming.md), [popups, alerts and issues](https://github.com/spuddydev/mycue/blob/main/docs/how-to/popups-alerts-issues.md),
  [pictures and GIFs](https://github.com/spuddydev/mycue/blob/main/docs/how-to/pictures.md), [custom widgets](https://github.com/spuddydev/mycue/blob/main/docs/how-to/custom-widgets.md), [run on plug-in](https://github.com/spuddydev/mycue/blob/main/docs/how-to/run-on-plug-in.md)
- **Reference**: [Display](https://github.com/spuddydev/mycue/blob/main/docs/reference/display.md), [Theme](https://github.com/spuddydev/mycue/blob/main/docs/reference/theme.md),
  [framework](https://github.com/spuddydev/mycue/blob/main/docs/reference/framework.md), [device and protocol](https://github.com/spuddydev/mycue/blob/main/docs/reference/device.md),
  [CLI](https://github.com/spuddydev/mycue/blob/main/docs/reference/cli.md)
- **Explanation**: [how it works](https://github.com/spuddydev/mycue/blob/main/docs/explanation/how-it-works.md),
  [designing for a 48 px strip](https://github.com/spuddydev/mycue/blob/main/docs/explanation/design.md)

## Contributing

Issues and pull requests are welcome, especially reports from Linux, Windows and other
Corsair devices. See [CONTRIBUTING.md](https://github.com/spuddydev/mycue/blob/main/CONTRIBUTING.md). In short:

```sh
uv sync
uv run pytest
uv run ruff check . && uv run ruff format .
```

## Credits

- **[NexusTool](https://github.com/willneedit/NexusTool)** by willneedit (MIT) worked out the
  Nexus HID protocol. mycue's device layer is a port of it, and the Linux udev rule is
  NexusTool's. Thank you. Its license is in [licenses/NexusTool-MIT.txt](https://github.com/spuddydev/mycue/blob/main/licenses/NexusTool-MIT.txt), with
  details in [NOTICE.md](https://github.com/spuddydev/mycue/blob/main/NOTICE.md).
- [hidapi](https://github.com/libusb/hidapi) and its [Python binding](https://github.com/trezor/cython-hidapi)
  handle the USB side, and [Pillow](https://python-pillow.org) does the drawing.

## License

[MIT](https://github.com/spuddydev/mycue/blob/main/LICENSE) © 2026 spuddydev. Includes MIT-licensed work from NexusTool; see
[NOTICE.md](https://github.com/spuddydev/mycue/blob/main/NOTICE.md).
