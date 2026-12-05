"""Drawing primitives for the 640x48 Nexus, in the active Theme.

The default look, for a strip read at a glance from the keyboard:

- A dark surface, each element on its own rounded card with a small gap between.
- A header card per page: the page's name in the accent, a sub line, and page dots.
- Tiles: a small uppercase label, the value in condensed semibold, units smaller.
  Text stays in text inks. State shows as a coloured dot in the tile's corner, so colour is
  never the only signal and the numbers stay calm.
- Meters: a thin rounded bar on a dark track of the same hue. The fill carries severity
  (accent, then warning, then critical, at the theme's thresholds).
- Unknown or stale values drop to the secondary ink.

Every function draws in the active theme: theme() returns it, use() sets it, and App sets
its own before each frame. Tones are names: "text", "dim", "faint", "accent", "good",
"warn" and "bad".
"""

from __future__ import annotations

import math
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from functools import cache

from PIL import Image, ImageChops, ImageDraw, ImageFont

from mycue.device import HEIGHT, WIDTH
from mycue.media import Drawable
from mycue.theme import Colour, Theme, system_font

STATUS = {"good", "warn", "bad"}

_active = Theme()


def theme() -> Theme:
    """The theme drawing uses now."""
    return _active


def use(t: Theme) -> Theme:
    """Draw in t from now on. Returns the theme it replaced."""
    global _active
    old, _active = _active, t
    return old


@contextmanager
def using(t: Theme) -> Iterator[Theme]:
    """Draw in t inside the with block."""
    old = use(t)
    try:
        yield t
    finally:
        use(old)


def ink(name: str) -> Colour:
    """A tone's colour in the active theme. Unknown names get the accent."""
    t = _active
    return t.tones.get(name, t.accent)


@cache
def _font(path: str | None, size: int, style: str) -> ImageFont.FreeTypeFont:
    if path is None:
        return ImageFont.load_default(size)
    try:
        f = ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default(size)
    try:
        f.set_variation_by_name(style)
    except (OSError, ValueError):
        pass  # not a variable font, or no such instance
    return f


def font(size: int, mono: bool = False, style: str = "Regular") -> ImageFont.FreeTypeFont:
    """The theme's font (or mono font) at size, in a variable font's named style."""
    t = _active
    path = (t.mono_font if mono else t.font) or system_font(mono)
    return _font(path, size, style)


def value_font(size: int) -> ImageFont.FreeTypeFont:
    t = _active
    path = t.value_font or t.font or system_font()
    return _font(path, size, t.value_style)


def label_font(size: int | None = None) -> ImageFont.FreeTypeFont:
    return font(size or _active.label_size, style=_active.label_style)


def canvas() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGBA", (WIDTH, HEIGHT), (*_active.bg, 255))
    return img, ImageDraw.Draw(img)


_wake: float | None = None  # seconds until something drawn this frame changes


def wake(after: float) -> None:
    """Ask for a redraw after this many seconds: for anything that moves by itself, such as
    an animation. The run loop redraws at the earliest asked and at least once a second.
    Asks sooner than the theme's frame_rate allows wait for it."""
    global _wake
    after = max(after, 1 / _active.frame_rate)
    _wake = after if _wake is None else min(_wake, after)


def take_wake() -> float | None:
    """What the frame just drawn asked for with wake(), clearing it."""
    global _wake
    out, _wake = _wake, None
    return out


def picture(
    img: Image.Image,
    pic: Drawable,
    box: tuple[int, int, int, int],
    now: float,
    fit: str | None = None,
    smooth: bool | None = None,
    radius: int = 0,
) -> None:
    """pic drawn over img into box (x0, y0, x1, y1 inclusive), at its frame for now. fit and
    smooth: the picture's own, else these, else the theme's. radius rounds its corners."""
    t = _active
    x0, y0, x1, y1 = box
    fit = getattr(pic, "fit", None) or fit or t.image_fit
    own = getattr(pic, "smooth", None)
    smooth = own if own is not None else smooth
    smooth = t.image_smooth if smooth is None else smooth
    frame = pic.image(x1 - x0 + 1, y1 - y0 + 1, now, fit, smooth)
    if radius:
        mask = Image.new("L", frame.size)
        ImageDraw.Draw(mask).rounded_rectangle(
            [0, 0, frame.width - 1, frame.height - 1], radius=radius, fill=255
        )
        frame = frame.copy()
        frame.putalpha(ImageChops.multiply(frame.getchannel("A"), mask))
    img.alpha_composite(frame, (x0, y0))
    _, after = pic.at(now)
    if after is not None:
        wake(after)


def image_of(d: ImageDraw.ImageDraw) -> Image.Image:
    """The image a Draw draws on: for a widget, whose draw() is given only the Draw."""
    return d._image  # type: ignore[attr-defined]


def backdrop(img: Image.Image, now: float) -> None:
    """The theme's background picture over the whole screen, if it has one."""
    if _active.background is not None:
        picture(img, _active.background, (0, 0, WIDTH - 1, HEIGHT - 1), now)


def to_frame(img: Image.Image) -> bytes:
    return img.convert("RGBA").tobytes()


def mix(a: Colour, b: Colour, t: float) -> Colour:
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


def level_tone(frac: float | None, warn: float | None = None, bad: float | None = None) -> str:
    """good, warn or bad for a fraction, at the theme's meter thresholds unless given."""
    if frac is None:
        return "dim"
    warn = _active.meter_warn if warn is None else warn
    bad = _active.meter_bad if bad is None else bad
    return "bad" if frac >= bad else "warn" if frac >= warn else "good"


def meter_colour(level: str) -> Colour:
    t = _active
    return {"good": t.accent, "warn": t.warn, "bad": t.bad}.get(level, t.faint)


def card(d: ImageDraw.ImageDraw, x0: int, x1: int, fill: Colour | None = None) -> None:
    t = _active
    fill = fill or t.panel
    if t.card_opacity >= 1:
        d.rounded_rectangle([x0, t.top, x1, t.bottom], radius=t.radius, fill=fill)
        return
    # a mask at the opacity blends the card over what is already drawn
    mask = Image.new("L", (x1 - x0 + 1, t.bottom - t.top + 1))
    alpha = round(255 * t.card_opacity)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, x1 - x0, t.bottom - t.top], radius=t.radius, fill=alpha
    )
    d.bitmap((x0, t.top), mask, fill=fill)


def meter(d: ImageDraw.ImageDraw, x0: int, x1: int, y: int, frac: float) -> None:
    """A thin rounded bar. The track is a dark step of the fill's own hue."""
    t = _active
    frac = min(max(frac, 0.0), 1.0)
    c = meter_colour(level_tone(frac))
    h = t.meter_height
    d.rounded_rectangle([x0, y, x1, y + h], radius=(h + 1) // 2, fill=mix(t.panel, c, 0.22))
    if frac > 0:
        end = x0 + max(h, int((x1 - x0) * frac))
        d.rounded_rectangle([x0, y, end, y + h], radius=(h + 1) // 2, fill=c)


def status_dot(d: ImageDraw.ImageDraw, x: int, y: int, name: str) -> None:
    d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=ink(name))


def _inside(pts: list[tuple[float, float]], px: float, py: float) -> bool:
    """Whether px, py is inside the polygon pts (even-odd rule)."""
    hit = False
    for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1], strict=True):
        if (y1 > py) != (y2 > py) and px < x1 + (py - y1) * (x2 - x1) / (y2 - y1):
            hit = not hit
    return hit


def _cover(
    d: ImageDraw.ImageDraw,
    pts: list[tuple[float, float]],
    x: int,
    y: int,
    size: int,
    fill: Colour,
    samples: int = 4,
) -> None:
    """Fill polygon pts (relative to x, y) antialiased: each pixel of the size box takes the
    share of it the polygon covers. Pillow's own polygon fill rounds unevenly at a few
    pixels, which leaves a small star lopsided. This is symmetric wherever pts are."""
    half = size // 2
    mask = Image.new("L", (size, size))
    step = 1 / samples
    for j in range(size):
        for i in range(size):
            cx, cy = i - half, j - half  # the pixel's centre, relative to x, y
            n = sum(
                _inside(pts, cx - 0.5 + (u + 0.5) * step, cy - 0.5 + (v + 0.5) * step)
                for u in range(samples)
                for v in range(samples)
            )
            mask.putpixel((i, j), round(255 * n / samples**2))
    d.bitmap((x - half, y - half), mask, fill=fill)


def mark_shape(d: ImageDraw.ImageDraw, kind: str, x: int, y: int, size: int, fill: Colour) -> None:
    """One of the stock tap marks, filling a size by size box centred on x, y, as the dot does."""
    h = size / 2
    e = (size - 1) / 2  # Pillow's bounds are inclusive: this makes a circle size px across
    if kind == "dot":
        d.ellipse([x - e, y - e, x + e, y + e], fill=fill)
    elif kind == "ring":
        d.ellipse([x - e, y - e, x + e, y + e], outline=fill, width=max(1, size // 4))
    elif kind == "square":
        d.rectangle([x - h + 0.5, y - h + 0.5, x + h - 0.5, y + h - 0.5], fill=fill)
    elif kind == "diamond":
        d.polygon([(x, y - e), (x + e, y), (x, y + e), (x - e, y)], fill=fill)
    elif kind == "star":
        # a five-point star is wider (2 cos 18 = 1.90 r) than tall (1 + cos 36 = 1.81 r):
        # size the width to the box and centre the height in it
        # one pixel wider than the box: a star covers less of it than a dot and reads smaller
        outer = (h + 0.5) / math.cos(math.pi / 10)
        inner = outer * 0.47
        dy = outer * (1 - math.cos(math.pi / 5)) / 2
        pts = []
        for i in range(10):
            a = math.pi / 2 + i * math.pi / 5
            rad = outer if i % 2 == 0 else inner
            pts.append((rad * math.cos(a), dy - rad * math.sin(a)))
        _cover(d, pts, x, y, size + 2, fill)
    elif kind == "finger":
        # a pointing hand: an index finger rising from a rounded palm, all within the box
        fw = max(2, round(size * 0.3))
        left, right, top, base = x - e, x + e, y - e, y + e
        mid = top + round(size * 0.45)
        d.rounded_rectangle([left, top, left + fw - 1, mid], radius=fw / 2, fill=fill)
        d.rounded_rectangle([left, mid, right, base], radius=max(1, size // 3), fill=fill)
        knuckle = mid - max(1, round(size * 0.15))
        d.rounded_rectangle([left + fw - 1, knuckle, right, mid], radius=1, fill=fill)


def tap_room() -> int:
    """Pixels at a card's right edge the tap mark takes, so labels and status dots keep clear."""
    t = _active
    return 0 if t.tap_mark == "none" else t.tap_size + 3


def tap_mark(d: ImageDraw.ImageDraw, right: int) -> None:
    """The theme's tap mark in the top-right corner of a card ending at right: it says a tap
    opens something."""
    t = _active
    if t.tap_mark == "none":
        return
    x = right - 4 - (t.tap_size + 1) // 2
    y = t.top + max(9, 4 + (t.tap_size + 1) // 2)
    fill = t.tap_colour if t.tap_colour is not None else t.accent
    if callable(t.tap_mark):
        t.tap_mark(d, x, y, t.tap_size, fill)
    else:
        mark_shape(d, t.tap_mark, x, y, t.tap_size, fill)


def split_unit(value: str) -> tuple[str, str]:
    """'95%' -> ('95', '%'). Units draw smaller and dimmer than their number. A unit splits
    off only after a digit, optionally with a space between."""
    for unit in sorted(_active.units, key=len, reverse=True):
        head = value[: -len(unit)] if value.endswith(unit) else None
        if head and head.rstrip()[-1:].isdigit():
            return head.rstrip(), value[len(head.rstrip()) :].strip()
    return value, ""


@dataclass(frozen=True)
class Tile:
    label: str
    value: str
    frac: float | None = None  # draws a meter when set, 0..1
    tone: str = "text"  # good/warn/bad draw a status dot and dim greys the value


def content_left() -> int:
    """Where cards start: right of the header card, or at the margin with no header."""
    t = _active
    return t.title_width if t.title_width else t.margin


def content_right() -> int:
    return WIDTH - _active.margin


def title(d: ImageDraw.ImageDraw, name: str, sub: str = "", tone: str = "accent") -> None:
    """The header card: page name, and a sub line (the warn tone marks stale or missing)."""
    t = _active
    if not t.title_width:
        return
    card(d, t.margin, t.title_width - t.gap)
    inner = t.title_width - t.gap - t.margin - 12
    size = fit(d, name, t.title_size, inner, style=t.title_style)
    d.text((t.margin + 7, t.top + 17), name, font=font(size, style=t.title_style),
           fill=ink(tone), anchor="ls")  # fmt: skip
    if sub:
        text, ssize = clip(d, sub, t.sub_size, inner, least=8, style=t.text_style)
        sub_ink = t.warn if tone == "warn" else t.dim
        d.text((t.margin + 7, t.top + 30), text, font=font(ssize, style=t.text_style), fill=sub_ink,
               anchor="ls")  # fmt: skip


def slots(x0: int, x1: int, sizes: list[float | int]) -> list[tuple[int, int]]:
    """Card boxes (left, right) across x0..x1, gaps between them.

    A size is an int for a fixed width in pixels, gap included, or a float for a share of
    what is left after the fixed ones (1.0 each splits it evenly).
    """
    gap = _active.gap
    fixed = sum(z for z in sizes if isinstance(z, int))
    weights = sum(z for z in sizes if not isinstance(z, int))
    share = (x1 - x0 + gap - fixed) / weights if weights else 0.0
    out = []
    fixed_so_far, weight_so_far = 0, 0.0
    for z in sizes:
        left = round(x0 + fixed_so_far + weight_so_far * share)
        if isinstance(z, int):
            fixed_so_far += z
        else:
            weight_so_far += z
        out.append((left, round(x0 + fixed_so_far + weight_so_far * share) - gap))
    return out


def error_card(
    d: ImageDraw.ImageDraw,
    left: int,
    right: int,
    text: str,
    tone: str | None = None,
    detail: bool | None = None,
) -> None:
    """A card saying something broke, in place of the card that did. tone and detail fall
    back to the theme's error_tone and error_detail."""
    t = _active
    colour = ink(tone or t.error_tone)
    card(d, left, right, fill=mix(t.panel, colour, 0.18))
    pad = 7
    inner = right - left - 2 * pad
    label, lsize = clip(d, "ERROR", t.label_size, inner, least=8, style=t.label_style)
    d.text((left + pad, t.top + 4), label, font=label_font(lsize), fill=colour)
    show = detail if detail is not None else t.error_detail
    if show and text:
        line, size = clip(d, text, t.row_size, inner, least=t.row_size, style=t.text_style)
        d.text((left + pad, t.bottom - 8), line, font=font(size, style=t.text_style),
               fill=t.text, anchor="ls")  # fmt: skip


def tile(
    d: ImageDraw.ImageDraw,
    left: int,
    right: int,
    t: Tile,
    dim: bool = False,
    tappable: bool = False,
) -> None:
    """One stat card: label, value and unit, a status dot, and a meter when it has one.
    tappable leaves the top-right corner for the tap mark (a Tab draws it), and moves the
    status dot just left of it."""
    th = _active
    card(d, left, right)
    pad = 7
    inner = right - left - 2 * pad
    has_dot = t.tone in STATUS
    room = tap_room() if tappable else 0
    label, lsize = clip(
        d, t.label.upper(), th.label_size, inner - (10 if has_dot else 0) - room, least=8,
        style=th.label_style,
    )  # fmt: skip
    d.text((left + pad, th.top + 4), label, font=label_font(lsize), fill=th.dim)
    if has_dot:
        status_dot(d, right - pad - 1 - room, th.top + 9, t.tone)
    number, unit = split_unit(t.value)
    value_ink = th.dim if dim or t.tone == "dim" or t.value == "--" else th.text
    uf = font(th.unit_size, style=th.label_style)
    uw = int(d.textlength(unit, font=uf)) + 2 if unit else 0
    size = th.value_size
    while size > 8 and d.textlength(number, font=value_font(size)) > inner - uw:
        size -= 1
    vf = value_font(size)
    # one baseline for number and unit, clear of the meter when there is one
    base = th.bottom - (7 + th.meter_height if t.frac is not None else 6)
    d.text((left + pad, base), number, font=vf, fill=value_ink, anchor="ls")
    if unit:
        nx = left + pad + d.textlength(number, font=vf) + 2
        d.text((nx, base), unit, font=uf, fill=th.dim, anchor="ls")
    if t.frac is not None:
        meter(d, left + pad, right - pad, th.bottom - 3 - th.meter_height, t.frac)


def tiles(
    d: ImageDraw.ImageDraw,
    items: list[Tile],
    x0: int | None = None,
    x1: int | None = None,
    dim: bool = False,
) -> None:
    """A row of equal cards between x0 and x1. dim greys every value (stale data)."""
    x0 = content_left() if x0 is None else x0
    x1 = content_right() if x1 is None else x1
    for t, (left, right) in zip(items, slots(x0, x1, [1.0] * len(items)), strict=True):
        tile(d, left, right, t, dim)


def dots(
    d: ImageDraw.ImageDraw, count: int, current: int, marks: dict[int, str] | None = None
) -> None:
    """Page indicator along the bottom of the header card: a dash for this page. marks gives a
    page a tone: its dot takes that colour, a little larger (a tab alert waiting there)."""
    t = _active
    if count < 2 or not t.title_width:
        return
    inner = t.title_width - t.gap - t.margin - 14
    step = min(7, inner // count)
    y = t.bottom - 6
    for i in range(count):
        x = t.margin + 7 + i * step
        if i == current:
            d.rounded_rectangle([x, y, x + 4, y + 2], radius=1, fill=t.text)
        elif marks and i in marks:
            d.ellipse([x, y - 1, x + 4, y + 3], fill=ink(marks[i]))
        else:
            d.rounded_rectangle([x + 1, y, x + 3, y + 2], radius=1, fill=t.faint)


def pill(d: ImageDraw.ImageDraw, x: int, y: int, text: str, tone: str, w: int = 0) -> int:
    """A small rounded tag. Returns its width."""
    t = _active
    f = font(9, style=t.label_style)
    tw = d.textlength(text, font=f)
    w = w or int(tw) + 10
    c = t.tones.get(tone, t.dim)
    d.rounded_rectangle([x, y, x + w, y + 11], radius=5, fill=mix(t.panel, c, 0.3))
    d.text((x + (w - tw) / 2, y), text, font=f, fill=mix(c, t.text, 0.35))
    return w


def message(d: ImageDraw.ImageDraw, text: str, tone: str = "dim", x0: int | None = None) -> None:
    """One card across the rest of the screen holding a line of text."""
    t = _active
    x0 = content_left() if x0 is None else x0
    x1 = content_right()
    card(d, x0, x1)
    text, size = clip(d, text, t.message_size, x1 - x0 - 20, least=10, style=t.text_style)
    d.text((x0 + 10, t.top + 13), text, font=font(size, style=t.text_style), fill=ink(tone))


def pct(frac: float | None) -> str:
    return "--" if frac is None else f"{frac * 100:.0f}%"
