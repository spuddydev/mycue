"""Issues: anything that needs a look, from any source, in one place.

A source registers a function returning short texts. The home tab counts them and its tap
opens the issues log, every row tagged with its source.

    issues = Issues()
    issues.add("nas", lambda: disk_warnings(nas))
    issues.add("ci", lambda: failing_builds(ci), when=lambda: not ci.stale())
"""

from __future__ import annotations

from collections.abc import Callable

from mycue import render as r
from mycue.logpage import Row, ScrollLog
from mycue.widgets import StatWidget


class Issues:
    def __init__(self) -> None:
        self._sources: list[tuple[str, Callable[[], list[str]], Callable[[], bool] | None]] = []

    def add(
        self, tag: str, find: Callable[[], list[str]], when: Callable[[], bool] | None = None
    ) -> Issues:
        """find returns this source's issues. If when is given, it must be true for them to count.
        Texts starting with the tag have it taken off, since the row shows it already."""
        self._sources.append((tag, find, when))
        return self

    def rows(self) -> list[Row]:
        out = []
        for tag, find, when in self._sources:
            if when is not None and not when():
                continue
            out += [Row(tag, "bad", text.removeprefix(f"{tag} ")) for text in find()]
        return out

    def texts(self) -> list[str]:
        return [f"{row.tag} {row.text}" for row in self.rows()]


class IssuesLog(ScrollLog):
    """Every issue, as a scrolling list."""

    name = "issues"
    empty = "no issues"
    empty_tone = "good"

    def __init__(self, issues: Issues) -> None:
        super().__init__()
        self.issues = issues

    def rows(self) -> list[Row]:
        return self.issues.rows()


def issues_widget(issues: Issues) -> StatWidget:
    """The count: red with any and green with none. A tap opens the log while there are any."""

    def read() -> r.Tile:
        n = len(issues.rows())
        return r.Tile("ISSUES", str(n), tone="bad") if n else r.Tile("ISSUES", "none", tone="good")

    # the count says what is stale itself, so its sources going quiet must not grey it
    # and with nothing to list there is nothing to open
    return StatWidget(
        read, tap=lambda: IssuesLog(issues), track=False, tap_when=lambda: bool(issues.rows())
    )
