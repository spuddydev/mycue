"""A widget of your own: draw anything into the box a tab gives you.

uv run python examples/custom_widget.py
"""

import math

import mycue as mc
from mycue import render as r


class Wave(mc.Widget):
    """A moving sine wave on a card."""

    size = 2.0  # twice the share of an ordinary card

    def draw(self, d, left, right, now):
        t = r.theme()
        r.card(d, left, right)
        mid = (t.top + t.bottom) // 2
        points = [(x, mid + 12 * math.sin(x / 18 + now * 3)) for x in range(left + 6, right - 6)]
        d.line(points, fill=t.accent, width=2)

    def tap(self, x, now=0.0):
        return mc.Log("wave", lambda: [f"tapped at x={x}"])


def build() -> mc.Display:
    ui = mc.Display()
    with ui.tab("custom"):
        ui.widget(Wave())
        ui.clock()
    return ui


if __name__ == "__main__":
    raise SystemExit(build().run())
