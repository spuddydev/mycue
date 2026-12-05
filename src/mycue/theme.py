"""Theme: every colour, font, size and spacing the drawing uses, in one place.

    Theme()                                   # the default: dark, SF Pro on macOS
    Theme.light()
    Theme(accent="#ff8800", font="~/fonts/Inter.ttf", radius=10)
    Theme.dark().replace(good="#22c55e", gap=6)

Colours take "#rrggbb", "#rgb" or an (r, g, b) tuple. Fonts are paths to TTF or OTF files.
Left as None, a system font is used (SF Pro on macOS, DejaVu on Linux, Segoe UI on
Windows), or failing that Pillow's built-in font. The *_style fields name an instance of a
variable font, such as "Condensed Semibold". With a font that is not variable they do nothing.
"""

from __future__ import annotations

import dataclasses
import os
from collections.abc import Callable
from dataclasses import dataclass, field

from mycue.device import HEIGHT
from mycue.media import FITS, Drawable, Picture, Source

Colour = tuple[int, int, int]

SYSTEM_SANS = (
    "/System/Library/Fonts/SFNS.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
    "C:/Windows/Fonts/segoeui.ttf",
)
SYSTEM_MONO = (
    "/System/Library/Fonts/SFNSMono.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/TTF/DejaVuSansMono.ttf",
    "C:/Windows/Fonts/consola.ttf",
)
TONES = ("text", "dim", "faint", "accent", "good", "warn", "bad")


class _Default:
    """The value of an argument left out, where None means something of its own (never):
    take the theme's default."""

    def __repr__(self) -> str:
        return "DEFAULT"


DEFAULT = _Default()

POPUP_EXITS = ("double_tap", "idle", "swipe_back")  # how a popup may close
STAT_ERRORS = ("dash", "card")
TRANSITIONS = ("cut", "fade")  # how a popup opens, closes and changes tab
TAP_MARKS = ("dot", "ring", "square", "diamond", "star", "finger", "none")
COLOURS = ("bg", "panel", "text", "dim", "faint", "accent", "good", "warn", "bad")


def colour(value: str | tuple[int, ...]) -> Colour:
    """An (r, g, b) tuple from "#rrggbb", "#rgb" or a tuple of three or four ints."""
    if isinstance(value, str):
        h = value.lstrip("#")
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        if len(h) != 6:
            raise ValueError(f"not a colour: {value!r}")
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    if len(value) not in (3, 4) or not all(0 <= int(c) <= 255 for c in value):
        raise ValueError(f"not a colour: {value!r}")
    return int(value[0]), int(value[1]), int(value[2])


def system_font(mono: bool = False) -> str | None:
    """The first system font found, or None for Pillow's built-in one."""
    for path in SYSTEM_MONO if mono else SYSTEM_SANS:
        if os.path.exists(path):
            return path
    return None


@dataclass(frozen=True)
class Theme:
    # colours: the surface, cards, text inks, and the accent and status tones
    bg: Colour | str = (0, 0, 0)
    panel: Colour | str = (20, 22, 27)
    text: Colour | str = (239, 239, 239)
    dim: Colour | str = (140, 142, 150)
    faint: Colour | str = (80, 82, 90)
    accent: Colour | str = (51, 140, 237)
    good: Colour | str = (10, 172, 35)
    warn: Colour | str = (226, 152, 10)
    bad: Colour | str = (235, 98, 99)

    # fonts: paths, or None for the system's. Styles pick a variable font's instance
    font: str | None = None
    mono_font: str | None = None
    value_font: str | None = None  # the big numbers, or the font when None
    value_style: str = "Condensed Semibold"
    label_style: str = "Semibold"
    title_style: str = "Semibold"
    text_style: str = "Medium"

    # sizes in pixels: the most each may be (text shrinks to fit)
    title_size: int = 16
    sub_size: int = 10
    label_size: int = 9
    value_size: int = 21
    unit_size: int = 11
    message_size: int = 14
    row_size: int = 11
    clock_size: int = 32

    # layout
    margin: int = 3  # around the edge of the screen
    gap: int = 4  # between cards
    radius: int = 6  # card corners
    card_opacity: float = 1.0  # 0 to 1: below 1 the background shows through the cards

    # pictures: a background drawn over bg behind everything (a path or a Picture), and how
    # pictures fit their box unless they say (see mycue.media)
    background: Source | Drawable | None = None
    image_fit: str = "cover"  # one of media.FITS
    image_smooth: bool = True  # False scales with nearest neighbour, for pixel art
    frame_rate: float = 15.0  # the most redraws a second an animation asks for
    title_width: int = 66  # the header card with its gap, 0 for none
    meter_height: int = 3

    # the tap mark in a card's top-right corner, saying a tap opens something: one of
    # TAP_MARKS, or a function (d, x, y, size, colour) drawing one centred on x, y
    tap_mark: str | Callable = "dot"
    tap_colour: Colour | str | None = None  # the accent when None
    tap_size: int = 7

    # meters: fill colour changes at these fractions
    meter_warn: float = 0.75
    meter_bad: float = 0.9

    # values: these endings draw smaller and dimmer than the number before them
    units: tuple[str, ...] = field(default=("%", "°C", "°F", "ms", "KB", "MB", "GB", "TB"))

    # animation, in frames shown (each upload is ~45 ms)
    slide_frames: int = 5
    fade_frames: int = 4

    # behaviour: defaults each item can override with its own argument
    confirm_for: float = 3.0  # seconds a first tap stays armed, waiting for the second
    alert_confirm: bool = True  # an alert's banner hides on a second tap, not the first
    button_confirm: bool = True  # a button runs on a second tap, not the first
    button_show_for: float = 5.0  # seconds a button shows done or failed

    # popups and logs: each Popup or Log can override these with its own argument
    popup_exits: tuple[str, ...] = ("double_tap", "idle")  # see POPUP_EXITS
    popup_idle: float = 30.0  # seconds untouched before the "idle" exit closes it
    popup_transition: str = "cut"  # or "fade": how it opens, closes and changes tab
    popup_confirm: bool = True  # the "double_tap" exit takes two taps, or one when False
    double_tap_for: float = 0.6  # most seconds between a popup's two closing taps
    log_scroll_every: float = 2.5  # seconds between a log's auto-scroll steps
    log_hold: float = 15.0  # seconds auto-scroll waits after a swipe
    log_empty: str = "nothing to show"  # what an empty log says
    log_empty_tone: str = "dim"

    # the app and its cards: each overridable where the item is made
    alert_timeout: float | None = 60.0  # seconds a banner shows before hiding as if tapped
    alert_tone: str = "bad"  # a banner's colour
    alert_switch: bool = False  # a tab's alert jumps to its tab when it starts holding
    home_after: float = 30.0  # seconds untouched before a home tab takes the screen back
    button_text: str = "run"  # what an idle button says
    clock_format: str = "%H:%M"  # a clock card's strftime format
    text_tone: str = "dim"  # a text card's tone
    error_tone: str = "bad"  # a broken card's colour
    error_detail: bool = True  # a broken card shows the exception, not just "error"
    stat_error: str = "dash"  # a stat whose value raises shows "--" ("dash") or an error card

    def __post_init__(self) -> None:
        for name in COLOURS:
            object.__setattr__(self, name, colour(getattr(self, name)))
        if self.tap_colour is not None:
            object.__setattr__(self, "tap_colour", colour(self.tap_colour))
        if not callable(self.tap_mark) and self.tap_mark not in TAP_MARKS:
            raise ValueError(f"tap_mark must be one of {', '.join(TAP_MARKS)} or a function")
        if self.tap_size < 3:
            raise ValueError("tap_size must be at least 3")
        for name in ("font", "mono_font", "value_font"):
            path = getattr(self, name)
            if path is not None:
                object.__setattr__(self, name, os.path.expanduser(str(path)))
        if not 0 <= self.meter_warn <= self.meter_bad:
            raise ValueError("meter_warn must be between 0 and meter_bad")
        if self.background is not None:
            if not isinstance(self.background, Drawable):
                object.__setattr__(self, "background", Picture(self.background))
        if self.image_fit not in FITS:
            raise ValueError(f"image_fit must be one of {', '.join(FITS)}")
        if self.stat_error not in STAT_ERRORS:
            raise ValueError(f"stat_error must be one of {STAT_ERRORS}")
        if self.frame_rate <= 0:
            raise ValueError("frame_rate must be positive")
        if self.radius < 0 or self.margin < 0 or self.gap < 0:
            raise ValueError("radius, margin and gap must not be negative")
        if not 0 <= self.card_opacity <= 1:
            raise ValueError("card_opacity must be between 0 and 1")
        if self.slide_frames < 1 or self.fade_frames < 1:
            raise ValueError("slide_frames and fade_frames must be at least 1")
        unknown = set(self.popup_exits) - set(POPUP_EXITS)
        if unknown:
            raise ValueError(f"unknown popup exits: {sorted(unknown)}")
        if self.popup_transition not in TRANSITIONS:
            raise ValueError(f"popup_transition must be one of {TRANSITIONS}")
        if min(self.popup_idle, self.double_tap_for, self.log_scroll_every) <= 0:
            raise ValueError("popup_idle, double_tap_for and log_scroll_every must be positive")
        if self.alert_timeout is not None and self.alert_timeout <= 0:
            raise ValueError("alert_timeout must be positive, or None to wait for a tap")
        if self.home_after <= 0:
            raise ValueError("home_after must be positive")
        if self.confirm_for <= 0 or self.button_show_for < 0:
            raise ValueError("confirm_for must be positive and button_show_for not negative")

    def replace(self, **changes) -> Theme:
        """A copy with some fields changed."""
        return dataclasses.replace(self, **changes)

    @classmethod
    def dark(cls, **changes) -> Theme:
        return cls(**changes)

    @classmethod
    def light(cls, **changes) -> Theme:
        base = dict(
            bg=(236, 238, 242),
            panel=(255, 255, 255),
            text=(20, 22, 27),
            dim=(96, 100, 110),
            faint=(190, 194, 202),
            accent=(20, 110, 210),
            good=(14, 140, 40),
            warn=(196, 120, 0),
            bad=(210, 50, 50),
        )
        return cls(**{**base, **changes})

    @property
    def tones(self) -> dict[str, Colour]:
        """Tone names to colours: text, dim, faint, accent, good, warn, bad."""
        return {
            n: getattr(self, n) for n in ("text", "dim", "faint", "accent", "good", "warn", "bad")
        }

    @property
    def top(self) -> int:
        return self.margin

    @property
    def bottom(self) -> int:
        return HEIGHT - self.margin - 1
