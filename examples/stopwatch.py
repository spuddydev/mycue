"""A stopwatch: the smallest clocked card. Start and stop on one tap; reset asks for two.

uv run python examples/stopwatch.py
"""

import time

import mycue as mc


class Stopwatch:
    def __init__(self, clock=time.time):
        self.clock, self.banked, self.since = clock, 0.0, None

    def elapsed(self, now: float) -> float:
        return self.banked + (now - self.since if self.since is not None else 0.0)

    def toggle(self) -> None:
        now = self.clock()
        if self.since is None:
            self.since = now
        else:
            self.banked, self.since = self.elapsed(now), None

    def reset(self) -> None:
        self.banked, self.since = 0.0, None


def build(watch: Stopwatch | None = None) -> mc.Display:
    ui = mc.Display()
    watch = watch or Stopwatch()

    def shown(now: float) -> str:
        e = watch.elapsed(now)
        return f"{int(e) // 60}:{int(e) % 60:02d}"  # the screen redraws about once a second

    with ui.tab("watch", lambda: "running" if watch.since else "stopped"):
        # clocked: the value function gets each frame's time, so it counts between polls
        ui.stat("ELAPSED", shown, clocked=True, size=2.0)
        ui.button("START", watch.toggle, confirm=False, text="start / stop")
        ui.button("RESET", watch.reset, text="reset")  # two taps: the theme's default
    return ui


if __name__ == "__main__":
    build().run(exit=True)
