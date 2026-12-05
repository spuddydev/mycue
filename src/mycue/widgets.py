"""Widgets: the cards a tab lays out in a row.

A widget draws itself into a box the tab gives it, can hide itself, and can open a popup when
its card is tapped. Most widgets are a StatWidget: a function returning a Tile (label, value,
meter, status) and, optionally, the source it reads, so it greys out when that goes stale.

    StatWidget(lambda: Tile("CPU", pct(stats().cpu), stats().cpu), source=nas)
    StatWidget(read_trades, visible=lambda: connected(status))
    ClockWidget(width=92)
    ButtonWidget("BACKUP", run_backup)
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from datetime import datetime

from PIL import ImageDraw

from mycue import poll
from mycue import render as r
from mycue.app import Page
from mycue.faults import faults
from mycue.media import Drawable
from mycue.poll import Poller
from mycue.theme import STAT_ERRORS

log = logging.getLogger(__name__)


class Widget:
    """One card in a tab's row.

    size is a float share of the row (1.0 by default) or an int fixed width in pixels, gap
    included. radius, when set, rounds this card's corners instead of the theme's: the tab
    draws the card in its theme with that radius, so any drawing that reads Theme.radius
    (render.card, a picture's corners) follows it.
    """

    size: float | int = 1.0
    radius: int | None = None  # this card's corners, Theme.radius when None
    error_tone: str | None = None  # this card's error colour, Theme.error_tone when None
    error_detail: bool | None = None  # show the exception when broken, the Theme's when None

    def visible(self) -> bool:
        return True

    def draw(self, d: ImageDraw.ImageDraw, left: int, right: int, now: float) -> None:
        raise NotImplementedError

    @property
    def tappable(self) -> bool:
        """True when tapping this card opens something. By default that is whether a subclass
        overrides tap(). Override this when it depends on state."""
        return type(self).tap is not Widget.tap

    def tap(self, x: int, now: float = 0.0) -> Page | None:
        """A popup to open when this card is tapped, or None."""
        return None


class StatWidget(Widget):
    """A stat card from read(), which returns a Tile. With clocked=True read takes the frame's
    time, read(now), so a card can count down or flip state between polls.

    The card greys out while any source whose .value read() touched has gone stale, or source
    when given. track=False skips the first: for a summary that reports staleness itself,
    like the issues count, which is current even when its sources are not.

    tap_when, a function, makes a tap card tappable only while it is true: a card whose log
    would be empty shows no tap mark and ignores taps.

    When read raises the card shows "--" under label, and the error is logged once. With
    error="card" (or Theme.stat_error="card") it shows an error card instead."""

    def __init__(
        self,
        read: Callable[[], r.Tile] | Callable[[float], r.Tile],
        source: Poller | None = None,
        visible: Callable[[], bool] | None = None,
        tap: Callable[[], Page] | None = None,
        size: float | int = 1.0,
        clocked: bool = False,
        track: bool = True,
        tap_when: Callable[[], bool] | None = None,
        label: str = "",
        error: str | None = None,
    ) -> None:
        self.read, self.source, self.size, self.clocked = read, source, size, clocked
        if error is not None and error not in STAT_ERRORS:
            raise ValueError(f"error must be one of {STAT_ERRORS}")
        self.label, self.error = label, error
        self.track = track
        self._visible, self._tap, self._tap_when = visible, tap, tap_when

    def visible(self) -> bool:
        return self._visible() if self._visible else True

    def draw(self, d, left, right, now):
        with poll.tracking() as used:
            try:
                tile = self.read(now) if self.clocked else self.read()
                faults.ok((id(self), "read"), f"stat {self.label!r}")
            except Exception as e:
                if (self.error or r.theme().stat_error) == "card":
                    raise  # the tab draws an error card in its place
                faults.fail((id(self), "read"), f"stat {self.label!r}", e)
                tile = r.Tile(self.label, "--")
        if not self.track:
            used.clear()
        if self.source is not None:
            used.add(self.source)
        stale = any(p.stale() for p in used)
        r.tile(d, left, right, tile, dim=stale, tappable=self.tappable)

    @property
    def tappable(self) -> bool:
        return self._tap is not None and (self._tap_when is None or bool(self._tap_when()))

    def tap(self, x, now=0.0):
        return self._tap() if self.tappable else None


class ClockWidget(Widget):
    """The time, large, on its own card."""

    def __init__(self, size: int = 92, fmt: str | None = None, px: int | None = None) -> None:
        self.size, self.fmt, self.px = size, fmt, px

    def draw(self, d, left, right, now):
        r.card(d, left, right)
        t = r.theme()
        text = datetime.fromtimestamp(now).strftime(self.fmt or t.clock_format)
        px = self.px or t.clock_size
        d.text(((left + right) // 2, (t.top + t.bottom) // 2 + 1), text, font=r.value_font(px),
               fill=t.text, anchor="mm")  # fmt: skip


class MessageWidget(Widget):
    """One line of text on a card, for a tab with nothing else to say."""

    def __init__(self, text: Callable[[], str], tone: str | None = None) -> None:
        self.text, self.tone = text, tone  # tone: Theme.text_tone when None

    def draw(self, d, left, right, now):
        r.message(d, self.text(), self.tone or r.theme().text_tone, x0=left)


class ButtonWidget(Widget):
    """A card that runs action() when tapped, on a thread of its own so the display keeps
    drawing. With confirm the first tap arms it, "tap again", and a second tap within arm_for
    seconds runs it, so brushing the strip runs nothing.

    The card says what is happening: text while idle, then "running", then "done" or
    "failed" for show_for seconds. A raise is a failure, logged with its error. Taps do
    nothing while it runs. Running a command is the action's job: subprocess.run in it.
    confirm, arm_for and show_for default to the theme's button_confirm, confirm_for and
    button_show_for."""

    def __init__(
        self,
        label: str,
        action: Callable[[], object],
        confirm: bool | None = None,
        text: str | None = None,
        visible: Callable[[], bool] | None = None,
        size: float | int = 1.0,
        arm_for: float | None = None,
        show_for: float | None = None,
    ) -> None:
        self.label, self.action, self.confirm, self.text = label, action, confirm, text
        self._visible, self.size = visible, size
        self.arm_for, self.show_for = arm_for, show_for
        self.state = "idle"  # idle, armed, running, done or failed
        self.error: str | None = None
        self._since: float | None = None  # when armed, or when done or failed was first drawn

    def visible(self) -> bool:
        return self._visible() if self._visible else True

    @property
    def tappable(self) -> bool:
        return self.state != "running"

    def tap(self, x: int, now: float = 0.0) -> Page | None:
        self._expire(now)
        if self.state == "running":
            return None
        confirm = r.theme().button_confirm if self.confirm is None else self.confirm
        if confirm and self.state != "armed":
            self.state, self._since = "armed", now
            return None
        self.state, self._since, self.error = "running", None, None
        threading.Thread(target=self._run, name=f"button {self.label}", daemon=True).start()
        return None

    def _run(self) -> None:
        try:
            self.action()
            self.state = "done"
        except Exception as e:  # noqa: BLE001 - a failing action never takes the display down
            self.error = f"{type(e).__name__}: {e}"
            log.warning("button %s failed: %s", self.label, self.error)
            self.state = "failed"
        poll.updated.set()  # show the outcome now, not at the next idle redraw

    def _expire(self, now: float) -> None:
        if self.state in ("done", "failed") and self._since is None:
            self._since = now
        t = r.theme()
        arm_for = t.confirm_for if self.arm_for is None else self.arm_for
        show_for = t.button_show_for if self.show_for is None else self.show_for
        hold = arm_for if self.state == "armed" else show_for
        since = now if self._since is None else self._since
        if self.state in ("armed", "done", "failed") and now - since > hold:
            self.state, self._since = "idle", None

    def draw(self, d, left, right, now):
        self._expire(now)
        value, tone = {
            "idle": (self.text or r.theme().button_text, "text"),
            "armed": ("tap again", "warn"),
            "running": ("running", "dim"),
            "done": ("done", "good"),
            "failed": ("failed", "bad"),
        }[self.state]
        r.tile(d, left, right, r.Tile(self.label, value, tone=tone), tappable=self.tappable)


class PictureWidget(Widget):
    """A picture on a card: a still or an animated GIF (see mycue.media).

    card=False drops the card, so the picture fills the box to the edges with square corners.
    fit and smooth: the picture's own, else these, else the Theme's (image_fit, image_smooth).
    """

    def __init__(
        self,
        picture: Drawable,
        size: float | int = 1.0,
        card: bool = True,
        fit: str | None = None,
        smooth: bool | None = None,
        visible: Callable[[], bool] | None = None,
    ) -> None:
        self.picture, self.size, self.card = picture, size, card
        self.fit, self.smooth, self._visible = fit, smooth, visible

    def visible(self) -> bool:
        return self._visible() if self._visible else True

    def draw(self, d, left, right, now):
        t = r.theme()
        if self.card:
            r.card(d, left, right)
        box = (left, t.top, right, t.bottom)
        radius = t.radius if self.card else 0
        r.picture(r.image_of(d), self.picture, box, now, self.fit, self.smooth, radius)


class ErrorWidget(Widget):
    """An error card standing in for a card that could not be made, such as a picture whose
    file is missing. It opens nothing."""

    def __init__(self, text: str, size: float | int = 1.0) -> None:
        self.text, self.size = text, size

    def draw(self, d, left, right, now):
        r.error_card(d, left, right, self.text, self.error_tone, self.error_detail)
