"""Generated art: a starfield page, a pixel-art card and a wave card, each a function that
paints a canvas. Nothing here is data. It is just drawing.

uv run python examples/art.py
"""

import math
import random

import mycue as mc

HEART = [
    ".##.##.",
    "#######",
    "#######",
    ".#####.",
    "..###..",
    "...#...",
]

_rng = random.Random(7)
STARS = [(_rng.random(), _rng.random(), 1 + i % 3) for i in range(60)]


def starfield(c: mc.Canvas, now: float) -> None:
    """Stars drift left at three speeds, and nearer ones are brighter."""
    c.clear("#03030a")
    for x, y, depth in STARS:
        sx = (x * c.width - now * depth * 4) % c.width
        level = 70 + 60 * depth
        c.pixel(sx, y * c.height, (level, level, min(255, level + 30)))


def heart(c: mc.Canvas, now: float) -> None:
    """A heart that beats once a second, placed pixel by pixel."""
    beat = 0.5 + 0.5 * math.sin(now * math.tau)
    colour = (180 + int(75 * beat), 40, 70)
    top = (c.height - len(HEART)) // 2
    left = (c.width - len(HEART[0])) // 2
    for y, row in enumerate(HEART):
        for x, cell in enumerate(row):
            if cell == "#":
                c.pixel(left + x, top + y, colour)


def wave(c: mc.Canvas, now: float) -> None:
    """A sine wave scrolling right, drawn as joined lines."""
    mid = c.height / 2 + 4  # below the label
    points = [(x, mid + 11 * math.sin(x / 12 - now * 3)) for x in range(c.width)]
    for (x0, y0), (x1, y1) in zip(points, points[1:], strict=False):
        c.line(x0, y0, x1, y1, "accent")
    c.text(6, 4, "WAVE", "dim", size=9)


def build() -> mc.Display:
    ui = mc.Display()
    with ui.tab("art"):
        ui.canvas(heart, scale=3, every=0.1, size=0.7)
        ui.canvas(wave, every=0.1, size=2.0)
    ui.slide(mc.Sketch(starfield, scale=2, every=0.1), "stars")
    return ui


if __name__ == "__main__":
    build().run(exit=True)
