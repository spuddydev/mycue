"""Display: the quick way to build an app, one line per card, read top to bottom.

    import mycue as mc

    ui = mc.Display(theme=mc.Theme(accent="#ff8800"), brightness=70)
    nas = ui.source("nas", fetch_nas, every=10)

    with ui.tab("home", home=True):
        ui.clock()
        ui.issues()

    with ui.tab("nas", source=nas):
        ui.stat("CPU", lambda: nas.value.cpu, fmt="{:.0%}", meter=True)
        ui.stat("TEMP", lambda: nas.value.temp, unit="°C", warn=70, bad=85)

    ui.alert("Disk nearly full", when=lambda: nas.value.disk > 0.95)
    ui.issue("nas", lambda: nas.value.problems)
    ui.run()

Everything it builds is an ordinary App, Tab, Widget or Poller, reachable as ui.app, the
tab returned by ui.tab() and the widget returned by each card call, so anything this does not
offer can be done on those. A card whose value raises shows "--" rather than taking the
display down.
"""

from __future__ import annotations

import functools
import logging
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from PIL import Image

from mycue import poll
from mycue import render as r
from mycue.app import App, Banner, ErrorPage, Page
from mycue.canvas import Canvas, Sketch
from mycue.device import HEIGHT, WIDTH, Calibration
from mycue.faults import faults
from mycue.issues import Issues, issues_widget
from mycue.logpage import Row, ScrollLog
from mycue.media import Drawable, Picture, Source
from mycue.poll import Poller
from mycue.tabs import Head, Slide, Tab
from mycue.theme import DEFAULT, Theme
from mycue.widgets import (
    ButtonWidget,
    ClockWidget,
    ErrorWidget,
    MessageWidget,
    PictureWidget,
    StatWidget,
    Widget,
)

log = logging.getLogger(__name__)

Value = Any  # a number, a string, or None for unknown
Live = Callable[[], Any]  # anything read each frame
Tap = Callable[[], Page | None] | Page | None


def _card(make: Callable[..., Any]) -> Callable[..., Any]:
    """A card helper that puts an error card in the card's place when making it fails, so one
    bad card (a missing picture, a bad argument) does not stop the rest of the script."""

    @functools.wraps(make)
    def wrapper(self: Display, *args: Any, **kwargs: Any) -> Any:
        if self._tab is None:  # there is no place for an error card either
            raise RuntimeError("cards go inside a tab: with ui.tab('name'): ...")
        try:
            return make(self, *args, **kwargs)
        except Exception as e:  # noqa: BLE001
            key = (id(self._tab), len(self._tab.widgets), make.__name__)
            text = faults.fail(key, f"ui.{make.__name__}", e)
            size = kwargs.get("size", 1.0)
            return self._add(ErrorWidget(text, size if isinstance(size, int | float) else 1.0))

    return wrapper


def _call(f: Any, *args: Any) -> Any:
    return f(*args) if callable(f) else f


def _tapper(tap: Tap) -> Callable[[], Page | None] | None:
    """A tap target as the function widgets expect: a page is opened as is."""
    if tap is None:
        return None
    if isinstance(tap, Page):
        return lambda: tap
    return tap


class Log(ScrollLog):
    """A scrolling log popup from a function returning rows.

    rows may return Row objects, (tag, text) pairs, (tag, text, tone) triples or plain
    strings. empty, empty_tone, scroll_every and hold default to the theme's log_* fields.
    popup takes the Popup's exits, idle, transition and confirm.
    """

    def __init__(
        self,
        name: str,
        rows: Callable[[], list],
        empty: str | None = None,
        empty_tone: str | None = None,
        problem: Callable[[], str | None] | None = None,
        tone: str = "accent",
        scroll_every: float | None = None,
        hold: float | None = None,
        **popup: Any,
    ) -> None:
        super().__init__(**popup)
        self.name, self.empty, self.empty_tone = name, empty, empty_tone
        self.scroll_every, self.hold = scroll_every, hold
        self._rows, self._problem, self._tone = rows, problem, tone

    def problem(self) -> str | None:
        return self._problem() if self._problem else None

    def rows(self) -> list[Row]:
        out = []
        for row in self._rows():
            if isinstance(row, Row):
                out.append(row)
            elif isinstance(row, str):
                out.append(Row("", self._tone, row))
            elif len(row) == 2:
                out.append(Row(row[0], self._tone, row[1]))
            else:
                out.append(Row(row[0], row[2], row[1], *row[3:]))
        return out


def stat_tile(
    label: str,
    value: Value,
    fmt: str | Callable[[Any], str] | None = None,
    unit: str = "",
    meter: bool | float | None = None,
    lo: float = 0.0,
    hi: float = 1.0,
    tone: str | None = None,
    warn: float | None = None,
    bad: float | None = None,
) -> r.Tile:
    """A Tile from a raw value and the stat's settings (see Display.stat)."""
    if value is None:
        return r.Tile(label, "--", 0.0 if meter is True else None)
    if fmt is None:
        text = f"{value:g}" if isinstance(value, float) else str(value)
    elif callable(fmt):
        text = fmt(value)
    else:
        text = fmt.format(value)
    if unit:
        text = f"{text}{unit}"
    frac = None
    if meter is True and isinstance(value, int | float):
        frac = (value - lo) / (hi - lo) if hi != lo else 0.0
    elif isinstance(meter, int | float) and not isinstance(meter, bool):
        frac = float(meter)
    if tone is None and (warn is not None or bad is not None) and isinstance(value, int | float):
        down = warn is not None and bad is not None and bad < warn

        def hit(threshold: float | None) -> bool:
            if threshold is None:
                return False
            return value <= threshold if down else value >= threshold

        tone = "bad" if hit(bad) else "warn" if hit(warn) else "good"
    return r.Tile(label, text, frac, tone or "text")


class Display:
    def __init__(
        self,
        theme: Theme | None = None,
        brightness: int | None = None,
        home_after: float | None | object = DEFAULT,
        banner_timeout: float | None | object = DEFAULT,
        clock: Callable[[], float] = time.time,
        calibration: Calibration | None = None,
    ) -> None:
        """theme: how everything looks. brightness: 0-100, set when run() opens the Nexus.
        calibration: how touch x maps to the screen, from `mycue calibrate`. None for the
        default.
        home_after: seconds untouched before the home tab takes the screen back, for a tab made
        with home=True (None: never). banner_timeout: seconds an alert shows before hiding as
        if tapped, None to keep it until tapped. Left out, each is the theme's (home_after,
        alert_timeout)."""
        self.app = App(theme=theme, banner_timeout=banner_timeout, clock=clock)
        self.brightness = brightness
        self.calibration = calibration
        self.home_after = home_after
        self.sources: list[Poller] = []
        self.issue_list = Issues()
        self._tab: Tab | None = None
        self._tab_source: Poller | None = None
        self._clock = clock

    # -- look ------------------------------------------------------------------------------

    @property
    def theme(self) -> Theme:
        return self.app.theme

    @theme.setter
    def theme(self, theme: Theme) -> None:
        self.app.theme = theme

    # -- sources ---------------------------------------------------------------------------

    def source(
        self, name: str, fetch: Callable[[], Any], every: float = 10.0, retry: float | None = None
    ) -> Poller:
        """A value fetched on its own thread every `every` seconds (and every `retry` while it
        is failing), started by run(). Read it as .value, and .stale() says it has gone quiet."""
        p = Poller(name, fetch, every, retry=retry)
        self.sources.append(p)
        return p

    def every(
        self, seconds: float, *, retry: float | None = None, name: str | None = None
    ) -> Callable[[Callable[[], Any]], Poller]:
        """A decorator making a function a source, fetched on its own thread every `seconds`.
        Calling it then returns the latest value at once, None before the first.

            @ui.every(30)
            def disk():
                return shutil.disk_usage("/")

            ui.stat("FREE", lambda: disk().free / 1e9, fmt="{:.0f}", unit=" GB")

        retry: seconds between tries while it is failing. name: for logs, the function's name
        when None."""

        def wrap(fetch: Callable[[], Any]) -> Poller:
            return self.source(name or fetch.__name__, fetch, every=seconds, retry=retry)

        return wrap

    # -- tabs ------------------------------------------------------------------------------

    @contextmanager
    def tab(
        self,
        name: str,
        sub: str | Callable[[], str] = "",
        *,
        source: Poller | None = None,
        home: bool = False,
        home_after: float | None = None,
        tone: str | Callable[[], str] = "accent",
        visible: Callable[[], bool] | None = None,
        message: Callable[[], str | tuple[str, str] | None] | None = None,
        head: Callable[[float], Head] | None = None,
        theme: Theme | dict[str, Any] | None = None,
    ) -> Iterator[Tab]:
        """A tab, swiped to in the order made. Cards made inside the with block go in it.

        sub: the header's second line, text or a function. source: cards in this tab grey out
        when it goes stale, and the header says "stale". home: this is the tab the screen
        returns to (after home_after seconds, the Display's when None). tone: the header's
        colour, a tone name or a function. visible: a function. While false the tab is out of
        the swipe order. message: a function. When it returns text (or (text, tone)) that
        replaces the cards. head: a function of now returning (name, sub, tone), replacing
        name, sub and tone. theme: a Theme, or a dict of Theme fields this tab changes, such
        as bg, panel, card_opacity, margin and gap. A tab opens nothing itself: give it a card
        with tap= for that.
        """
        if head is None:

            def head(now: float) -> Head:
                s = _call(sub)
                if source is not None and source.stale():
                    return name, "stale" if source.at else "waiting", "warn"
                return name, s, _call(tone)

        msg = None
        if message is not None:

            def msg() -> tuple[str, str] | None:
                m = message()
                return (m, "dim") if isinstance(m, str) else m

        try:
            t = Tab(
                name,
                head=head,
                message=msg,
                visible=visible,
                home_after=(home_after if home_after is not None else self._home_after())
                if home
                else None,
                theme=theme,
            )
        except Exception as e:  # noqa: BLE001 - a bad tab argument shows as an error card
            text = faults.fail((id(self), name, "tab"), f"ui.tab {name!r}", e)
            t = Tab(name, [ErrorWidget(text)], head=head, message=msg, visible=visible)
        self.app.add_tab(t)
        outer = self._tab, self._tab_source
        self._tab, self._tab_source = t, source
        try:
            yield t
        finally:
            self._tab, self._tab_source = outer

    def slide(
        self,
        source: Source | Drawable,
        name: str = "slide",
        *,
        fit: str | None = None,
        smooth: bool | None = None,
        home: bool = False,
        home_after: float | None = None,
        visible: Callable[[], bool] | None = None,
        theme: Theme | dict[str, Any] | None = None,
    ) -> Slide | ErrorPage:
        """A page that is one picture over the whole screen, swiped to in the order made like
        a tab. home, home_after, visible and theme work as for a tab."""
        try:
            pic = source if isinstance(source, Drawable) else Picture(source)
            page: Page = Slide(
                pic,
                name,
                fit=fit,
                smooth=smooth,
                visible=visible,
                home_after=(home_after if home_after is not None else self._home_after())
                if home
                else None,
                theme=theme,
            )
        except Exception as e:  # noqa: BLE001 - a missing picture shows as an error page
            page = ErrorPage(name, faults.fail((id(self), name, "slide"), f"ui.slide {name!r}", e))
        self.app.add_tab(page)
        return page

    def _home_after(self) -> float | None:
        """The Display's home_after, or the theme's when it was left out."""
        if self.home_after is DEFAULT:
            return self.app.theme.home_after
        return self.home_after  # type: ignore[return-value]

    def _add(self, w: Widget, radius: int | None = None) -> Widget:
        if radius is not None:
            w.radius = radius
        if self._tab is None:
            raise RuntimeError("cards go inside a tab: with ui.tab('name'): ...")
        self._tab.add(w)
        return w

    # -- cards -----------------------------------------------------------------------------
    # Every card takes radius=, its own corner rounding (Theme.radius when None).

    @_card
    def stat(
        self,
        label: str,
        value: Live | Value,
        *,
        fmt: str | Callable[[Any], str] | None = None,
        unit: str = "",
        meter: bool | Live | None = None,
        lo: float = 0.0,
        hi: float = 1.0,
        tone: str | Live | None = None,
        warn: float | None = None,
        bad: float | None = None,
        source: Poller | None = None,
        size: float | int = 1.0,
        visible: Callable[[], bool] | None = None,
        tap: Tap = None,
        clocked: bool = False,
        tap_when: Callable[[], bool] | None = None,
        radius: int | None = None,
        error: str | None = None,
    ) -> StatWidget:
        """A card with a label and a value.

        value is the value or a function returning it. None shows "--". A function that
        raises shows "--" too and logs the error once. error="card" (or Theme.stat_error)
        shows an error card instead, except while a source it reads has no result yet.

        fmt is a format string ("{:.0%}", "{:,.2f}") or a function. unit goes after the value
        in smaller type. meter=True draws a bar of the value between lo and hi. A function
        for meter returns the fraction itself.

        tone is "good", "warn" or "bad" for a status dot ("dim" greys the value), or a function
        returning one. Give warn and bad instead and the dot follows the value. They may run
        downward (bad below warn) for things like free space.

        source greys the card when stale and defaults to the tab's. size is a share of the row
        (float) or a width in pixels (int). visible is a function and the card hides while it
        is false. tap is a page or popup (or a function returning one) opened by a tap.
        tap_when is a function and the card is tappable only while it is true. With clocked
        the value, tone and meter functions take the frame's time (seconds since the epoch)
        so the card can count down between polls. radius sets this card's corners.
        """
        src = source if source is not None else self._tab_source

        def read(*now: float) -> r.Tile:
            with poll.tracking() as used:
                try:
                    v = _call(value, *now)
                    m = meter(*now) if callable(meter) else meter
                    t = _call(tone, *now)
                    return stat_tile(label, v, fmt, unit, m, lo, hi, t, warn, bad)
                except Exception:
                    # before a source's first result its data is missing, not broken
                    waiting = {src} if src is not None else set()
                    if any(p.at is None for p in used | waiting):
                        return r.Tile(label, "--")
                    raise  # the card shows -- or an error card, by its error setting

        return self._add(
            StatWidget(
                read,
                source=src,
                visible=visible,
                tap=_tapper(tap),
                size=size,
                clocked=clocked,
                tap_when=tap_when,
                label=label,
                error=error,
            ),
            radius,
        )

    @_card
    def clock(
        self,
        fmt: str | None = None,
        *,
        size: int = 92,
        px: int | None = None,
        radius: int | None = None,
    ) -> ClockWidget:
        """The time, large. fmt: a strftime format (Theme.clock_format when None). size: width
        in pixels. px: text size."""
        return self._add(ClockWidget(size=size, fmt=fmt, px=px), radius)

    @_card
    def text(
        self,
        text: str | Callable[[], str],
        *,
        tone: str | None = None,
        size: float | int = 1.0,
        radius: int | None = None,
    ) -> MessageWidget:
        """A line of text on a card, in tone (Theme.text_tone when None)."""
        w = MessageWidget(lambda: str(_call(text)), tone=tone)
        w.size = size
        return self._add(w, radius)

    @_card
    def picture(
        self,
        source: Source | Drawable,
        *,
        size: float | int = 1.0,
        card: bool = True,
        fit: str | None = None,
        smooth: bool | None = None,
        visible: Callable[[], bool] | None = None,
        radius: int | None = None,
    ) -> PictureWidget:
        """A picture on a card: a path, bytes, a Pillow image or a Picture. GIFs animate.
        card=False fills the box with no card. fit and smooth: the Theme's when None."""
        pic = source if isinstance(source, Drawable) else Picture(source)
        return self._add(
            PictureWidget(pic, size=size, card=card, fit=fit, smooth=smooth, visible=visible),
            radius,
        )

    @_card
    def canvas(
        self,
        paint: Callable[[Canvas, float], object],
        *,
        scale: int = 1,
        every: float | None = None,
        size: float | int = 1.0,
        card: bool = True,
        visible: Callable[[], bool] | None = None,
        radius: int | None = None,
    ) -> PictureWidget:
        """A card you paint: paint(canvas, now) draws on a clear Canvas the card's size (see
        mycue.canvas). scale paints at 1/scale the size, scaled up crisply. every redraws it
        that often for animation. card=False paints to the box's edges."""
        sketch = Sketch(paint, scale=scale, every=every)
        return self._add(PictureWidget(sketch, size=size, card=card, visible=visible), radius)

    @_card
    def button(
        self,
        label: str,
        action: Callable[[], object],
        *,
        confirm: bool | None = None,
        text: str | None = None,
        size: float | int = 1.0,
        visible: Callable[[], bool] | None = None,
        radius: int | None = None,
    ) -> ButtonWidget:
        """A card that runs action() when tapped, on its own thread. confirm: the first tap
        arms it ("tap again") and a second within Theme.confirm_for runs it. False runs on one
        tap, and None takes Theme.button_confirm. text: what the card says while idle
        (Theme.button_text when None). It then says running, then done or failed (a raise,
        logged). Run a command with subprocess.run inside action."""
        w = ButtonWidget(label, action, confirm=confirm, text=text, visible=visible, size=size)
        return self._add(w, radius)

    @_card
    def issues(self, *, size: float | int = 1.0, radius: int | None = None) -> Widget:
        """The count of issues (see issue()). A tap opens the list."""
        w = issues_widget(self.issue_list)
        w.size = size
        return self._add(w, radius)

    @_card
    def widget(self, w: Widget) -> Widget:
        """Any Widget of your own."""
        return self._add(w)

    # -- popups, alerts and issues ---------------------------------------------------------

    def log(self, name: str, rows: Callable[[], list], **kwargs: Any) -> Callable[[], Log]:
        """A tap target opening a scrolling log. See Log for rows and options.

        ui.stat("ERRORS", lambda: len(errs()), tap=ui.log("errors", errs))
        """
        return lambda: Log(name, rows, **kwargs)

    def alert(
        self,
        text: str | Callable[[], str],
        when: Callable[[], bool],
        *,
        sub: str | Callable[[], str] = "",
        tone: str | None = None,
        key: str | None = None,
        confirm: bool | None = None,
        dismiss: Callable[[], bool] | None = None,
        tab: bool = False,
        switch: bool | None = None,
    ) -> None:
        """A banner over everything while when() is true, until tapped away. Earlier alerts win.
        tab: inside a `with ui.tab(...)` block, the alert is that tab's alone: its banner shows
        only while the tab is on screen, the tab's page dot takes its colour meanwhile, and
        switch (Theme.alert_switch when None) jumps to the tab when it starts holding.
        key: what makes it the same alert. A new key shows again after one was tapped away.
        confirm: hide on a second tap, the first saying "tap again" (Theme.alert_confirm when
        None). dismiss: a function. While it is true the banner is hidden as if tapped."""

        def banner() -> Banner | None:
            try:
                if not when():
                    return None
                t = str(_call(text))
                return Banner(
                    key or t,
                    t,
                    str(_call(sub)),
                    tone,
                    confirm=confirm,
                    dismiss=dismiss,
                    switch=switch,
                )
            except Exception as e:  # noqa: BLE001
                log.debug("alert %s failed: %s", text, e)
                return None

        if not tab:
            self.app.add_alert(banner)
        elif self._tab is None:
            raise RuntimeError("a tab alert goes inside a tab: with ui.tab('name'): ...")
        else:
            self._tab.add_alert(banner)

    def issue(
        self, tag: str, find: Callable[[], list[str]], when: Callable[[], bool] | None = None
    ) -> None:
        """Things that need a look, counted by issues() and listed when it is tapped. find
        returns short texts. If when is given, it must be true for them to count."""

        def safe() -> list[str]:
            try:
                return list(find() or [])
            except Exception as e:  # noqa: BLE001
                return [f"could not check: {e}"]

        self.issue_list.add(tag, safe, when)

    # -- running ---------------------------------------------------------------------------

    def frame(self, drag: int | None = None) -> bytes:
        """The screen now, as 640x48 RGBA bytes."""
        return self.app.frame(drag)

    def image(self) -> Image.Image:
        """The screen now, as a Pillow image."""
        return Image.frombytes("RGBA", (WIDTH, HEIGHT), self.frame())

    def preview(self, path: str | Path | None = None, scale: int = 2) -> Image.Image:
        """Every tab, one under another, without the device: for seeing a change before
        running it. Saved to path when given (a PNG, say). Sources are polled once first if
        they have no value yet."""
        for s in self.sources:
            if s.at is None:
                s.poll_once()
        app = self.app
        keep = app.index, list(app.stack)
        app.stack.clear()
        app.sync()
        shots = []
        for i in range(len(app.pages)):
            app.index = i
            shots.append(Image.frombytes("RGBA", (WIDTH, HEIGHT), app.frame()))
        app.index, app.stack[:] = keep
        sheet = Image.new("RGBA", (WIDTH, max(1, len(shots)) * (HEIGHT + 4)), (60, 60, 60, 255))
        for i, shot in enumerate(shots):
            sheet.paste(shot, (0, i * (HEIGHT + 4)))
        if scale != 1:
            sheet = sheet.resize((sheet.width * scale, sheet.height * scale), Image.NEAREST)
        if path is not None:
            sheet.save(path)
        return sheet

    def start(self) -> None:
        """Start every source's thread."""
        for s in self.sources:
            if s._thread is None:
                s.start()

    def stop(self) -> None:
        for s in self.sources:
            s.stop()

    def run(self, exit: bool = False) -> int:
        """Start the sources and show the app on the Nexus until it is unplugged. Returns an
        exit status: 0 when it ran, 2 when no Nexus is connected. exit=True leaves the process
        with that status instead, at once, without waiting on source threads (see
        mycue.run.exit_now): the way to end a script that runs only for the display."""
        from mycue.run import exit_now, serve

        logging.basicConfig(level=logging.INFO, format="%(name)s: %(message)s")
        self.start()
        try:
            status = serve(self.app, brightness=self.brightness, calibration=self.calibration)
        finally:
            self.stop()
        if exit:
            exit_now(status)
        return status
