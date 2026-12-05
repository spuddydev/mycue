# Popups, alerts and issues

## Tap to open a log

```python
events = []  # filled by your code

ui.stat("EVENTS", lambda: len(events), tap=ui.log("events", lambda: events))
```

A row can be a string, `(tag, text)`, `(tag, text, tone)` or a `Row(tag, tone, text, right)`.
The log scrolls itself one row at a time. A swipe moves a screen of rows and pauses the
scrolling for 15 seconds. A double tap closes it, and so do 30 seconds untouched. Each of
these is a Theme default (`log_hold`, `popup_confirm`, `popup_idle` and the rest), which one
log can override: `ui.log("events", rows, confirm=False)` closes on a single tap.

`ui.log(name, rows, empty="all quiet", empty_tone="good", problem=lambda: ...)` sets the
empty text and its tone. `problem` returns text explaining why there are no rows at all,
shown in amber.

Only cards open things. A tab has no tap of its own: to open something for a whole tab,
give one of its cards the `tap`.

## Popups with tabs of their own

For more than a log, return a `Popup` from `tap`. It holds one or more tabs, and a swipe moves
between them:

```python
detail = mc.Tab("cpu", [mc.StatWidget(lambda: mc.Tile("USER", "12%")), ...])
ui.stat(
    "CPU",
    cpu,
    tap=lambda: mc.Popup(
        detail, other_tab, exits={"swipe_back", "idle"}, idle=20, transition="fade"
    ),
)
```

`exits` is any of:

- `"double_tap"`: two taps close it, the first showing "tap again". With `confirm=False` one does.
- `"idle"`: closes after `idle` seconds untouched.
- `"swipe_back"`: swiping right from its first tab closes it.

`relevant=lambda: ...` closes the popup as soon as it returns False. `transition` is `"cut"`
or `"fade"`. A popup never opens another popup.

## Alerts

```python
ui.alert("Disk almost full", when=lambda: free() < 5, sub="under 5 GB", tone="bad")
```

While `when()` is true, a banner covers the screen. Two taps hide it (one with
`confirm=False`, or for every alert with `Theme(alert_confirm=False)`), and so does
`dismiss=` returning true. So does `banner_timeout`, which is `Theme.alert_timeout` (60 s) or
a `Display` argument. None waits for the tap. After that the banner stays hidden until it stops
holding or until its text (or `key=`) changes. When several alerts hold, the first one added
wins.

An alert can belong to one tab instead. Write it inside the tab's block with `tab=True`:

```python
with ui.tab("nas"):
    ui.stat("DISK", disk, unit="%")
    ui.alert("Disk almost full", when=lambda: disk() > 95, tab=True, tone="warn")
```

Its banner covers only that tab, and you can swipe away from it. Anywhere else, the tab's page
dot turns the alert's colour. `switch=True` jumps to the tab when the alert starts.

## Issues

Issues are a list of things that need a look, gathered from anywhere and counted on one card:

```python
ui.issue("nas", lambda: [f"{d} degraded" for d in degraded_disks()])
ui.issue("ci", failing_builds, when=lambda: not ci.stale())

with ui.tab("home", home=True):
    ui.clock()
    ui.issues()  # "none" with a green dot, or the count in red. A tap lists them
```

A function that raises becomes an issue itself ("could not check: ...").

## Coming home

`ui.tab("home", home=True)` makes that tab home. After `home_after` seconds (30, a `Display`
argument) without a touch anywhere else, popups included, the screen fades back to it.
