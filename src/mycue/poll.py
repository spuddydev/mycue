"""Background pollers: each runs a fetch on its own thread and keeps the latest result."""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable

log = logging.getLogger(__name__)

# Set whenever any poller finishes a poll, so the run loop redraws at once instead of waiting
# for its next idle tick.
updated = threading.Event()


class Poller[T]:
    def __init__(
        self,
        name: str,
        fetch: Callable[[], T],
        interval: float,
        clock: Callable[[], float] = time.time,
        retry: float | None = None,
    ) -> None:
        """retry, when given, is the wait between polls while they are failing (a source
        that is down for a long while need not be tried, or logged, every interval)."""
        self.name, self.fetch, self.interval, self._clock = name, fetch, interval, clock
        self.retry = retry if retry is not None else interval
        self.value: T | None = None
        self.at: float | None = None
        self.error: str | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def poll_once(self) -> None:
        try:
            self.value = self.fetch()
            self.at = self._clock()
            self.error = None
        except Exception as e:  # noqa: BLE001 - any failure just marks the data stale
            self.error = f"{type(e).__name__}: {e}"
            expected = isinstance(e, (OSError, TimeoutError, ValueError))
            log.warning("%s poll failed: %s", self.name, self.error, exc_info=not expected)
        updated.set()

    def wait(self) -> float:
        """Seconds until the next poll: interval, or retry while failing."""
        return self.retry if self.error is not None else self.interval

    def stale(self, now: float | None = None) -> bool:
        now = self._clock() if now is None else now
        return self.at is None or now - self.at > self.interval * 3 + 10

    def start(self) -> Poller[T]:
        def loop() -> None:
            while not self._stop.is_set():
                self.poll_once()
                self._stop.wait(self.wait())

        self._thread = threading.Thread(target=loop, name=self.name, daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()
