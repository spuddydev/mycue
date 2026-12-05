# Framework reference

These are the layers under [Display](display.md). Use them directly for full control. All of
them are importable from `mycue`, and `render` from `mycue.render`.

## App

`App(pages=None, banner=None, clock=time.time, theme=None, banner_timeout=DEFAULT)`

It holds the tabs, the popup stack and the alerts, turns gestures into navigation, and draws
frames.

| Member | Does |
| --- | --- |
| `add_tab(page)` | appends to the swipe order. The order is the tabs whose `visible()` is true, checked before every frame |
| `add_alert(fn)` | `fn()` returns a `Banner` while the alert holds. Earlier alerts win |
| `handle(gesture)` | feeds one `Gesture` |
| `frame(drag=None) -> bytes` | the next 640x48 RGBA frame. `drag` is the finger's travel while down |
| `animating` | true while a slide or fade is playing (draw again soon) |
| `current` | the page shown: the top popup, or the current tab |
| `theme`, `banner_timeout` | settable |
| `pages`, `index`, `stack` | the visible tabs, the current one, and the open popups |

`pages` may instead be a fixed list, or a function returning one, for full control of the
order.

## Page

The base of everything shown full screen. Override any of these:

| Method | Return |
| --- | --- |
| `draw(img, d, now)` | draw on the 640x48 RGBA `img` with `d` (`ImageDraw`) |
| `visible()` | False takes it out of the swipe order |
| `tap(x, now)` | a Page to open as a popup, `CLOSE` to close this popup, or None |
| `swipe(kind, now)` | True if it used the swipe (so the app does not change page) |
| `opened(now)` | called when it opens as a popup |
| `expired(now)` | for a popup: True closes it |

`kind` is `"swipe_left"` or `"swipe_right"`.

## Tab

`Tab(name, widgets=None, head=None, sub="", message=None, visible=None, home_after=None, theme=None)`

A header card and a row of widgets. It lays out its visible widgets by `size`. A tap goes to
the card under the finger (in a gap or past an edge, the nearest card) and does nothing on a
card that isn't tappable or on the header. The tab opens nothing itself. `hit(x)` returns the
widget a tap at x means. `head(now)` returns `(name, sub, tone)`. `message()` returns
`(text, tone)` to replace the widgets, or None. `add(widget)` appends a widget. `add_alert(fn)`
adds an alert for this tab alone (see `alert(tab=True)` in the [Display](display.md)
reference). With `home_after` the tab is home (see [Display](display.md)). `theme` is a
`Theme`, or a dict of fields changed from the app's, that this tab draws and lays out in.
`theme()` returns it.

## Slide

`Slide(picture, name="slide", fit=None, smooth=None, visible=None, home_after=None, theme=None)`

A page that is one `Picture` over the whole screen, with no header or cards.

## Picture

`Picture(source, fit=None, smooth=None)` (in `mycue.media`) loads a still or an animated GIF,
APNG or WebP from a path, bytes or a Pillow image. `at(now)` gives the frame shown and the
seconds to the next. `image(w, h, now, fit, smooth)` gives that frame fitted to a box, cached.
`render.picture(img, pic, box, now, fit=None, smooth=None, radius=0)` draws one, asking for
the redraw its next frame needs with `render.wake(seconds)`.

## Canvas and Sketch

`Sketch(paint, scale=1, every=None)` (in `mycue.canvas`) is a picture painted by
`paint(canvas, now)`: use it anywhere a `Picture` goes (a `PictureWidget`, a `Slide`, or
`Theme.background`). `Canvas(width, height)` is what it paints: `pixel`, `get`, `line`,
`rect`, `circle`, `text`, `image`, `clear`, and `img` and `draw` for Pillow. Both are
subclasses of `media.Drawable`: `at(now)` and `image(w, h, now, fit, smooth)`.

## Widget

The base of one card. `size` is a float share of the row (default 1.0) or an int width in
pixels, gap included. `radius`, when set, rounds this card's corners instead of
`Theme.radius`. Override `draw(d, left, right, now)`, `visible()` and
`tap(x, now) -> Page | None`. `tappable` is True when a tap opens something: by default,
when the subclass overrides `tap`. Override it when that depends on state, as `StatWidget`
does (tappable only with a `tap`).

| Stock widget | Is |
| --- | --- |
| `StatWidget(read, source=None, visible=None, tap=None, size=1.0, clocked=False, track=True, tap_when=None, label="", error=None)` | `read()` returns a `Tile`, or `read(now)` with `clocked`. Greys out while `source`, or any source whose `.value` `read` touches, is stale. `track=False` leaves out the second. With `tap_when`, the card is tappable and marked only while `tap_when()` is true. When `read` raises it shows `label` and `--`, or an error card with `error="card"` |
| `ClockWidget(size=92, fmt=None, px=None)` | the time, in `fmt` or `Theme.clock_format` |
| `ButtonWidget(label, action, confirm=True, text="run", visible=None, size=1.0, arm_for=3.0, show_for=5.0)` | runs `action()` on a thread when tapped (twice with `confirm`, within `arm_for` s). Shows idle, armed, running, then done or failed for `show_for` s. `state` and `error` say where it is |
| `MessageWidget(text, tone=None)` | `text()` on a card, in `tone` or `Theme.text_tone` |
| `ErrorWidget(text, size=1.0)` | an error card, standing in for a card that could not be made |
| `PictureWidget(picture, size=1.0, card=True, fit=None, smooth=None, visible=None)` | a `Picture` on a card, or edge to edge with `card=False` |

`Tile(label, value, frac=None, tone="text")`: `frac` (0 to 1) draws a meter. A `tone` of good,
warn or bad draws a dot, and dim greys the value.

## Popup

`Popup(*tabs, relevant=None, exits=None, idle=None, transition=None, confirm=None)`

One or more tabs over the current tab. See
[popups](../how-to/popups-alerts-issues.md#popups-with-tabs-of-their-own). `exits` must be a
subset of `{"double_tap", "idle", "swipe_back"}`, and `transition` either `"cut"` or `"fade"`.
Either raises `ValueError` when given anything else. With `confirm=False` the `double_tap`
exit closes on one tap. Each argument left None takes the theme's `popup_exits`,
`popup_idle`, `popup_transition` or `popup_confirm`.

## ScrollLog and Log

`ScrollLog` is a Popup that lists `Row(tag, tone, text, right="")`, three rows at a time, and
scrolls them every `Theme.log_scroll_every` seconds. Subclass it and implement `rows()`, and
optionally `problem()`. Set `name`, and to override the theme `empty`, `empty_tone`,
`scroll_every` or `hold`. Its keyword arguments go to the Popup.
`Log(name, rows, empty=, empty_tone=, problem=, tone=, scroll_every=, hold=, **popup)` is the
ready-made one. Its `rows` is a function.

## Issues

`Issues().add(tag, find, when=None)` registers a source of issue texts. `rows()` and `texts()`
read them. `issues_widget(issues)` is the counting card, and `IssuesLog(issues)` the list.

## Banner

`Banner(key, text, sub="", tone=None, confirm=None, dismiss=None, switch=None)`: the full-screen alert
an alert function returns. `confirm` and `dismiss` are as for
`alert` in the [Display](display.md) reference.

`Alerts(fns)` holds alert functions and their banner's state (shown, tapped away, armed).
The App keeps one.

## Poller

`Poller(name, fetch, interval, clock=time.time, retry=None)`

| Member | Does |
| --- | --- |
| `start()` / `stop()` | the background thread (a daemon thread) |
| `poll_once()` | fetch now, on this thread |
| `value`, `at`, `error` | the last good value, when it came (epoch seconds), and the last error or None |
| `poller()` | the same as `.value`, so a source reads like the function it wraps |
| `stale(now=None)` | no value yet, or none for `interval * 3 + 10` seconds |
| `wait()` | seconds until the next poll: `interval`, or `retry` while failing |

A failed fetch is logged on `mycue.poll` at WARNING. Unexpected exception types also get a
traceback.

## run and serve

- `run(nexus, app, check_every=5.0)` shows `app` on an open `Nexus` until it is unplugged
  (checked every `check_every` s) or a write fails. While idle it redraws once a second, and at once when a source finishes a poll. While
  a finger is down or an animation plays, it redraws as fast as frames upload. It skips frames
  identical to the last.
- `serve(app, brightness=None) -> int` opens the Nexus and runs. It returns 2 if there is no
  device.

## render

Drawing helpers, all in the active theme: `theme()`, `use(theme)`, `using(theme)`,
`ink(tone)`, `mix(a, b, t)`, `font(size, mono=False, style="Regular")`, `value_font(size)`,
`label_font(size=None)`, `canvas()`, `to_frame(img)`, `fit`, `clip`, `card`, `meter`,
`meter_colour(level)`, `level_tone(frac, warn=None, bad=None)`, `status_dot`, `split_unit`,
`title`, `slots`, `tile`, `tiles`, `dots`, `pill`, `message`, `pct`, `content_left()` and
`content_right()`. `WIDTH` and `HEIGHT` are 640 and 48.
