"""Tabs: the pages you swipe between, each a header card and a row of widgets.

    Tab("nas", [cpu, ram, disk], head=nas_head)
    Tab("offline", [MessageWidget(...)], visible=lambda: server.stale())

A tab lays its visible widgets out by size. A tap goes to the card under the finger (or, in a
gap or past an edge, the nearest card), and does nothing unless that card is tappable. The tab
itself opens nothing: to open something from a tab, give it a tappable card.
message, when it returns text,
replaces the widgets with one card saying it (no data yet, for instance). visible lets a tab
come and go: the app asks before every frame.

home_after makes a tab home: after that many seconds untouched anywhere else, popups
included, the screen fades to black and back in on it.

    Tab("home", [...], home_after=30)
"""

from __future__ import annotations

from collections.abc import Callable

from mycue import render as r
from mycue.app import Banner, Page
from mycue.widgets import Widget

Head = tuple[str, str, str]  # name, sub line, tone ("accent", or "warn" for trouble)


class Tab(Page):
    def __init__(
        self,
        name: str,
        widgets: list[Widget] | None = None,
        head: Callable[[float], Head] | None = None,
        sub: str = "",
        message: Callable[[], tuple[str, str] | None] | None = None,
        visible: Callable[[], bool] | None = None,
        home_after: float | None = None,
    ) -> None:
        self.name, self.home_after = name, home_after
        self.widgets = list(widgets or [])
        self._head, self.sub, self._message = head, sub, message
        self._visible = visible
        self.alerts: list[Callable[[], Banner | None]] = []
        self._boxes: list[tuple[Widget, tuple[int, int]]] = []

    def add(self, widget: Widget) -> Tab:
        self.widgets.append(widget)
        return self

    def add_alert(self, alert: Callable[[], Banner | None]) -> Tab:
        """An alert for this tab alone: its banner shows only while this tab is on screen, and
        meanwhile the tab's page dot takes its colour. App-wide alerts win; earlier wins."""
        self.alerts.append(alert)
        return self

    def visible(self) -> bool:
        return self._visible() if self._visible else True

    def head(self, now: float) -> Head:
        return self._head(now) if self._head else (self.name, self.sub, "accent")

    def draw(self, img, d, now):
        name, sub, tone = self.head(now)
        r.title(d, name, sub, tone=tone)
        msg = self._message() if self._message else None
        if msg:
            r.message(d, msg[0], msg[1])
            self._boxes = []
        else:
            shown = [w for w in self.widgets if w.visible()]
            boxes = r.slots(r.content_left(), r.content_right(), [w.size for w in shown])
            self._boxes = list(zip(shown, boxes, strict=True))
            for w, (left, right) in self._boxes:
                w.draw(d, left, right, now)
                if w.tappable:
                    r.tap_mark(d, right)

    def hit(self, x: int) -> Widget | None:
        """The widget a tap at x means: the card it lands on, or in a gap or past an edge the
        nearest card. None over the header, or when nothing is laid out."""
        if not self._boxes or x < r.content_left() - r.theme().gap // 2:
            return None

        def miss(box: tuple[int, int]) -> int:
            left, right = box
            return 0 if left <= x <= right else min(abs(x - left), abs(x - right))

        return min(self._boxes, key=lambda wb: miss(wb[1]))[0]

    def tap(self, x: int, now: float = 0.0) -> Page | None:
        w = self.hit(x)
        return w.tap(x, now) if w is not None and w.tappable else None
