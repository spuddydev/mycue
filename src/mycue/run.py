"""The loop that keeps an App on the Nexus until the device goes away."""

from __future__ import annotations

import logging
import os
import sys
import time
from typing import NoReturn

from mycue import poll
from mycue.app import App
from mycue.device import Calibration, Nexus, NexusNotFound

log = logging.getLogger(__name__)


def run(nexus: Nexus, app: App, check_every: float = 5.0) -> None:
    """Show app on nexus until it is unplugged or a write fails.

    Idle, it redraws once a second, at once when a source finishes a poll, and when an
    animation drawn last frame asks to (app.wake_in, capped by the theme's frame_rate). While
    a finger drags or a slide or fade plays, it redraws as fast as frames upload (about 45 ms
    each), reading touch input between frames. A frame identical to the last one is not sent again.
    """
    log.info("running")
    last: bytes | None = None
    next_draw = next_check = 0.0
    drag: int | None = None
    try:
        while True:
            busy = drag is not None or app.animating
            # idle, wait for touch until the next draw is due, at most 50 ms
            wait = 1 if busy else max(1, min(50, int((next_draw - time.monotonic()) * 1000)))
            touch = nexus.poll(wait)
            now = time.monotonic()
            for g in touch.gestures:
                app.handle(g)
            drag = touch.drag
            fresh = poll.updated.is_set()
            if fresh:
                poll.updated.clear()
            if fresh or touch.gestures or drag is not None or app.animating or now >= next_draw:
                frame = app.frame(drag=drag)
                if frame != last:
                    nexus.show(frame)
                    last = frame
                wake = getattr(app, "wake_in", None)
                next_draw = now + (1.0 if wake is None else min(1.0, wake))
            if now >= next_check:
                if not Nexus.connected():
                    break
                next_check = now + check_every
    except OSError as e:
        log.warning("device error: %s", e)
    log.info("Nexus gone, exiting")


def serve(app: App, brightness: int | None = None, calibration: Calibration | None = None) -> int:
    """Open the Nexus, run app on it until it goes away, and return an exit status:
    0 when it ran, 2 when no Nexus is connected. calibration corrects touch x. None uses the
    default."""
    try:
        nexus = Nexus.open(calibration)
    except NexusNotFound as e:
        log.error("%s", e)
        return 2
    with nexus:
        if brightness is not None:
            nexus.set_brightness(brightness)
        run(nexus, app)
    return 0


def exit_now(status: int = 0) -> NoReturn:
    """Flush output and leave at once, without waiting on source threads.

    A source may be mid call (a subprocess, a slow request) when the Nexus goes away. Letting
    Python shut down around such threads can die with "could not acquire lock for <stderr> at
    interpreter shutdown", so an app that is done should leave this way.
    """
    logging.shutdown()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(status)
