# Your first display

By the end you will have a two-tab app on your Nexus, showing the time and a live number. You
will swipe between the tabs and tap one open. It takes about ten minutes.

You need an iCUE Nexus plugged into a Mac (Linux and Windows see
[install](how-to/install.md)), Python 3.12 or later, and iCUE **not** running.

## 1. Install

```sh
mkdir mydisplay && cd mydisplay
uv init && uv add mycue        # or: python -m venv .venv && .venv/bin/pip install mycue
```

## 2. Check the device answers

```sh
uv run mycue info
```

You should see something like:

```
manufacturer <the maker's name>
product      <the device's name>
serial       <its serial number>
firmware     <its firmware version>
```

If it says `iCUE Nexus not connected`, see [install](how-to/install.md#troubleshooting).

Show the test pattern, then try touch:

```sh
uv run mycue test           # four colour bars along the top
uv run mycue touch 10       # tap and swipe for 10 seconds and each gesture prints
```

## 3. A tab with a clock

Make `app.py`:

```python
import mycue as mc

ui = mc.Display()

with ui.tab("hello"):
    ui.clock()

ui.run()
```

Run it with `uv run python app.py`. The time appears beside a header card that says "hello".
Press Ctrl-C to stop.

## 4. A live number

Anything that changes is a function. Give `stat` a lambda and it is read on every frame:

```python
import random

import mycue as mc

ui = mc.Display()

with ui.tab("hello", "my first app"):
    ui.clock()
    ui.stat("DICE", lambda: random.randint(1, 6))
    ui.stat("LOAD", lambda: random.random(), fmt="{:.0%}", meter=True)

ui.run()
```

`fmt` formats the value and `meter=True` draws a bar under it. The bar turns amber at 75% and
red at 90%.

## 5. Slow data goes in a source

Reading a file, a URL or a command on every frame would make the display stutter. A source
fetches on its own thread instead, on a timer:

```python
import shutil

import mycue as mc

ui = mc.Display()


def disk():
    u = shutil.disk_usage("/")
    return u.used / u.total


d = ui.source("disk", disk, every=30)

with ui.tab("hello", "my first app"):
    ui.clock()

with ui.tab("disk", source=d):
    ui.stat("USED", lambda: d.value, fmt="{:.0%}", meter=True)

ui.run()
```

There are two tabs now. Swipe left and right to move between them. Because the disk tab has a
source, its cards grey out and its header says "stale" if the source stops answering.

## 6. Tap for more

Make a card open a scrolling log when tapped:

```python
with ui.tab("disk", source=d):
    ui.stat(
        "USED",
        lambda: d.value,
        fmt="{:.0%}",
        meter=True,
        tap=ui.log("mounts", lambda: ["/ main disk", "/Volumes/Backup"]),
    )
```

Tap the card and the log opens. Swipe in it to scroll, and double-tap to close it (it also
closes after 30 seconds).

## 7. See it without the device

```python
ui.preview("preview.png")
```

This renders every tab into one image, which is handy while you work on the layout.

## Next

- Make it yours: [change the look](how-to/theming.md).
- Run it whenever the Nexus is plugged in: [launchd](how-to/run-on-plug-in.md).
- Every argument: [Display reference](reference/display.md).
