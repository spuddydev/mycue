"""Drawing your own art: a function paints a Canvas, shown wherever a picture can be.

    def sky(c, now):
        c.clear("#000010")
        for i in range(20):
            c.pixel((i * 37 + int(now * 5)) % c.width, i * 7 % c.height, "white")

    ui.canvas(sky, scale=2, every=0.1)  # a card, at half resolution, redrawn 10 times a second
    ui.slide(Sketch(sky))  # a whole page
    mc.Theme(background=Sketch(sky))  # behind everything

The function is called with a fresh, clear Canvas the size of its box, and the frame's time.
Coordinates are the box's, from 0, 0 at its top left. scale paints at 1/scale the size and
scales up with crisp pixels: scale=4 on the whole screen is 160 x 12 big pixels. every asks
for a redraw that often for animation. None redraws only when the screen does (about once a
second when idle). A function that raises draws nothing that frame, and logs the error
once until it next succeeds.

Colours are a tone name ("accent", "good", "dim"...), a hex string, a CSS name, or an (r, g,
b) or (r, g, b, a) tuple. For anything more, c.draw is the Pillow ImageDraw and c.img the
image.
"""

from __future__ import annotations

import logging
from collections.abc import Callable

from PIL import Image, ImageColor, ImageDraw

from mycue import render as r
from mycue.media import Drawable, Picture, Source, fitted

log = logging.getLogger(__name__)

Ink = str | tuple[int, ...]


def ink(c: Ink) -> tuple[int, int, int, int]:
    """A colour as RGBA: a tone name, a hex or CSS name, or a tuple."""
    if isinstance(c, str):
        tones = r.theme().tones
        rgb = tones.get(c) or ImageColor.getrgb(c)
    else:
        rgb = tuple(int(v) for v in c)
    return (*rgb, 255) if len(rgb) == 3 else tuple(rgb)  # type: ignore[return-value]


class Canvas:
    """A clear image to paint, the size of the box (divided by the sketch's scale)."""

    def __init__(self, width: int, height: int) -> None:
        self.width, self.height = width, height
        self.img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        self.draw = ImageDraw.Draw(self.img)

    def clear(self, colour: Ink | None = None) -> None:
        """Fill it all with colour, or make it clear again."""
        self.draw.rectangle([0, 0, self.width, self.height], fill=ink(colour or (0, 0, 0, 0)))

    def pixel(self, x: int, y: int, colour: Ink) -> None:
        """One pixel. Off the canvas it does nothing."""
        if 0 <= x < self.width and 0 <= y < self.height:
            self.img.putpixel((int(x), int(y)), ink(colour))

    def get(self, x: int, y: int) -> tuple[int, int, int, int]:
        """The colour painted at x, y so far."""
        return self.img.getpixel((int(x), int(y)))  # type: ignore[return-value]

    def line(self, x0: float, y0: float, x1: float, y1: float, colour: Ink, width: int = 1):
        self.draw.line([(x0, y0), (x1, y1)], fill=ink(colour), width=width)

    def rect(self, x0: float, y0: float, x1: float, y1: float, colour: Ink, fill: bool = True):
        """A rectangle with corners x0, y0 and x1, y1 included. fill=False for its outline."""
        c = ink(colour)
        self.draw.rectangle([x0, y0, x1, y1], fill=c if fill else None, outline=c)

    def circle(self, x: float, y: float, radius: float, colour: Ink, fill: bool = True):
        """A circle centred on x, y. fill=False for its outline."""
        c = ink(colour)
        box = [x - radius, y - radius, x + radius, y + radius]
        self.draw.ellipse(box, fill=c if fill else None, outline=c)

    def text(self, x: float, y: float, text: str, colour: Ink = "text", size: int = 11):
        """text with its top left at x, y, in the theme's font."""
        self.draw.text((x, y), text, font=r.font(size), fill=ink(colour))

    def image(
        self,
        source: Source | Picture,
        x: int = 0,
        y: int = 0,
        w: int | None = None,
        h: int | None = None,
        fit: str = "contain",
        smooth: bool = False,
        now: float = 0.0,
    ) -> None:
        """A picture (or a GIF's frame at now) fitted to w x h at x, y. Its own size when
        w and h are None."""
        pic = source if isinstance(source, Picture) else Picture(source)
        if w is None and h is None:
            frame = pic.frames[pic.at(now)[0]]
        else:
            frame = fitted(pic.frames[pic.at(now)[0]], w or pic.size[0], h or pic.size[1], fit,
                           smooth)  # fmt: skip
        self.img.alpha_composite(frame, (int(x), int(y)))


class Sketch(Drawable):
    """paint(canvas, now) as a picture. scale paints at 1/scale the size, scaled up crisply.
    every asks for a redraw that often (None: only when the screen redraws anyway)."""

    def __init__(
        self,
        paint: Callable[[Canvas, float], object],
        scale: int = 1,
        every: float | None = None,
    ) -> None:
        if scale < 1:
            raise ValueError("scale must be at least 1")
        if every is not None and every <= 0:
            raise ValueError("every must be positive, or None")
        self.paint, self.scale, self.every = paint, int(scale), every
        self._failed = False

    def at(self, now: float) -> tuple[int, float | None]:
        return 0, self.every

    def image(self, w: int, h: int, now: float, fit: str = "cover", smooth: bool = True):
        c = Canvas(max(1, -(-w // self.scale)), max(1, -(-h // self.scale)))
        try:
            self.paint(c, now)
            self._failed = False
        except Exception:
            if not self._failed:
                log.exception("sketch %r failed", getattr(self.paint, "__name__", self.paint))
            self._failed = True
            return Image.new("RGBA", (w, h), (0, 0, 0, 0))
        img = c.img
        if self.scale > 1:
            img = img.resize(
                (c.width * self.scale, c.height * self.scale), Image.Resampling.NEAREST
            )
        return img.crop((0, 0, w, h))
