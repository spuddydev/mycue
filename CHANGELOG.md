# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- One broken part no longer takes the screen down. A card, tab or page that raises while
  drawing shows an error card in its place and logs once. A broken card ignores taps. Taps,
  swipes and visibility checks that raise do nothing. `Theme.error_tone` and
  `Theme.error_detail` set the look.

- A `ui.*` card that cannot be made becomes an error card (`ErrorWidget`) and the script
  carries on. A bad `ui.tab` argument adds an error card to the tab, and a slide that cannot
  load becomes an `ErrorPage`.

### Fixed

- Picture paths expand `~`.

### Changed

- A stat whose value function raises still shows `--` but now logs the error once.
  `Theme.stat_error="card"` or `error="card"` on a stat shows an error card instead.

## [0.2.0] - 2026-12-04

### Added

- A card can round its own corners: `radius=` on every `ui` card, or `Widget.radius`,
  overriding `Theme.radius`. The Theme now refuses a negative radius, margin or gap.
- Your own art: `ui.canvas(paint)` paints a card with `paint(canvas, now)`, and
  `Sketch(paint)` goes anywhere a picture does (a slide, a background). `Canvas` has
  pixels, lines, rectangles, circles, text and pictures, with `scale` for chunky pixels and
  `every` for animation. `examples/art.py` shows them.
- `ui.picture(source)` and `PictureWidget`: a picture or GIF on a card, or edge to edge with
  `card=False`. `ui.slide(source)` and `Slide`: a page that is one picture.
- Pictures: `Picture(source, fit=, smooth=)` loads a still image or an animated GIF (APNG,
  WebP), fitted to its box by `cover`, `contain`, `stretch`, `tile` or `none`.
  `Theme.background` draws one behind everything, and a tab's theme can set its own.
  Animations play at their own speed: the run loop redraws when the next frame is due
  (`render.wake`, `App.wake_in`), at most `Theme.frame_rate` times a second.
- A tab can have its own theme: `Tab(theme=)` and `ui.tab(theme=)` take a `Theme` or a dict
  of fields to change, such as `bg`, `panel`, `card_opacity`, `margin` and `gap`.
- `Theme.card_opacity` (default 1.0, opaque) lets the surface show through cards.
- Tab alerts: `ui.alert(..., tab=True)` and `Tab.add_alert`. The banner shows only on its
  tab, a swipe can leave it, and the tab's page dot takes its colour meanwhile.
  `switch=True` (or `Theme.alert_switch`) jumps to the tab when it starts. App-wide alerts
  win.
- Buttons: `ui.button(label, action)` and `ButtonWidget` run a function when tapped, on a
  thread of their own, and show running, then done or failed. With confirm (the default)
  a second tap within 3 s runs it, so brushing the strip runs nothing.
- Theme fields for behaviour, each overridable per item: `confirm_for`, `alert_confirm`,
  `button_confirm`, `button_show_for`.
- Popup and log defaults on the Theme, each overridable per popup or log: `popup_exits`,
  `popup_idle`, `popup_transition`, `popup_confirm` (False closes on one tap),
  `double_tap_for`, `log_scroll_every`, `log_hold`, `log_empty`, `log_empty_tone`. `Log` and
  `ui.log` take `scroll_every`, `hold` and the Popup's arguments.
- App and card defaults on the Theme: `alert_timeout`, `alert_tone`, `home_after`,
  `button_text`, `clock_format`, `text_tone`. `Display` and `App` take their timeouts from it
  when the argument is left out. None still means never.
- `ui.alert(..., confirm=, dismiss=)` and the same on `Banner`: confirm off hides on one
  tap, and `dismiss` is a function that hides the banner as if tapped.
- `tap_when=` on `StatWidget` and `ui.stat`: a tap target that is live, and
  marked, only while a function is true, so a card whose log would be empty is not tappable.
  The issues count uses it: no mark and no tap while there are no issues.
- `Calibration` corrects the touch panel's x to screen x, defaulting to the fit measured on a
  Nexus. `mycue calibrate` measures your own. Pass it to `Display`, `Nexus.open` or `serve`.
- A tap mark in the top-right corner of every card a tap opens, or in the header when the
  whole tab is tappable. The theme sets its shape (`tap_mark`: dot, ring, square, diamond,
  star, finger, none, or a function), `tap_colour` and `tap_size`. It defaults to an accent
  dot.

- `Display.run(exit=True)` and `mycue.run.exit_now()` leave the process at once when the
  Nexus goes away, without waiting on source threads.

- `clocked=True` on `Display.stat` and `StatWidget` passes the frame's time to the value,
  tone and meter functions, so a card can count down between polls.

- `@ui.every(seconds)` makes a function a source: it is fetched on its own thread, and
  calling it returns the latest value. A `Poller` is callable for the same.

### Changed

- A banner hides on a second tap by default, the first saying "tap again to hide", so a
  stray touch can't clear an alert. `Theme(alert_confirm=False)` or `confirm=False` restores
  one tap.
- A stat card greys out while any source it reads is stale, found by noting which sources'
  `.value` it touches as it draws, so `source=` is no longer needed for that.

- New data shows at once: a source finishing a poll wakes the run loop, instead of the
  screen waiting up to a second for its next idle redraw.

- Only cards open things. `Tab` and `ui.tab` no longer take `tap`: a heading tap that took
  over taps on a tab's cards was confusing, so a tab that opens something gives a card the
  `tap`. A tap goes to the card under the finger, or the nearest one, and does nothing on a
  card that isn't tappable or on the header. `Widget.tappable` says which cards count.

### Fixed

- The issues count no longer greys out when a source its checks read goes stale. It reports
  staleness itself. `StatWidget(track=False)` does the same for other summary cards.
- The star tap mark is a pixel wider than `tap_size`, since a star covers less of its box
  than a dot and read smaller.
- The star tap mark is drawn antialiased and symmetric. Pillow's polygon fill rounded it
  lopsided at a few pixels, missing an arm at the default size.
- Every stock tap mark fills the same `tap_size` box as the dot. The star, diamond and
  finger were drawn larger, the finger nearly twice as tall.
- The tap mark's dot and ring are `tap_size` pixels across. The default dot was a pixel
  wider than a status dot.
- A tap in the gap between cards, or past the last one, goes to the nearest card instead of
  missing.
- Frames are sent as BGRA, the order the Nexus takes. Red and blue were swapped on the device.

## [0.1.0]

First version, not published to PyPI.

- Nexus device layer: frames, brightness, blank, info, and touch with tap and swipe gestures.
  The protocol is ported from NexusTool.
- Framework: App, Page, Tab, Widget, StatWidget, ClockWidget, MessageWidget, Popup,
  ScrollLog, Issues, Banner, Poller, and the run loop.
- Display: the declarative, one-line-per-card API, with `preview()`.
- Theme: every colour, font, size, spacing, threshold and animation setting, with dark and
  light presets.
- `mycue` CLI: info, brightness, test, image, touch, demo, and launchd install and uninstall.
- Docs, examples and the Linux udev rule.
