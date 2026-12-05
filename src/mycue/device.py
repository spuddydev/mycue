"""The Nexus HID protocol.

Ported from NexusTool by willneedit, https://github.com/willneedit/NexusTool, file
NexusTool/Nexus.cs at commit 8f8c18e. It is MIT licensed, Copyright (c) 2025 willneedit: see
licenses/NexusTool-MIT.txt and NOTICE.md.

The pure parts (frame packets, touch reports, gestures) are split out from the
device class so they can be tested without hardware.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Iterator
from dataclasses import dataclass

import hid

VENDOR_ID = 0x1B1C
PRODUCT_ID = 0x1B8E
USAGE_PAGE = 12
WIDTH, HEIGHT = 640, 48
FRAME_BYTES = WIDTH * HEIGHT * 4  # RGBA
PACKET_SIZE = 1024
HEADER_SIZE = 8
PAYLOAD_SIZE = PACKET_SIZE - HEADER_SIZE

SWIPE_MIN = 50  # pixels of travel that make a swipe
TAP_MAX = 25  # most a finger may wander and still tap


class NexusNotFound(RuntimeError):
    pass


def to_bgra(rgba: bytes) -> bytes:
    """Swap red and blue: the Nexus takes pixels blue first (red sent as RGBA shows blue)."""
    out = bytearray(rgba)
    out[0::4], out[2::4] = rgba[2::4], rgba[0::4]
    return bytes(out)


def frame_packets(rgba: bytes) -> Iterator[bytes]:
    """Split a 640x48 frame, already in the device's BGRA order, into the 1024-byte output
    reports the Nexus expects."""
    if len(rgba) != FRAME_BYTES:
        raise ValueError(f"frame must be {FRAME_BYTES} bytes, got {len(rgba)}")
    offset = 0
    block = 0
    while offset < len(rgba):
        chunk = rgba[offset : offset + PAYLOAD_SIZE]
        offset += len(chunk)
        last = 1 if offset == len(rgba) else 0
        header = bytes(
            [0x02, 0x05, 0x40, last, block & 0xFF, 0x00, len(chunk) & 0xFF, len(chunk) >> 8]
        )
        yield (header + chunk).ljust(PACKET_SIZE, b"\x00")
        block += 1


@dataclass(frozen=True)
class TouchReport:
    down: bool
    x: int


def parse_touch(report: bytes) -> TouchReport | None:
    """A touch input report, or None when it is not one."""
    if len(report) < 8 or report[0:3] != b"\x01\x02\x21":
        return None
    return TouchReport(down=report[5] != 0, x=report[6] | (report[7] << 8))


@dataclass(frozen=True)
class Calibration:
    """How the touch panel's x maps to the screen's: reported = scale * screen + offset.

    The panel does not line up with the pixels. On the Nexus this was measured on, tapping
    marked lines gave reported = 1.026 * screen - 19.75, with about 6 px of scatter (the
    finger): the left half read up to 20 px short, and the leftmost ~20 px barely register.
    That is the default. Units may differ: `mycue calibrate` measures yours.
    """

    scale: float = 1.026
    offset: float = -19.75

    def __post_init__(self) -> None:
        if self.scale <= 0:
            raise ValueError("scale must be positive")

    @classmethod
    def identity(cls) -> Calibration:
        """No correction: gestures report the panel's own x."""
        return cls(1.0, 0.0)

    @classmethod
    def fit(cls, pairs: Iterable[tuple[float, float]]) -> Calibration:
        """The least-squares fit to (screen x, reported x) pairs from taps on known spots."""
        pts = list(pairs)
        n = len(pts)
        if len({s for s, _ in pts}) < 2:
            raise ValueError("need taps on at least two different spots")
        ms = sum(s for s, _ in pts) / n
        mr = sum(rx for _, rx in pts) / n
        var = sum((s - ms) ** 2 for s, _ in pts)
        scale = sum((s - ms) * (rx - mr) for s, rx in pts) / var
        if scale <= 0:
            raise ValueError("taps do not increase left to right, try again")
        return cls(round(scale, 4), round(mr - scale * ms, 2))

    def rms(self, pairs: Iterable[tuple[float, float]]) -> float:
        """The root-mean-square miss, in panel pixels, of this calibration over the pairs."""
        pts = list(pairs)
        return math.sqrt(sum((self.scale * s + self.offset - rx) ** 2 for s, rx in pts) / len(pts))

    def screen_x(self, raw: int) -> int:
        """Where on the screen a touch at panel x raw is."""
        return max(0, min(WIDTH - 1, round((raw - self.offset) / self.scale)))


@dataclass(frozen=True)
class Gesture:
    kind: str  # "tap", "jitter", "swipe_left", "swipe_right"
    x: int
    dx: int = 0  # travel from touch down to lift


def classify(first: int, last: int) -> Gesture:
    diff = last - first
    if diff >= SWIPE_MIN:
        return Gesture("swipe_right", first, diff)
    if diff <= -SWIPE_MIN:
        return Gesture("swipe_left", first, diff)
    if abs(diff) > TAP_MAX:
        return Gesture("jitter", first, diff)
    return Gesture("tap", first, diff)


@dataclass(frozen=True)
class Touch:
    """What one poll saw: gestures finished, and the drag so far while a finger is down."""

    gestures: list[Gesture]
    drag: int | None


class GestureTracker:
    """Feeds touch reports in, emits a gesture when a finger lifts. Positions are screen x,
    corrected from the panel's by calibration."""

    def __init__(self, calibration: Calibration | None = None) -> None:
        self.calibration = calibration or Calibration()
        self._first: int | None = None
        self._last: int | None = None

    @property
    def drag(self) -> int | None:
        if self._first is None or self._last is None:
            return None
        return self._last - self._first

    def feed(self, t: TouchReport) -> Gesture | None:
        if t.down:
            x = self.calibration.screen_x(t.x)
            if self._first is None:
                self._first = x
            self._last = x
            return None
        if self._first is None:
            return None
        g = classify(self._first, self._last if self._last is not None else self._first)
        self._first = self._last = None
        return g


class Nexus:
    def __init__(self, dev, calibration: Calibration | None = None) -> None:
        self._dev = dev
        self._tracker = GestureTracker(calibration)

    @property
    def calibration(self) -> Calibration:
        """How touch x is corrected to screen x. Settable."""
        return self._tracker.calibration

    @calibration.setter
    def calibration(self, value: Calibration) -> None:
        self._tracker.calibration = value

    @staticmethod
    def connected() -> bool:
        return any(i["usage_page"] == USAGE_PAGE for i in hid.enumerate(VENDOR_ID, PRODUCT_ID))

    @classmethod
    def open(cls, calibration: Calibration | None = None) -> Nexus:
        for info in hid.enumerate(VENDOR_ID, PRODUCT_ID):
            if info["usage_page"] == USAGE_PAGE:
                dev = hid.device()
                dev.open_path(info["path"])
                return cls(dev, calibration)
        raise NexusNotFound("iCUE Nexus not connected")

    def close(self) -> None:
        self._dev.close()

    def __enter__(self) -> Nexus:
        return self

    def __exit__(self, *_) -> None:
        self.close()

    def info(self) -> dict[str, str]:
        fw = bytes(self._dev.get_feature_report(5, 64))[6:]
        return {
            "manufacturer": self._dev.get_manufacturer_string() or "",
            "product": self._dev.get_product_string() or "",
            "serial": self._dev.get_serial_number_string() or "",
            "firmware": fw.split(b"\x00", 1)[0].decode("ascii", "replace").strip(),
        }

    def set_brightness(self, level: int) -> None:
        if not 0 <= level <= 100:
            raise ValueError("brightness must be 0-100")
        self._dev.send_feature_report(bytes([3, 1, level]))

    def blank(self) -> None:
        self._dev.send_feature_report(bytes([3, 4]))

    def stop_animation(self) -> None:
        self._dev.send_feature_report(bytes([3, 15]))

    def show(self, rgba: bytes) -> None:
        """Show a 640x48 RGBA frame. It is sent as BGRA, the order the device takes."""
        for packet in frame_packets(to_bgra(rgba)):
            if self._dev.write(packet) < 0:
                raise OSError("write to Nexus failed (unplugged?)")

    def poll(self, timeout_ms: int = 50, max_reports: int = 256) -> Touch:
        """Wait up to timeout_ms for input, then drain every queued report.

        hidapi keeps a short queue on macOS and drops the oldest reports when it fills, so
        reading one report per loop loses the lift that ends a swipe. A read timeout of 0
        blocks in hidapi, so the drain waits 1 ms for each next report instead.
        """
        gestures = []
        data = self._dev.read(64, max(timeout_ms, 1))
        n = 0
        while data and n < max_reports:
            t = parse_touch(bytes(data))
            g = self._tracker.feed(t) if t else None
            if g:
                gestures.append(g)
            n += 1
            data = self._dev.read(64, 1)
        return Touch(gestures, self._tracker.drag)
