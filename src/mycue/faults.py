"""Keeping one broken part from taking the screen down.

A widget, tab or page that raises while drawing or handling a touch is shown as an error card
in its place. A broken card ignores taps, so nothing it would open can open. Each fault is
logged once, with its traceback, and again only if it changes or after the part recovers.
"""

from __future__ import annotations

import logging

log = logging.getLogger(__name__)


def describe(e: BaseException) -> str:
    """One line for an error card: the exception's type and the first line of its message."""
    text = str(e).strip().splitlines()[0] if str(e).strip() else ""
    return f"{type(e).__name__}: {text}" if text else type(e).__name__


class Faults:
    """What is broken now, by key (an object's id and what it was doing)."""

    def __init__(self) -> None:
        self._now: dict[tuple, str] = {}

    def fail(self, key: tuple, what: str, e: BaseException) -> str:
        """Note a failure and log it if it is new. Returns the line to show."""
        text = describe(e)
        if self._now.get(key) != text:
            log.error("%s failed: %s", what, text, exc_info=e)
            self._now[key] = text
        return text

    def ok(self, key: tuple, what: str) -> None:
        """Note that a part works again."""
        if self._now.pop(key, None) is not None:
            log.info("%s works again", what)

    def broken(self, key: tuple) -> str | None:
        return self._now.get(key)


faults = Faults()
