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

theme restyles one tab: a Theme, or a dict of Theme fields changed from the app's, such as
its colours (bg for the surface, panel for the cards), card_opacity, margin and gap.

    Tab("music", [...], theme={"bg": "#1a1030", "panel": "#2a1848"})
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

from mycue import render as r
from mycue.app import Banner, Page
from mycue.faults import faults
from mycue.media import Drawable
from mycue.theme import Theme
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
        theme: Theme | Mapping[str, Any] | None = None,
    ) -> None:
        self.name, self.home_after = name, home_after
        if isinstance(theme, Mapping):
            Theme().replace(**theme)  # unknown fields and bad values fail here, not mid-frame
        self._theme = theme
        self._styled: tuple[Theme, Theme] | None = None  # (app theme, this tab's) cached
        self.widgets = list(widgets or [])
        self._head, self.sub, self._message = head, sub, message
        self._visible = visible
        self.alerts: list[Callable[[], Banner | None]] = []
        self._boxes: list[tuple[Widget, tuple[int, int]]] = []
        self._card_themes: dict[tuple[int, int], tuple[Theme, Theme]] = {}

    def add(self, widget: Widget) -> Tab:
        self.widgets.append(widget)
        return self

    def add_alert(self, alert: Callable[[], Banner | None]) -> Tab:
        """An alert for this tab alone. Its banner shows only while this tab is on screen, and
        meanwhile the tab's page dot takes its colour. App-wide alerts
        come first, then earlier ones."""
        self.alerts.append(alert)
        return self

    def visible(self) -> bool:
        return self._visible() if self._visible else True

    def head(self, now: float) -> Head:
        return self._head(now) if self._head else (self.name, self.sub, "accent")

    def theme(self) -> Theme:
        """The theme this tab draws in: its own, or the app's with its changes."""
        base = r.theme()
        if self._theme is None:
            return base
        if isinstance(self._theme, Theme):
            return self._theme
        if self._styled is None or self._styled[0] is not base:
            self._styled = (base, base.replace(**self._theme))
        return self._styled[1]

    def draw(self, img, d, now):
        t = self.theme()
        if t is r.theme():
            self._draw(img, d, now)
            return
        with r.using(t):
            d.rectangle([0, 0, r.WIDTH, r.HEIGHT], fill=t.bg)
            r.backdrop(img, now)
            self._draw(img, d, now)

    def _draw(self, img, d, now):
        try:
            name, sub, tone = self.head(now)
            faults.ok((id(self), "head"), f"tab {self.name!r} header")
        except Exception as e:  # noqa: BLE001 - a broken header shows as one
            faults.fail((id(self), "head"), f"tab {self.name!r} header", e)
            name, sub, tone = self.name, "error", r.theme().error_tone
        r.title(d, name, sub, tone=tone)
        try:
            msg = self._message() if self._message else None
            faults.ok((id(self), "message"), f"tab {self.name!r} message")
        except Exception as e:  # noqa: BLE001
            text = faults.fail((id(self), "message"), f"tab {self.name!r} message", e)
            self._boxes = []
            r.error_card(d, r.content_left(), r.content_right(), text)
            return
        if msg:
            r.message(d, msg[0], msg[1])
            self._boxes = []
            return
        shown = [w for w in self.widgets if self._visible_widget(w)]
        boxes = r.slots(r.content_left(), r.content_right(), [w.size for w in shown])
        self._boxes = list(zip(shown, boxes, strict=True))
        for w, (left, right) in self._boxes:
            with r.using(self._card_theme(w)):
                self._draw_widget(img, d, w, left, right, now)

    def _visible_widget(self, w: Widget) -> bool:
        """w.visible(), or True when it raises, so its error card shows."""
        try:
            shown = w.visible()
            faults.ok((id(w), "visible"), f"{_what(w)} visible")
            return shown
        except Exception as e:  # noqa: BLE001
            faults.fail((id(w), "visible"), f"{_what(w)} visible", e)
            return True

    def _draw_widget(self, img, d, w: Widget, left: int, right: int, now: float) -> None:
        """Draw one card, or an error card in its place if it raises."""
        key = (id(w), "draw")
        before = img.crop((left, 0, right + 1, r.HEIGHT))  # to undo a half-drawn card
        hidden = faults.broken((id(w), "visible"))
        if hidden:
            r.error_card(d, left, right, hidden, getattr(w, "error_tone", None),
                         getattr(w, "error_detail", None))  # fmt: skip
            return
        try:
            w.draw(d, left, right, now)
            if w.tappable:
                r.tap_mark(d, right)
            faults.ok(key, _what(w))
        except Exception as e:  # noqa: BLE001 - a broken card never takes the tab down
            text = faults.fail(key, _what(w), e)
            img.paste(before, (left, 0))
            r.error_card(d, left, right, text, getattr(w, "error_tone", None),
                         getattr(w, "error_detail", None))  # fmt: skip

    def _card_theme(self, w: Widget) -> Theme:
        """The theme a card draws in: the tab's, with the card's own radius if it has one."""
        t = r.theme()
        radius = getattr(w, "radius", None)
        if radius is None or radius == t.radius:
            return t
        key = (id(t), radius)
        cached = self._card_themes.get(key)
        if cached is None or cached[0] is not t:
            cached = self._card_themes[key] = (t, t.replace(radius=radius))
        return cached[1]

    def hit(self, x: int) -> Widget | None:
        """The widget a tap at x means: the card it lands on, or in a gap or past an edge the
        nearest card. None over the header, or when nothing is laid out. Laid out in the
        theme in use: tap() calls it in the tab's."""
        if not self._boxes or x < r.content_left() - r.theme().gap // 2:
            return None

        def miss(box: tuple[int, int]) -> int:
            left, right = box
            return 0 if left <= x <= right else min(abs(x - left), abs(x - right))

        return min(self._boxes, key=lambda wb: miss(wb[1]))[0]

    def tap(self, x: int, now: float = 0.0) -> Page | None:
        """The tapped card's popup, or None. A broken card, or one whose tap raises, opens
        nothing."""
        with r.using(self.theme()):
            w = self.hit(x)
            if w is None or faults.broken((id(w), "draw")) or faults.broken((id(w), "visible")):
                return None
            try:
                return w.tap(x, now) if w.tappable else None
            except Exception as e:  # noqa: BLE001
                faults.fail((id(w), "tap"), f"{_what(w)} tap", e)
                return None


class Slide(Page):
    """A page that is one picture over the whole screen, with no header or cards: a still or
    an animated GIF swiped to like a tab. It opens nothing when tapped.

    fit and smooth: the picture's own, else these, else the Theme's. visible and home_after
    work as for a Tab. theme, as for a Tab, sets the colours and background behind it.
    """

    def __init__(
        self,
        picture: Drawable,
        name: str = "slide",
        fit: str | None = None,
        smooth: bool | None = None,
        visible: Callable[[], bool] | None = None,
        home_after: float | None = None,
        theme: Theme | Mapping[str, Any] | None = None,
    ) -> None:
        self.picture, self.name, self.fit, self.smooth = picture, name, fit, smooth
        self._visible, self.home_after = visible, home_after
        self._tab = Tab(name, theme=theme)  # for the theme it draws in

    def visible(self) -> bool:
        return self._visible() if self._visible else True

    def draw(self, img, d, now):
        t = self._tab.theme()
        with r.using(t):
            if self._tab._theme is not None:  # the app drew its own background
                d.rectangle([0, 0, r.WIDTH, r.HEIGHT], fill=t.bg)
                r.backdrop(img, now)
            r.picture(img, self.picture, (0, 0, r.WIDTH - 1, r.HEIGHT - 1), now, self.fit,
                      self.smooth)  # fmt: skip


def _what(w: Widget) -> str:
    """A widget, named for the log."""
    label = getattr(w, "label", None)
    return f"{type(w).__name__} {label!r}" if label else type(w).__name__
