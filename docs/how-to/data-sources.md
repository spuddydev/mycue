# Show live data

## Constants, functions and sources

A card's value can be:

- a constant: `ui.stat("ZONE", "UTC")`
- a function, called on every frame (about once a second, faster while animating):
  `ui.stat("CPU", lambda: psutil.cpu_percent() / 100)`
- a source's value, for anything slow (network, disk, subprocesses):

```python
@ui.every(10, retry=60)
def nas():
    return fetch_nas()


ui.stat("CPU", lambda: nas()["cpu"])
```

`@ui.every` turns the function into a source: calling `nas()` returns the latest result at
once (None before the first), and the screen redraws as soon as a new one arrives. The same
without a decorator is `nas = ui.source("nas", fetch_nas, every=10, retry=60)`, read as
`nas.value` or `nas()`.

A source runs `fetch` on its own thread every `every` seconds. While it is failing it waits
`retry` seconds between tries instead. It keeps the last good `.value`, the time it got it
(`.at`), and the last error (`.error`, a string, or None). `.stale()` is true when it has never
answered, or has not answered for more than three intervals plus ten seconds.

A card greys out by itself while any source it reads has gone stale: mycue notes which
sources' `.value` each card touches as it draws. `source=` on a card adds one explicitly, for
a card whose value depends on a source without reading its `.value`. Give a source to the tab
(`ui.tab("nas", source=nas)`) and its header says "waiting" or "stale" too.

If `fetch` raises, the error is logged (logger `mycue.poll`) and the last value stays. If a
card's value function raises, the card shows `--`. Neither stops the display.

## Formatting

```python
ui.stat("CPU", 0.42, fmt="{:.0%}")  # 42%
ui.stat("RX", 1234567, fmt="{:,}")  # 1,234,567
ui.stat("UP", 3.5, fmt=lambda h: f"{h:.0f}h")  # 4h
ui.stat("TEMP", 48, unit="°C")  # 48 °C, unit drawn small
```

A value of `None` shows `--`. Units listed in the theme's `units` (%, °C, °F, ms, KB, MB, GB,
TB by default) draw smaller and dimmer than the number.

## Meters

```python
ui.stat("CPU", lambda: cpu(), fmt="{:.0%}", meter=True)  # value is 0..1
ui.stat("RPM", lambda: rpm(), meter=True, lo=0, hi=3000)  # scaled to lo..hi
ui.stat("JOBS", lambda: n(), meter=lambda: n() / limit())  # any fraction
```

The bar is drawn in the accent colour, then the warn colour from `meter_warn` (0.75), then the
bad colour from `meter_bad` (0.9). Both thresholds are theme fields.

## Status dots

A green, amber or red dot in the card's corner shows state, so the number stays readable and
colour is never the only signal:

```python
ui.stat("BUILD", "passing", tone="good")
ui.stat("BUILD", lambda: state(), tone=lambda: "good" if ok() else "bad")
ui.stat("TEMP", lambda: t(), unit="°C", warn=70, bad=85)  # dot follows the value
ui.stat("FREE", lambda: gb(), unit=" GB", warn=20, bad=10)  # bad below warn: lower is worse
```

`tone="dim"` greys the value instead.

## Hiding things

`visible=` on a card or a tab takes a function. While it returns False, the card or tab is
gone, and the row or the swipe order closes up around it. `message=` on a tab replaces all its
cards with one line, for example `message=lambda: "offline" if nas.stale() else None`.
