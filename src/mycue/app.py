"""Pages, swiping between them, pop-up pages opened by a tap, and a priority banner."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from datetime import datetime
from typing import Any

from PIL import Image, ImageDraw

from mycue import render as r
from mycue.device import Gesture
from mycue.faults import faults
from mycue.theme import DEFAULT, TRANSITIONS, Theme  # noqa: F401 - TRANSITIONS re-exported

log = logging.getLogger(__name__)

CLOSE = object()  # returned from a pop-up page's tap to close it


def ease(p: float) -> float:
    return 1 - (1 - p) ** 3


class Page:
    name = "page"

    def draw(self, img: Image.Image, d: ImageDraw.ImageDraw, now: float) -> None:
        raise NotImplementedError

    def visible(self) -> bool:
        """False hides this page from the swipe order for now."""
        return True

    def opened(self, now: float) -> None:
        """Called when this page opens as a pop-up."""

    def tap(self, x: int, now: float = 0.0) -> Page | object | None:
        """Handle a tap. Return a page to open on top, CLOSE to close this pop-up, or None."""
        return None

    def swipe(self, kind: str, now: float = 0.0) -> bool:
        """Handle a swipe inside the page. True when it was used (no page change)."""
        return False

    def expired(self, now: float) -> bool:
        """For a pop-up page: True once it should close by itself."""
        return False


class Banner:
    """A full-screen alert that takes over until tapped away, keyed by what it is about.

    confirm: hide on a second tap, the first showing "tap again" (Theme.alert_confirm when
    None). dismiss: a function. While it returns true the banner is hidden as if tapped.
    switch: for a tab's alert, jump to that tab when it starts holding (Theme.alert_switch
    when None)."""

    def __init__(
        self,
        key: str,
        text: str,
        sub: str = "",
        tone: str | None = None,
        confirm: bool | None = None,
        dismiss: Callable[[], bool] | None = None,
        switch: bool | None = None,
    ) -> None:
        self.key, self.text, self.sub, self._tone = key, text, sub, tone
        self.confirm, self.dismiss, self._switch = confirm, dismiss, switch
        self.armed = False  # set while drawn: a first tap is waiting for the second

    @property
    def tone(self) -> str:
        """The banner's colour: its own, or Theme.alert_tone."""
        return r.theme().alert_tone if self._tone is None else self._tone

    @property
    def switch(self) -> bool:
        """For a tab's alert: jump to the tab when it starts holding (Theme.alert_switch)."""
        return r.theme().alert_switch if self._switch is None else self._switch

    def confirms(self) -> bool:
        return r.theme().alert_confirm if self.confirm is None else self.confirm

    def hint(self) -> str:
        if self.armed:
            return "TAP AGAIN TO HIDE"
        return "TAP TWICE TO HIDE" if self.confirms() else "TAP TO HIDE"

    def draw(self, img: Image.Image, d: ImageDraw.ImageDraw, now: float) -> None:
        """A dark card tinted toward the alert's colour, a stripe and badge in full colour,
        and the words in text inks: urgent without a wall of saturated red."""
        t = r.theme()
        colour = r.ink(self.tone)
        x0, x1 = t.margin, r.WIDTH - t.margin
        r.card(d, x0, x1, fill=r.mix(t.panel, colour, 0.18))
        d.rounded_rectangle([x0, t.top, x0 + 5, t.bottom], radius=3, fill=colour)
        cx, cy = x0 + 26, (t.top + t.bottom) // 2
        d.ellipse([cx - 11, cy - 11, cx + 11, cy + 11], fill=colour)
        bang = r.font(17, style="Bold")
        d.text((cx, cy), "!", font=bang, fill=t.bg, anchor="mm")
        tx = cx + 20
        hint = r.font(9, style=t.label_style)
        width = x1 - tx - 20 - int(d.textlength(self.hint(), font=hint))  # clear of the hint
        size = r.fit(d, self.text, 22, width, style=t.title_style)
        d.text((tx, t.top + (2 if self.sub else 9)), self.text,
               font=r.font(size, style=t.title_style), fill=t.text)  # fmt: skip
        if self.sub:
            sub, ssize = r.clip(d, self.sub, 11, width, style=t.text_style)
            d.text((tx, t.top + 27), sub, font=r.font(ssize, style=t.text_style), fill=t.dim)
        d.text((x1 - 10, cy), self.hint(), font=hint, fill=r.mix(colour, t.text, 0.3), anchor="rm")


class Alerts:
    """Alert functions and what has happened to their banner: when it was first shown, whether
    it was tapped away, and a first tap waiting for its second. Earlier alerts win."""

    def __init__(self, fns: list[Callable[[], Banner | None]] | None = None) -> None:
        self.fns = fns if fns is not None else []
        self.key: str | None = None  # the banner holding
        self.shown_at: float | None = None
        self.dismissed: str | None = None
        self.armed_at: float | None = None
        self.switched: str | None = None  # the key a switch to this tab was made for

    def first(self) -> Banner | None:
        for fn in self.fns:
            b = fn()
            if b is not None:
                return b
        return None

    def holding(self, now: float, shown: bool, timeout: float | None) -> Banner | None:
        """The banner to show, or None when nothing holds or it was hidden. shown: whether it
        is on screen now, which starts its timeout."""
        b = self.first()
        if b is None:
            self.key = self.shown_at = self.dismissed = self.armed_at = self.switched = None
            return None
        if b.key != self.key:
            self.key, self.shown_at, self.armed_at = b.key, None, None
        if b.dismiss is not None and _true(b.dismiss):
            self.dismissed = b.key
        if shown and self.shown_at is None:
            self.shown_at = now
        if timeout is not None and self.shown_at is not None and now - self.shown_at > timeout:
            self.dismissed = b.key
        if b.key == self.dismissed:
            return None
        if self.armed_at is not None and now - self.armed_at > r.theme().confirm_for:
            self.armed_at = None
        b.armed = self.armed_at is not None
        return b

    def tap(self, b: Banner, now: float) -> None:
        """A tap on the banner: hide it, or with confirm arm it for a second tap."""
        if b.confirms() and self.armed_at is None:
            self.armed_at = now
        else:
            self.dismissed, self.armed_at = b.key, None


def _true(fn: Callable[[], bool]) -> bool:
    try:
        return bool(fn())
    except Exception as e:  # noqa: BLE001 - a failing check never takes the display down
        log.debug("alert dismiss check failed: %s", e)
        return False


def _name(page: Page) -> str:
    return f"{type(page).__name__} {getattr(page, 'name', '')!r}"


def _guard(page: Page, what: str, fn: Callable[[], Any]) -> Any:
    """fn(), or None when it raises: a page's tap, swipe or opening never takes the app down."""
    try:
        return fn()
    except Exception as e:  # noqa: BLE001
        faults.fail((id(page), what), f"{_name(page)} {what}", e)
        return None


def _shown(page: Page) -> bool:
    """page.visible(), or True when it raises, so its error shows."""
    try:
        return page.visible()
    except Exception as e:  # noqa: BLE001
        faults.fail((id(page), "visible"), f"{_name(page)} visible", e)
        return True


def _expired(page: Page, now: float) -> bool:
    """page.expired(now). A popup whose check raises closes."""
    try:
        return page.expired(now)
    except Exception as e:  # noqa: BLE001
        faults.fail((id(page), "expired"), f"{_name(page)} expired", e)
        return True


def _draw_page(page: Page, img: Image.Image, d: ImageDraw.ImageDraw, now: float) -> None:
    """page.draw, or when it raises, its name and an error card over what it drew."""
    key = (id(page), "draw")
    try:
        page.draw(img, d, now)
        faults.ok(key, f"{_name(page)} draw")
    except Exception as e:  # noqa: BLE001 - a broken page shows as one and the others still work
        text = faults.fail(key, f"{_name(page)} draw", e)
        t = r.theme()
        d.rectangle([0, 0, r.WIDTH, r.HEIGHT], fill=t.bg)
        r.title(d, getattr(page, "name", "page"), "error", tone=t.error_tone)
        r.error_card(d, r.content_left(), r.content_right(), text)


class ErrorPage(Page):
    """A page standing in for one that could not be made: its name and an error card."""

    def __init__(self, name: str, text: str) -> None:
        self.name, self.text = name, text

    def draw(self, img, d, now):
        r.title(d, self.name, "error", tone=r.theme().error_tone)
        r.error_card(d, r.content_left(), r.content_right(), self.text)


class ClockPage(Page):
    name = "clock"

    def draw(self, img, d, now):
        t = datetime.fromtimestamp(now)
        r.title(d, t.strftime("%a"), t.strftime("%d %b"))
        th = r.theme()
        r.card(d, r.content_left(), r.content_right())
        d.text((r.content_left() + 10, th.top + 1), t.strftime("%H:%M"), font=r.value_font(34),
               fill=th.text)  # fmt: skip


class App:
    def __init__(
        self,
        pages: list[Page] | Callable[[], list[Page]] | None = None,
        banner: Callable[[], Banner | None] | None = None,
        clock: Callable[[], float] = time.time,
        theme: Theme | None = None,
        banner_timeout: float | None | object = DEFAULT,
    ) -> None:
        """Tabs are added with add_tab and alerts with add_alert. The swipe order is the tabs
        whose visible() is true, asked again before each frame and gesture. pages may instead
        be a fixed list or a function returning one.

        theme is what everything draws in (the default Theme() when None). banner_timeout is
        how long a banner shows before hiding as if tapped. None keeps it up until tapped, and
        left out it is the theme's alert_timeout.
        """
        self.theme = theme or Theme()
        self._banner_timeout = banner_timeout
        self.tabs: list[Page] = []
        self.alerts: list[Callable[[], Banner | None]] = [banner] if banner else []
        if pages is None:
            self._source = lambda: [t for t in self.tabs if _shown(t)]
        else:
            self._source = pages if callable(pages) else (lambda: pages)
        self.pages: list[Page] = list(self._source())
        self.index = 0
        self.stack: list[Page] = []
        self._alerts = Alerts(self.alerts)
        self._tab_alerts: dict[int, Alerts] = {}  # by id(tab), for tabs with alerts
        self._shown: Alerts | None = None  # whose banner is on screen
        self._marks: dict[int, str] = {}  # page index -> tone of a tab alert waiting there
        self._clock = clock
        self.wake_in: float | None = None  # seconds until the last frame drawn changes
        self._slide: list[int] | None = None  # from, to, released dx, frames shown
        self._fade: list | None = None  # the image faded from, frames shown
        self._last: bytes | None = None  # the frame last shown
        self._touched = clock()  # the last gesture or drag, for the return home

    def add_tab(self, tab: Page) -> App:
        """Add a tab at the end of the swipe order."""
        self.tabs.append(tab)
        self.sync()
        return self

    def add_alert(self, alert: Callable[[], Banner | None]) -> App:
        """Add an alert: a function returning a banner while it holds. Earlier alerts win."""
        self.alerts.append(alert)
        return self

    def sync(self) -> None:
        """Take up a changed page list, staying on the same page when it is still there."""
        new = list(self._source())
        if new == self.pages:
            return
        cur = self.pages[self.index] if self.pages else None
        self.pages = new
        self._slide = None
        self.index = new.index(cur) if cur in new else max(0, min(self.index, len(new) - 1))

    @property
    def current(self) -> Page:
        return self.stack[-1] if self.stack else self.pages[self.index]

    @property
    def banner_timeout(self) -> float | None:
        """Seconds a banner shows before hiding as if tapped. None waits for the tap. The
        theme's alert_timeout unless App was given one."""
        if self._banner_timeout is DEFAULT:
            return self.theme.alert_timeout
        return self._banner_timeout  # type: ignore[return-value]

    @banner_timeout.setter
    def banner_timeout(self, value: float | None) -> None:
        self._banner_timeout = value

    def _tab_slot(self, page: Page) -> Alerts | None:
        fns = getattr(page, "alerts", None)
        if not fns:
            return None
        slot = self._tab_alerts.get(id(page))
        if slot is None:
            slot = self._tab_alerts[id(page)] = Alerts(fns)
        return slot

    def active_banner(self) -> Banner | None:
        """The banner on screen: an app-wide alert's, else the shown tab's own alert's (with
        no popup open over it). App-wide alerts win."""
        with r.using(self.theme):
            now = self._clock()
            b = self._alerts.holding(now, True, self.banner_timeout)
            self._shown = self._alerts if b is not None else None
            if b is None and not self.stack and self.pages:
                slot = self._tab_slot(self.pages[self.index])
                if slot is not None:
                    b = slot.holding(now, True, self.banner_timeout)
                    if b is not None:
                        self._shown, slot.switched = slot, b.key
            return b

    def _tab_banner_up(self) -> bool:
        """Whether the banner on screen is the shown tab's own, which a swipe may leave."""
        return self.active_banner() is not None and self._shown is not self._alerts

    def _watch_tabs(self, now: float) -> None:
        """Tab alerts on tabs not shown: mark their page dots, and jump to one that switches."""
        self._marks = {}
        for i, page in enumerate(self.pages):
            slot = self._tab_slot(page)
            if slot is None or (i == self.index and not self.stack):
                continue
            b = slot.holding(now, False, self.banner_timeout)
            if b is None:
                continue
            self._marks[i] = b.tone
            if b.switch and slot.switched != b.key and self._alerts.first() is None:
                slot.switched = b.key
                self.stack.clear()
                self.index, self._slide, self._touched = i, None, now
                self.fade()

    def _view(self) -> tuple:
        """What is on screen, as far as transitions care: the tab, the popup and its tab."""
        top = self.stack[-1] if self.stack else None
        return self.index, id(top) if top else None, getattr(top, "index", None)

    def fade(self) -> None:
        """Fade what is on screen out to black, then fade in whatever is shown next."""
        if self._last is not None:
            img = Image.frombytes("RGBA", (r.WIDTH, r.HEIGHT), self._last)
            self._fade, self._slide = [img, 0], None

    def home(self) -> int | None:
        """The index of the first shown tab with home_after set, if any."""
        for i, page in enumerate(self.pages):
            if getattr(page, "home_after", None) is not None:
                return i
        return None

    def _go_home(self, now: float) -> None:
        """Fade back to the home tab once it has been left alone long enough elsewhere."""
        i = self.home()
        if i is None or self._fade is not None or self._slide is not None:
            return
        if (self.stack or self.index != i) and now - self._touched > self.pages[i].home_after:
            self.fade()
            self.stack.clear()
            self.index = i
            self._touched = now

    def handle(self, g: Gesture) -> None:
        with r.using(self.theme):
            self._handle_themed(g)

    def _handle_themed(self, g: Gesture) -> None:
        self._touched = self._clock()
        top = self.stack[-1] if self.stack else None
        before = self._view()
        self._handle(g)
        if self._view() == before:
            return
        after = self.stack[-1] if self.stack else None
        # a popup opening, closing or changing tab moves the way that popup says
        popup = after if after is not None else top
        if popup is not None and getattr(popup, "transition", "cut") == "fade":
            self.fade()

    def _handle(self, g: Gesture) -> None:
        self.sync()
        banner = self.active_banner()
        tab_banner = banner is not None and self._shown is not self._alerts
        if banner is not None and self._shown is not None:
            if g.kind == "tap":
                self._shown.tap(banner, self._clock())
            if not (tab_banner and g.kind in ("swipe_left", "swipe_right")):
                return
        now = self._clock()
        page = self.current
        if g.kind == "tap":
            opened = _guard(page, "tap", lambda: page.tap(g.x, now))
            if opened is CLOSE:
                if self.stack:
                    self.stack.pop()
            elif isinstance(opened, Page) and not self.stack:  # no popups in popups
                if _guard(opened, "open", lambda: opened.opened(now) or True):
                    self.stack.append(opened)
            return
        if g.kind not in ("swipe_left", "swipe_right"):
            return
        if not tab_banner and _guard(page, "swipe", lambda: page.swipe(g.kind, now)):
            return
        if self.stack:
            self.stack.pop()
            return
        step = 1 if g.kind == "swipe_left" else -1
        before = self.index
        self.index = (self.index + step) % len(self.pages)
        if self.index != before:
            self._slide = [before, self.index, g.dx, 0]

    @property
    def animating(self) -> bool:
        return self._slide is not None or self._fade is not None

    def can_drag(self) -> bool:
        return (
            not self.stack
            and self._fade is None
            and len(self.pages) > 1
            and (self.active_banner() is None or self._tab_banner_up())
        )

    def _page_image(self, i: int, now: float) -> Image.Image:
        img, d = r.canvas()
        r.backdrop(img, now)
        slot = self._tab_slot(self.pages[i])
        b = slot.holding(now, i == self.index, self.banner_timeout) if slot else None
        if b is not None and not (i == self.index and self._alerts.first() is not None):
            b.draw(img, d, now)  # a tab's alert slides with its tab
        else:
            _draw_page(self.pages[i], img, d, now)
        r.dots(d, len(self.pages), i, marks=self._marks)
        return img

    def _pair(self, a: int, b: int, offset: int, now: float) -> bytes:
        """Page a shifted by offset, with page b beside it on the side it comes in from."""
        img, _ = r.canvas()
        img.paste(self._page_image(a, now), (offset, 0))
        if offset:
            side = r.WIDTH if offset < 0 else -r.WIDTH
            img.paste(self._page_image(b, now), (offset + side, 0))
        return r.to_frame(img)

    def frame(self, drag: int | None = None) -> bytes:
        with r.using(self.theme):
            r.take_wake()
            self._last = self._frame(drag)
            self.wake_in = r.take_wake()
        return self._last

    def _frame(self, drag: int | None) -> bytes:
        self.sync()
        fade_frames, slide_frames = self.theme.fade_frames, self.theme.slide_frames
        now = self._clock()
        if drag is not None:
            self._touched = now
        while self.stack and _expired(self.stack[-1], now):
            # a popup closing by itself always fades, so the change is never abrupt
            self.stack.pop()
            self.fade()
        self._go_home(now)
        self._watch_tabs(now)
        if self._fade is not None:
            # frame-stepped like the slide: out to black, then in
            src, shown = self._fade
            shown += 1
            if shown >= 2 * fade_frames:
                self._fade = None
            else:
                self._fade[1] = shown
                black, _ = r.canvas()
                if shown <= fade_frames:
                    return r.to_frame(Image.blend(black, src, 1 - shown / fade_frames))
                to = self._render(now)
                return r.to_frame(Image.blend(black, to, (shown - fade_frames) / fade_frames))
        if self._slide is not None:
            # Frame-stepped rather than timed: uploads take ~45 ms, and a timed slide
            # skipped most of its frames.
            src, dst, start, shown = self._slide
            shown += 1
            if shown >= slide_frames:
                self._slide = None
            else:
                self._slide[3] = shown
                end = -r.WIDTH if start < 0 else r.WIDTH
                offset = int(start + (end - start) * ease(shown / slide_frames))
                return self._pair(src, dst, offset, now)
        if drag and self.can_drag():
            drag = max(-r.WIDTH, min(r.WIDTH, drag))
            step = 1 if drag < 0 else -1
            return self._pair(self.index, (self.index + step) % len(self.pages), drag, now)
        return r.to_frame(self._render(now))

    def _render(self, now: float) -> Image.Image:
        """The screen at rest: the banner, or the popup or tab shown."""
        img, d = r.canvas()
        r.backdrop(img, now)
        banner = self.active_banner()
        if banner is not None:
            banner.draw(img, d, now)
        else:
            _draw_page(self.current, img, d, now)
            if not self.stack:
                r.dots(d, len(self.pages), self.index, marks=self._marks)
        return img
