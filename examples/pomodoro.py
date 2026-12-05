"""A Pomodoro timer: tap to start, tap to stop. Running, it loops 25 minutes of work and 5 of
break for as long as you leave it, and a banner on its tab says when each phase begins.

uv run python examples/pomodoro.py
"""

import time

import mycue as mc

WORK, BREAK = 25 * 60, 5 * 60


class Pomodoro:
    def __init__(self, clock=time.time):
        self.clock, self.started = clock, None

    def toggle(self) -> None:
        self.started = None if self.started else self.clock()

    def at(self, now: float) -> tuple[str, float, float, int, int] | None:
        """(phase, seconds left, fraction done, rounds done, cycle) at now, or None when off."""
        if self.started is None:
            return None
        cycle, into = divmod(now - self.started, WORK + BREAK)
        if into < WORK:
            return "WORK", WORK - into, into / WORK, int(cycle), int(cycle)
        return "BREAK", WORK + BREAK - into, (into - WORK) / BREAK, int(cycle) + 1, int(cycle)


def mmss(seconds: float) -> str:
    return f"{int(seconds) // 60}:{int(seconds) % 60:02d}"


def build(timer: Pomodoro | None = None) -> mc.Display:
    ui = mc.Display()
    timer = timer or Pomodoro()

    def phase_alert() -> mc.Banner | None:
        state = timer.at(timer.clock())
        if state is None or (state[0] == "WORK" and state[4] == 0):
            return None  # nothing to announce at the very start
        phase, _, _, _, cycle = state
        if phase == "BREAK":
            text, sub, tone = "Break time", "5 minutes, then back to it", "good"
        else:
            text, sub, tone = "Back to work", f"round {cycle + 1}, 25 minutes", "warn"
        # keyed per phase and cycle, so every change shows again after the last was tapped
        return mc.Banner(f"pomodoro-{cycle}-{phase}", text, sub, tone, confirm=False, switch=True)

    with ui.tab("focus", "pomodoro", home=True) as tab:
        ui.button("TIMER", timer.toggle, confirm=False, text="start / stop", size=1.2)
        ui.stat("PHASE", lambda now: (timer.at(now) or ("off",))[0], clocked=True,
                tone=lambda now: "dim" if timer.at(now) is None else None)  # fmt: skip
        ui.stat("LEFT", lambda now: mmss(timer.at(now)[1]) if timer.at(now) else None,
                meter=lambda now: timer.at(now)[2] if timer.at(now) else None, clocked=True,
                size=1.4)  # fmt: skip
        ui.stat("ROUNDS", lambda now: timer.at(now)[3] if timer.at(now) else 0, clocked=True,
                size=0.8)  # fmt: skip
    tab.add_alert(phase_alert)  # this tab's alone: elsewhere its page dot lights up

    with ui.tab("time"):
        ui.clock()
    return ui


if __name__ == "__main__":
    build().run(exit=True)
