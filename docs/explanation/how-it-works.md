# How it works

## A frame costs 40 ms

The Nexus takes a full 640x48 frame as 121 HID writes of 1024 bytes. Over high-speed USB each
write takes about 0.29 ms, so a frame takes 35 to 45 ms to upload, while drawing it with
Pillow takes under 2 ms. Animation therefore tops out around 20 frames a second, and the
upload is what limits it.

The loop in `mycue.run` works around this:

- **Idle**, it draws once a second and waits up to 50 ms at a time for touch input. When a
  source finishes a poll it draws at once, so new data shows within about 50 ms.
- **While a finger is down, or a slide or fade is playing**, it draws as fast as frames
  upload, reading touch between frames with a 1 ms wait.
- **A frame identical to the last is not sent.** A static screen costs almost nothing.
- **Animations count frames, not time.** A swipe slide is `slide_frames` frames and a fade is
  `fade_frames` out and the same in. A timed animation would skip most of its frames when each
  upload is 45 ms. Counting frames means every step is shown.

## Touch

The Nexus reports one finger's x position. There is no y. mycue tracks the first and last x
while the finger is down and classifies the movement when it lifts: a tap if it moved 25 px or
less, a swipe if it moved 50 px or more, and "jitter" in between, which is ignored. While the
finger is down, the travel so far is the *drag*, which the app uses to pull the next page in
under your finger.

The panel's x is offset and slightly stretched against the screen's, so every position is
corrected first with a [Calibration](../reference/device.md#calibration): by default
`screen = (raw + 19.75) / 1.026`, measured by tapping marked lines.

On macOS hidapi keeps a short input queue and drops the oldest reports when it fills. Reading
one report per loop therefore loses the lift that ends a swipe. `Nexus.poll` drains every
queued report each time. hidapi's Python binding blocks on a read timeout of 0, so the drain
waits 1 ms for each next report instead.

## Staleness instead of crashes

Sources poll on their own threads. A source that raises keeps its last value, records the
error and logs it. Cards reading it grey out once it is stale. Nothing a data source does
can stop the display. On a strip read at a glance, showing old data as if it were current would
be worse than showing nothing. That is why stale data is greyed.

The same goes for your own code. A card, tab or page that raises while it draws is replaced by
an error card naming the exception, and everything else keeps working. A broken card shows no
tap mark and ignores taps, so nothing it would open can open. A tap, swipe or visibility check
that raises does nothing. A popup whose expiry check raises closes. Each failure is logged once
with its traceback (logger `mycue.faults`) and again only if it changes or after it recovers.

A stat whose value function raises shows `--`, as it does for a missing value, and logs the
error once. `Theme.stat_error="card"` (or `error="card"` on one stat) shows an error card
instead. Even then a stat waiting on its source's first result shows `--`, so the screen does
not start out red.
`Theme.error_tone` and `Theme.error_detail` set how error cards look. A widget can override
both with its own `error_tone` and `error_detail`.

Mistakes in the script itself are handled the same way. A `ui.*` card that cannot be made
(a missing picture file or a bad argument) becomes an error card in its place, and the rest
of the script still runs. A tab with a bad argument keeps its cards and gains an error card. A
slide that cannot load becomes an error page. A card made outside any tab still raises, since
there is nowhere to show it. A bad Theme still stops the script, since nothing can draw
without one.

## launchd

mycue apps exit when the Nexus is unplugged, so on macOS launchd starts them when it is
plugged in. The agent's plist has a `com.apple.iokit.matching` LaunchEvent that matches the
Nexus's USB vendor and product IDs. There is a catch: unless the job takes the IOKit event off
its stream, launchd considers it unhandled and starts the job again every time it exits, so an
app that exits on unplug would be relaunched in a loop. `nexus-launch.c` is a few lines of C
that accept the event through `xpc_set_event_stream_handler`, then `exec` the real command. Run
by hand, there is no event, and it carries on after a second.
