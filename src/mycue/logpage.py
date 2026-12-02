"""A popup list that scrolls itself, a row at a time: the issues log is one of these.

Rows scroll up one at a time. A swipe scrolls a screen of rows (left on, right back) and
holds the auto-scroll for a while. Closing is the Popup's: a double tap, or 30 s
untouched.
"""

from __future__ import annotations

from dataclasses import dataclass

from mycue import render as r
from mycue.popup import Popup

ROW_H = 15
ROWS = 3
SCROLL_EVERY = 2.5
MANUAL_HOLD_S = 15.0  # auto-scroll waits this long after a swipe
TAG_W = 40


@dataclass(frozen=True)
class Row:
    tag: str  # short coloured column on the left
    tone: str
    text: str
    right: str = ""  # right-aligned figures, if any


class ScrollLog(Popup):
    name = "log"
    empty = "nothing to show"
    empty_tone = "dim"

    def __init__(self) -> None:
        super().__init__()
        self.start: float | None = None
        self.manual: int | None = None
        self.manual_at = 0.0
        self._off = 0

    def rows(self) -> list[Row]:
        raise NotImplementedError

    def problem(self) -> str | None:
        """Why there are no rows to show at all, if that is the case."""
        return None

    def offset(self, now: float, n: int) -> int:
        if n <= ROWS:
            return 0
        if self.manual is not None:
            if now - self.manual_at < MANUAL_HOLD_S:
                return self.manual % n
            # resume auto-scrolling from where the swipes left it
            self.start = now - (self.manual % n) * SCROLL_EVERY
            self.manual = None
        if self.start is None:
            self.start = now
        return int((now - self.start) / SCROLL_EVERY) % n

    def scroll(self, kind: str, now: float) -> bool:
        step = ROWS if kind == "swipe_left" else -ROWS
        self.manual = self._off + step
        self.manual_at = now
        return True

    def draw(self, img, d, now):
        problem = self.problem()
        rows = [] if problem else self.rows()
        n = len(rows)
        off = self.offset(now, n)
        self._off = off
        sub = "tap again" if self.closing(now) else f"{min(off + 1, n)}/{n}"
        r.title(d, self.name, sub)
        if problem or not rows:
            msg, tone = (problem, "warn") if problem else (self.empty, self.empty_tone)
            r.message(d, msg, tone)
            return
        t = r.theme()
        x0, x1 = r.content_left(), r.content_right()
        r.card(d, x0, x1)
        text_f = r.font(t.row_size, style=t.text_style)
        fig_f = r.font(t.row_size, mono=True, style=t.text_style)
        for i in range(min(ROWS, n)):
            row = rows[(off + i) % n]
            y = t.top + 1 + i * 14
            r.pill(d, x0 + 6, y + 1, row.tag.upper(), row.tone, w=TAG_W - 6)
            rw = d.textlength(row.right, font=fig_f) if row.right else 0
            if row.right:
                d.text((x1 - 8 - rw, y), row.right, font=fig_f, fill=t.text)
            text = row.text
            tx = x0 + 6 + TAG_W + 2
            room = x1 - 8 - rw - tx - (10 if row.right else 0)
            while text and d.textlength(text, font=text_f) > room:
                text = text[:-2] + "…"
                if text == "…":
                    break
            d.text((tx, y), text, font=text_f, fill=t.dim if row.right else t.text)
