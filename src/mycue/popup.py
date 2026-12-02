"""Popups: tabs opened over a tab by a tap.

A popup holds one or more tabs and shows one at a time. Swipes move between them (with one
tab, the swipe goes to it first, so a log scrolls), taps go to the one shown, and nothing
passes through to the tab underneath. A popup never opens another popup: a tap inside one
that would open something does nothing.

How it closes is set with exits, any of:
  "double_tap"   two taps in quick succession; the first shows "tap again"
  "idle"         `idle` seconds untouched (30 by default)
  "swipe_back"   swiping back (toward the left page) while on the first tab
It also closes as soon as it stops being relevant (its source went away), whatever exits say.

transition is how it opens, closes and changes tab by gesture: "cut" (the default) or
"fade", out to black and in again. Closing by itself (idle, or no longer relevant) always
fades.

    Popup(EventLog(events), Tab("detail", [...]), exits={"swipe_back", "idle"}, idle=30,
          transition="fade")
    Popup(Tab("nas", [cpu, ram]), relevant=lambda: not nas.stale())

Or subclass it and draw.
"""

from __future__ import annotations

from collections.abc import Callable

from mycue import render as r
from mycue.app import CLOSE, TRANSITIONS, Page

DOUBLE_TAP_S = 0.6  # most time between the two taps that close a popup
IDLE_S = 30.0  # a popup closes after this long untouched
EXITS = frozenset({"double_tap", "idle", "swipe_back"})
DEFAULT_EXITS = frozenset({"double_tap", "idle"})


class Popup(Page):
    def __init__(
        self,
        *tabs: Page,
        relevant: Callable[[], bool] | None = None,
        exits: set[str] | frozenset[str] = DEFAULT_EXITS,
        idle: float = IDLE_S,
        transition: str = "cut",
    ) -> None:
        unknown = set(exits) - EXITS
        if unknown:
            raise ValueError(f"unknown popup exits: {sorted(unknown)}")
        if transition not in TRANSITIONS:
            raise ValueError(f"unknown transition {transition!r}, not one of {TRANSITIONS}")
        self.exits, self.idle, self.transition = frozenset(exits), idle, transition
        self.touched: float | None = None
        self.first_tap: float | None = None
        self.tabs = list(tabs)
        self.index = 0
        self._relevant = relevant

    def shown(self) -> list[Page]:
        """The tabs to show now, the ones whose visible() is true."""
        return [t for t in self.tabs if t.visible()]

    @property
    def tab(self) -> Page | None:
        shown = self.shown()
        if not shown:
            return None
        self.index = min(self.index, len(shown) - 1)
        return shown[self.index]

    def opened(self, now: float) -> None:
        self.touched = now

    def tap(self, x: int, now: float = 0.0) -> object | None:
        self.touched = now
        if self.closing(now):
            return CLOSE
        if "double_tap" in self.exits:
            self.first_tap = now
        tab = self.tab
        if tab is not None:
            tab.tap(x, now)  # whatever it would open is dropped: no popups in popups
        return None

    def swipe(self, kind: str, now: float = 0.0) -> bool:
        self.touched = now
        self.first_tap = None
        return self.scroll(kind, now)

    def scroll(self, kind: str, now: float) -> bool:
        """A swipe inside the popup: True keeps it open, False closes it (swipe_back from the
        first tab). No swipe passes through to the tab underneath."""
        shown = self.shown()
        if len(shown) == 1 and shown[0].swipe(kind, now):
            return True
        step = 1 if kind == "swipe_left" else -1
        if step < 0 and self.index == 0:
            return "swipe_back" not in self.exits
        self.index = max(0, min(len(shown) - 1, self.index + step))
        return True

    def draw(self, img, d, now):
        tab = self.tab
        if tab is None:
            r.title(d, "", "tap again" if self.closing(now) else "")
            r.message(d, "nothing to show", "dim")
            return
        tab.draw(img, d, now)
        head = getattr(tab, "head", None)
        if self.closing(now) and head is not None:
            name, _, tone = head(now)
            r.title(d, name, "tap again", tone)
        r.dots(d, len(self.shown()), self.index)

    def closing(self, now: float) -> bool:
        """A first tap has armed the close and a second would close it."""
        return (
            "double_tap" in self.exits
            and self.first_tap is not None
            and now - self.first_tap <= DOUBLE_TAP_S
        )

    def still_relevant(self) -> bool:
        """relevant when given; else true while every popup among the tabs still is."""
        if self._relevant is not None:
            return self._relevant()
        return all(t.still_relevant() for t in self.tabs if isinstance(t, Popup))

    def expired(self, now: float) -> bool:
        if not self.still_relevant():
            return True
        if "idle" not in self.exits:
            return False
        if self.touched is None:
            self.touched = now
        return now - self.touched > self.idle
