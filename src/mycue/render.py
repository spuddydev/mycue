"""Drawing primitives for the 640x48 Nexus.

The look, for a strip read at a glance from the keyboard:

- Black surface, each element on its own rounded card with a small gap between.
- A header card per page: the page's name in the accent, a sub line, and page dots.
- Tiles: a small uppercase label, the value in white condensed semibold, units smaller.
  Text stays in text inks; state shows as a coloured dot in the tile's corner, so colour is
  never the only signal and the numbers stay calm.
- Meters: a thin rounded bar on a dark track of the same hue; the fill carries severity
  (accent, then warning from 75%, then critical from 90%).
- Unknown or stale values drop to the secondary ink.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import cache

from PIL import Image, ImageDraw, ImageFont

from mycue.device import HEIGHT, WIDTH

BG = (0, 0, 0)
PANEL = (20, 22, 27)
TEXT = (239, 239, 239)
DIM = (140, 142, 150)
FAINT = (80, 82, 90)
ACCENT = (51, 140, 237)
GOOD = (10, 172, 35)
WARN = (226, 152, 10)
BAD = (235, 98, 99)
TONES = {"text": TEXT, "dim": DIM, "good": GOOD, "warn": WARN, "bad": BAD, "accent": ACCENT}
STATUS = {"good", "warn", "bad"}

MARGIN = 3  # around the edge of the screen
GAP = 4  # between cards
RADIUS = 6
TITLE_W = 66  # the header card, gap included
TOP, BOTTOM = MARGIN, HEIGHT - MARGIN - 1

SANS = "/System/Library/Fonts/SFNS.ttf"
MONO = "/System/Library/Fonts/SFNSMono.ttf"


@cache
def font(size: int, mono: bool = False, style: str = "Regular") -> ImageFont.FreeTypeFont:
    """SF Pro (or SF Mono) at a named variable style, e.g. "Condensed Semibold"."""
    try:
        f = ImageFont.truetype(MONO if mono else SANS, size)
    except OSError:
        return ImageFont.load_default(size)
    try:
        f.set_variation_by_name(style)
    except (OSError, ValueError):
        pass
    return f


def value_font(size: int) -> ImageFont.FreeTypeFont:
    return font(size, style="Condensed Semibold")


def label_font(size: int = 9) -> ImageFont.FreeTypeFont:
    return font(size, style="Semibold")


def canvas() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGBA", (WIDTH, HEIGHT), (*BG, 255))
    return img, ImageDraw.Draw(img)


def to_frame(img: Image.Image) -> bytes:
    return img.convert("RGBA").tobytes()


def mix(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    """a moved t of the way to b."""
    return (
        round(a[0] + (b[0] - a[0]) * t),
        round(a[1] + (b[1] - a[1]) * t),
        round(a[2] + (b[2] - a[2]) * t),
    )


def fit(
    d: ImageDraw.ImageDraw,
    text: str,
    size: int,
    width: int,
    mono: bool = False,
    style: str = "Regular",
) -> int:
    """The largest size up to `size` at which `text` fits in `width`."""
    while size > 8 and d.textlength(text, font=font(size, mono, style)) > width:
        size -= 1
    return size


def clip(
    d: ImageDraw.ImageDraw,
    text: str,
    size: int,
    width: int,
    least: int = 9,
    style: str = "Regular",
) -> tuple[str, int]:
    """Shrink text down to `least` to fit `width`, then cut it short with an ellipsis."""
    size = max(fit(d, text, size, width, style=style), least)
    f = font(size, style=style)
    if d.textlength(text, font=f) <= width:
        return text, size
    while len(text) > 1 and d.textlength(text + "…", font=f) > width:
        text = text[:-1]
    return text.rstrip() + "…", size


def level_tone(frac: float | None, warn: float = 0.75, bad: float = 0.9) -> str:
    if frac is None:
        return "dim"
    return "bad" if frac >= bad else "warn" if frac >= warn else "good"


METER = {"good": ACCENT, "warn": WARN, "bad": BAD, "dim": FAINT}


def card(d: ImageDraw.ImageDraw, x0: int, x1: int, fill=PANEL) -> None:
    d.rounded_rectangle([x0, TOP, x1, BOTTOM], radius=RADIUS, fill=fill)


def meter(d: ImageDraw.ImageDraw, x0: int, x1: int, y: int, frac: float) -> None:
    """A thin rounded bar; the track is a dark step of the fill's own hue."""
    frac = min(max(frac, 0.0), 1.0)
    colour = METER[level_tone(frac)]
    d.rounded_rectangle([x0, y, x1, y + 3], radius=2, fill=mix(PANEL, colour, 0.22))
    if frac > 0:
        end = x0 + max(3, int((x1 - x0) * frac))
        d.rounded_rectangle([x0, y, end, y + 3], radius=2, fill=colour)


def status_dot(d: ImageDraw.ImageDraw, x: int, y: int, tone: str) -> None:
    d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=TONES[tone])


UNIT = re.compile(r"^(.*?\d)(%|°C| blk)$")


def split_unit(value: str) -> tuple[str, str]:
    """'95%' -> ('95', '%'); units draw smaller and dimmer than their number."""
    m = UNIT.match(value)
    return (m.group(1), m.group(2)) if m else (value, "")


@dataclass(frozen=True)
class Tile:
    label: str
    value: str
    frac: float | None = None  # draws a meter when set, 0..1
    tone: str = "text"  # good/warn/bad draw a status dot; dim greys the value


def title(d: ImageDraw.ImageDraw, name: str, sub: str = "", tone: str = "accent") -> None:
    """The header card: page name, and a sub line (the warn tone marks stale or missing)."""
    card(d, MARGIN, TITLE_W - GAP)
    inner = TITLE_W - GAP - MARGIN - 12
    size = fit(d, name, 16, inner, style="Semibold")
    ink = TONES[tone] if tone in TONES else ACCENT
    d.text((MARGIN + 7, TOP + 17), name, font=font(size, style="Semibold"), fill=ink, anchor="ls")
    if sub:
        text, ssize = clip(d, sub, 10, inner, least=8, style="Medium")
        ink = WARN if tone == "warn" else DIM
        d.text((MARGIN + 7, TOP + 30), text, font=font(ssize, style="Medium"), fill=ink,
               anchor="ls")  # fmt: skip


def slots(x0: int, x1: int, sizes: list[float | int]) -> list[tuple[int, int]]:
    """Card boxes (left, right) across x0..x1, gaps between them.

    A size is an int for a fixed width in pixels, gap included, or a float for a share of
    what is left after the fixed ones (1.0 each splits it evenly).
    """
    fixed = sum(z for z in sizes if isinstance(z, int))
    weights = sum(z for z in sizes if not isinstance(z, int))
    share = (x1 - x0 + GAP - fixed) / weights if weights else 0.0
    out = []
    fixed_so_far, weight_so_far = 0, 0.0
    for z in sizes:
        left = round(x0 + fixed_so_far + weight_so_far * share)
        if isinstance(z, int):
            fixed_so_far += z
        else:
            weight_so_far += z
        out.append((left, round(x0 + fixed_so_far + weight_so_far * share) - GAP))
    return out


def tile(d: ImageDraw.ImageDraw, left: int, right: int, t: Tile, dim: bool = False) -> None:
    """One stat card: label, value and unit, a status dot, and a meter when it has one."""
    card(d, left, right)
    pad = 7
    inner = right - left - 2 * pad
    has_dot = t.tone in STATUS
    label, lsize = clip(
        d, t.label.upper(), 9, inner - (10 if has_dot else 0), least=8, style="Semibold"
    )
    d.text((left + pad, TOP + 4), label, font=label_font(lsize), fill=DIM)
    if has_dot:
        status_dot(d, right - pad - 1, TOP + 9, t.tone)
    number, unit = split_unit(t.value)
    ink = DIM if dim or t.tone == "dim" or t.value == "--" else TEXT
    uf = font(11, style="Semibold")
    uw = int(d.textlength(unit, font=uf)) + 2 if unit else 0
    size = fit(d, number, 21, inner - uw, style="Condensed Semibold")
    vf = value_font(size)
    # one baseline for number and unit, clear of the meter when there is one
    base = BOTTOM - (10 if t.frac is not None else 6)
    d.text((left + pad, base), number, font=vf, fill=ink, anchor="ls")
    if unit:
        nx = left + pad + d.textlength(number, font=vf) + 2
        d.text((nx, base), unit, font=uf, fill=DIM, anchor="ls")
    if t.frac is not None:
        meter(d, left + pad, right - pad, BOTTOM - 6, t.frac)


def tiles(
    d: ImageDraw.ImageDraw,
    items: list[Tile],
    x0: int = TITLE_W,
    x1: int = WIDTH - MARGIN,
    dim: bool = False,
) -> None:
    """A row of equal cards between x0 and x1. dim greys every value (stale data)."""
    for t, (left, right) in zip(items, slots(x0, x1, [1.0] * len(items)), strict=True):
        tile(d, left, right, t, dim)


def dots(d: ImageDraw.ImageDraw, count: int, current: int) -> None:
    """Page indicator along the bottom of the header card: a dash for this page."""
    if count < 2:
        return
    inner = TITLE_W - GAP - MARGIN - 14
    step = min(7, inner // count)
    y = BOTTOM - 6
    for i in range(count):
        x = MARGIN + 7 + i * step
        if i == current:
            d.rounded_rectangle([x, y, x + 4, y + 2], radius=1, fill=TEXT)
        else:
            d.rounded_rectangle([x + 1, y, x + 3, y + 2], radius=1, fill=FAINT)


def pill(d: ImageDraw.ImageDraw, x: int, y: int, text: str, tone: str, w: int = 0) -> int:
    """A small rounded tag; returns its width."""
    f = font(9, style="Semibold")
    tw = d.textlength(text, font=f)
    w = w or int(tw) + 10
    colour = TONES.get(tone, DIM)
    d.rounded_rectangle([x, y, x + w, y + 11], radius=5, fill=mix(PANEL, colour, 0.3))
    d.text((x + (w - tw) / 2, y), text, font=f, fill=mix(colour, TEXT, 0.35))
    return w


def message(d: ImageDraw.ImageDraw, text: str, tone: str = "dim", x0: int = TITLE_W) -> None:
    """One card across the rest of the screen holding a line of text."""
    x1 = WIDTH - MARGIN
    card(d, x0, x1)
    text, size = clip(d, text, 14, x1 - x0 - 20, least=10, style="Medium")
    d.text((x0 + 10, TOP + 13), text, font=font(size, style="Medium"), fill=TONES[tone])


def pct(frac: float | None) -> str:
    return "--" if frac is None else f"{frac * 100:.0f}%"
