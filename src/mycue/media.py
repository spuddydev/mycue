"""Pictures: still images and animated GIFs (or APNG and WebP), fitted to a box.

    logo = Picture("logo.png")
    rain = Picture("rain.gif", fit="tile", smooth=False)

A Picture loads its frames once and fits them to each size it is drawn at, caching the
result. An animation loops on the frame's time, so it plays at its own speed however often
the screen redraws. A redraw that comes late skips frames rather than slowing down.

fit is how the picture meets its box (FITS):

- "cover" fills the box and crops what spills over, keeping the shape
- "contain" fits it all inside and leaves the rest clear, keeping the shape
- "stretch" fills the box exactly, changing the shape
- "tile" repeats it at its own size from the top left
- "none" shows it at its own size, centred and cropped

smooth=False scales with nearest neighbour, which keeps pixel art crisp. Either left as None
takes the Theme's (image_fit, image_smooth) where it is drawn.
"""

from __future__ import annotations

import bisect
import io
import os
from os import PathLike

from PIL import Image, ImageSequence

FITS = ("cover", "contain", "stretch", "tile", "none")
MIN_FRAME_S = 0.02  # GIFs that say 0 ms mean "as fast as you can". Browsers use about this

Source = str | PathLike | bytes | Image.Image


class Drawable:
    """Anything drawn into a box like a picture: a Picture, or a canvas.Sketch.

    at(now) gives (frame, seconds until it changes or None). image(w, h, now, fit, smooth)
    gives that frame as an RGBA image of w x h."""

    def at(self, now: float) -> tuple[int, float | None]:
        return 0, None

    def image(self, w: int, h: int, now: float, fit: str = "cover", smooth: bool = True):
        raise NotImplementedError


class Picture(Drawable):
    def __init__(self, source: Source, fit: str | None = None, smooth: bool | None = None):
        if fit is not None and fit not in FITS:
            raise ValueError(f"fit must be one of {', '.join(FITS)}")
        self.fit, self.smooth = fit, smooth
        if isinstance(source, Image.Image):
            img = source
        elif isinstance(source, bytes):
            img = Image.open(io.BytesIO(source))
        else:
            img = Image.open(os.path.expanduser(source))
        self.frames: list[Image.Image] = []
        durations: list[float] = []
        for f in ImageSequence.Iterator(img):
            self.frames.append(f.convert("RGBA"))
            durations.append(max(MIN_FRAME_S, f.info.get("duration", 100) / 1000))
        self._ends = [sum(durations[: i + 1]) for i in range(len(durations))]
        self._fitted: dict[tuple, list[Image.Image | None]] = {}

    @property
    def size(self) -> tuple[int, int]:
        return self.frames[0].size

    @property
    def animated(self) -> bool:
        return len(self.frames) > 1

    def at(self, now: float) -> tuple[int, float | None]:
        """The frame shown at now, and the seconds until the next one (None when still)."""
        if not self.animated:
            return 0, None
        total = self._ends[-1]
        t = now % total
        i = min(bisect.bisect_right(self._ends, t), len(self.frames) - 1)
        return i, self._ends[i] - t

    def image(self, w: int, h: int, now: float, fit: str = "cover", smooth: bool = True):
        """The frame at now fitted to w x h, RGBA, clear where the picture is not."""
        i, _ = self.at(now)
        key = (w, h, fit, smooth)
        frames = self._fitted.setdefault(key, [None] * len(self.frames))
        if frames[i] is None:
            frames[i] = fitted(self.frames[i], w, h, fit, smooth)
        return frames[i]


def fitted(src: Image.Image, w: int, h: int, fit: str, smooth: bool) -> Image.Image:
    """src fitted to a w x h box (see FITS)."""
    if fit not in FITS:
        raise ValueError(f"fit must be one of {', '.join(FITS)}")
    resample = Image.Resampling.LANCZOS if smooth else Image.Resampling.NEAREST
    sw, sh = src.size
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if fit == "stretch":
        return src.resize((w, h), resample)
    if fit == "tile":
        for y in range(0, h, sh):
            for x in range(0, w, sw):
                out.paste(src, (x, y))
        return out
    if fit in ("cover", "contain"):
        pick = max if fit == "cover" else min
        scale = pick(w / sw, h / sh)
        size = (max(1, round(sw * scale)), max(1, round(sh * scale)))
        src = src.resize(size, resample)
        sw, sh = size
    out.paste(src, ((w - sw) // 2, (h - sh) // 2))
    return out
