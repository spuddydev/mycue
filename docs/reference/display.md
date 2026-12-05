# Display reference

`mycue.Display` builds an [App](framework.md#app) one line per card. Every object it makes
is a plain framework object, so you can always drop down a level.

## `Display(theme=None, brightness=None, home_after=DEFAULT, banner_timeout=DEFAULT, clock=time.time, calibration=None)`

| Argument | Meaning |
| --- | --- |
| `theme` | the [Theme](theme.md), or `Theme()` when None |
| `brightness` | 0 to 100, set when `run()` opens the device. Left alone when None |
| `home_after` | seconds untouched before a `home=True` tab takes the screen back. None means never. Left out it is `Theme.home_after` (30 s) |
| `banner_timeout` | seconds an alert shows before hiding as if tapped. None waits for a tap. Left out it is `Theme.alert_timeout` (60 s) |
| `clock` | the time source, for tests |
| `calibration` | a [Calibration](device.md#calibration) for touch x, from `mycue calibrate`. The default when None |

Attributes: `app` (the App), `theme` (settable), `sources`, `issue_list` (the Issues).

## `@every(seconds, *, retry=None, name=None)`

A decorator: the function becomes a source (a Poller) fetched every `seconds`, and calling it
returns the latest value, None before the first. `name` defaults to the function's.

## `source(name, fetch, every=10.0, retry=None) -> Poller`

`fetch()` runs on its own thread every `every` seconds. While it is failing, it waits `retry`
seconds between tries (`every` when None). The thread starts in `run()` (or `start()`). See
[Poller](framework.md#poller).

## `tab(name, sub="", *, source=None, home=False, home_after=None, tone="accent", visible=None, message=None, head=None, theme=None)`

A context manager. Cards made inside the `with` block go into this tab. It yields the
[Tab](framework.md#tab).

| Argument | Meaning |
| --- | --- |
| `name` | the header's title |
| `sub` | the header's second line: text, or a function returning it |
| `source` | the default `source` for the tab's cards. While it is stale the header says "waiting" or "stale", in the warn tone |
| `home` | the screen returns here after `home_after` seconds untouched |
| `home_after` | overrides the Display's `home_after` for this tab |
| `tone` | the header title's tone name, or a function returning one |
| `visible` | a function. While it is false the tab is out of the swipe order |
| `message` | a function. When it returns text (or `(text, tone)`) that replaces the cards |
| `head` | `f(now) -> (name, sub, tone)`, which replaces name, sub, tone and the stale handling |
| `theme` | a `Theme`, or a dict of Theme fields this tab changes (`bg`, `panel`, `background`, `card_opacity`, `margin`, `gap`, ...) |

Tabs swipe in the order they were made.

## `slide(source, name="slide", *, fit=None, smooth=None, home=False, home_after=None, visible=None, theme=None) -> Slide`

A page that is one picture over the whole screen: a path, bytes, a Pillow image or a
`Picture`. It swipes like a tab and opens nothing. `fit` and `smooth` fall back to the
Theme's. The rest work as for `tab`. See [pictures](../how-to/pictures.md).

## Cards

A card that cannot be made (a missing picture, a bad argument) becomes an `ErrorWidget` in
its place and the script carries on. A card made outside a tab raises `RuntimeError`.

Every card below also takes `radius=`: its own corner rounding in pixels, instead of
`Theme.radius` (0 for square corners).

Every card method returns its [Widget](framework.md#widget). It raises `RuntimeError` when
called outside a `with ui.tab(...)` block.

### `stat(label, value, *, fmt=None, unit="", meter=None, lo=0.0, hi=1.0, tone=None, warn=None, bad=None, source=None, size=1.0, visible=None, tap=None, clocked=False, tap_when=None, radius=None, error=None) -> StatWidget`

| Argument | Meaning |
| --- | --- |
| `label` | small uppercase text at the top |
| `value` | a value or a function returning one. None and a raise both show `--` |
| `fmt` | a format string (`"{:.0%}"`) or a function `f(value) -> str`. Floats default to `{:g}` |
| `unit` | appended to the text. Units in `Theme.units` draw smaller |
| `meter` | `True`: a bar for `(value - lo) / (hi - lo)`. A function: its return value is the fraction |
| `tone` | `"good"`, `"warn"` or `"bad"` for a status dot or `"dim"` to grey the value, or a function returning one |
| `warn`, `bad` | thresholds that set the dot from the value when `tone` is None. If `bad < warn`, lower is worse |
| `source` | greys the card while stale, as does any source the card's functions read. Defaults to the tab's source |
| `size` | a float share of the row, or an int width in pixels |
| `visible` | a function. The card hides while it is false |
| `tap` | a Page, Popup or function returning one |
| `tap_when` | a function. The tap and its mark are live only while it is true, so nothing is tappable when there is nothing to open |
| `error` | `"dash"` shows `--` when the value function raises, `"card"` an error card. `Theme.stat_error` when None |
| `clocked` | the `value`, `tone` and `meter` functions take `now`, the frame's time in seconds since the epoch, so a card can count down between polls |

```python
def left(now):  # seconds until the next meeting, from a calendar source
    return cal.value["start"] - now


ui.stat(
    "NEXT",
    lambda now: "now" if left(now) <= 0 else f"{left(now) / 60:.0f}m",
    tone=lambda now: "warn" if 0 < left(now) <= 900 else None,
    clocked=True,
)
```

### `clock(fmt=None, *, size=92, px=None) -> ClockWidget`

The time. `fmt` is a strftime format (`Theme.clock_format` when None), `size` the card width in pixels, and `px` the text size
(the theme's `clock_size` when None).

### `text(text, *, tone=None, size=1.0) -> MessageWidget`

A line of text, or a function returning one, in `tone` (`Theme.text_tone` when None).

### `issues(*, size=1.0) -> StatWidget`

The number of issues. A tap opens the list.

### `button(label, action, *, confirm=None, text=None, size=1.0, visible=None) -> ButtonWidget`

A card that runs `action()` when tapped, on a thread of its own so the screen keeps drawing.
With `confirm`, the first tap arms it ("tap again", amber dot) and a second tap within
`Theme.confirm_for` (3 s) runs it, so brushing the strip runs nothing. `confirm=False` runs
on one tap, and None takes `Theme.button_confirm` (on). The card says
`text` while idle, "running" while the action runs (taps do nothing then), and "done" or
"failed" for 5 s after. A raise is a failure, logged with its error and kept in `.error`.

mycue runs functions, not commands: to run a script, call `subprocess.run(..., check=True)` in
`action`, so a non-zero exit raises and shows as failed.

```python
ui.button("BACKUP", lambda: subprocess.run(["./backup.sh"], check=True, timeout=600))
ui.button("LIGHTS", toggle_lights, confirm=False, text="toggle")
```

### `picture(source, *, size=1.0, card=True, fit=None, smooth=None, visible=None) -> PictureWidget`

A picture on a card. GIFs animate. `card=False` fills the box with no card. `fit` and
`smooth` fall back to the Theme's `image_fit` and `image_smooth`.

### `canvas(paint, *, scale=1, every=None, size=1.0, card=True, visible=None) -> PictureWidget`

A card you paint: `paint(canvas, now)` draws on a clear `Canvas` of the card's size. `scale`
paints at 1/scale the size, scaled up crisply. `every` redraws it that often. See
[pictures](../how-to/pictures.md#painting-your-own). For a whole page,
`slide(Sketch(paint))`.

### `widget(w) -> Widget`

Adds any [Widget](framework.md#widget).

## Popups, alerts, issues

### `log(name, rows, *, empty=None, empty_tone=None, problem=None, tone="accent", scroll_every=None, hold=None, exits=None, idle=None, transition=None, confirm=None)`

Returns a tap target that opens a `mycue.Log`. `rows()` returns strings, `(tag, text)`,
`(tag, text, tone)` or `Row`s. Strings and pairs take `tone`. `problem()` returns text
explaining why there are no rows, shown in amber. The rest override the theme for this log:
`empty` and `empty_tone` (what it says with no rows), `scroll_every` and `hold` (its
auto-scroll), and the Popup's `exits`, `idle`, `transition` and `confirm` (`confirm=False`
closes it on one tap).

### `alert(text, when, *, sub="", tone=None, key=None, confirm=None, dismiss=None, tab=False, switch=None)`

A banner while `when()` is true. `text` and `sub` may be functions. `key` decides whether this
is the same alert: one tapped away shows again when its key changes. The key is the text when
None. A `when` that raises counts as false.

`confirm`: a tap hides the banner only as the second of two within `Theme.confirm_for`, the
first saying "tap again to hide". False hides on one tap, and None takes `Theme.alert_confirm`
(on). `dismiss`: a function. When it returns true the banner hides as if tapped, without
the alert having to stop holding.

`tab=True`, inside a `with ui.tab(...)` block, makes the alert that tab's alone. Its banner
shows only while the tab is on screen, and a swipe can leave it. On any other tab, the tab's
page dot takes the alert's colour until you go there. With `switch` (`Theme.alert_switch`,
off, when None), the screen jumps to the tab when the alert starts holding, once per key.
App-wide alerts win over tab ones.

### `issue(tag, find, when=None)`

`find()` returns a list of short texts. They count only while `when()` is true (when given).
Texts starting with `tag` lose it, since the row shows it already.

## Running

| Method | Does |
| --- | --- |
| `run(exit=False) -> int` | starts sources, opens the Nexus and shows the app until it is unplugged. Returns 0, or 2 with no device. With `exit=True` it leaves the process with that status instead, without waiting on source threads. Sets up `logging` at INFO |
| `preview(path=None, scale=2) -> Image` | renders every tab, stacked, without the device. Polls sources once if they have no value. Saves to `path` if given |
| `frame(drag=None) -> bytes` | the screen now, 640x48 RGBA |
| `image() -> Image` | the same as a Pillow image |
| `start()` / `stop()` | start or stop the source threads |
