"""Widgets: the cards a tab lays out in a row.

A widget draws itself into a box the tab gives it, can hide itself, and can open a popup when
its card is tapped. Most widgets are a StatWidget: a function returning a Tile (label, value,
meter, status) and, optionally, the source it reads, so it greys out when that goes stale.

    StatWidget(lambda: Tile("CPU", pct(stats().cpu), stats().cpu), source=nas)
    StatWidget(read_trades, visible=lambda: connected(status))
    ClockWidget(width=92)
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from PIL import ImageDraw

from mycue import poll
from mycue import render as r
from mycue.app import Page
from mycue.poll import Poller


class Widget:
    """One card in a tab's row.

    size is a float share of the row (1.0 by default) or an int fixed width in pixels, gap
    included.
    """

    size: float | int = 1.0

    def visible(self) -> bool:
        return True

    def draw(self, d: ImageDraw.ImageDraw, left: int, right: int, now: float) -> None:
        raise NotImplementedError

    @property
    def tappable(self) -> bool:
        """True when tapping this card opens something. By default, whether a subclass
        overrides tap(); override this when that depends on state."""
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
    would be empty shows no tap mark and ignores taps."""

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
    ) -> None:
        self.read, self.source, self.size, self.clocked = read, source, size, clocked
        self.track = track
        self._visible, self._tap, self._tap_when = visible, tap, tap_when

    def visible(self) -> bool:
        return self._visible() if self._visible else True

    def draw(self, d, left, right, now):
        with poll.tracking() as used:
            tile = self.read(now) if self.clocked else self.read()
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

    def __init__(self, size: int = 92, fmt: str = "%H:%M", px: int | None = None) -> None:
        self.size, self.fmt, self.px = size, fmt, px

    def draw(self, d, left, right, now):
        r.card(d, left, right)
        text = datetime.fromtimestamp(now).strftime(self.fmt)
        t = r.theme()
        px = self.px or t.clock_size
        d.text(((left + right) // 2, (t.top + t.bottom) // 2 + 1), text, font=r.value_font(px),
               fill=t.text, anchor="mm")  # fmt: skip


class MessageWidget(Widget):
    """One line of text on a card, for a tab with nothing else to say."""

    def __init__(self, text: Callable[[], str], tone: str = "dim") -> None:
        self.text, self.tone = text, tone

    def draw(self, d, left, right, now):
        r.message(d, self.text(), self.tone, x0=left)
