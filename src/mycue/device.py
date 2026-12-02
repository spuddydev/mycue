"""The Nexus HID protocol.

Ported from NexusTool by willneedit, https://github.com/willneedit/NexusTool (MIT,
Copyright (c) 2025 willneedit; see licenses/NexusTool-MIT.txt and NOTICE.md), file
NexusTool/Nexus.cs at commit 8f8c18e.

The pure parts (frame packets, touch reports, gestures) are split out from the
device class so they can be tested without hardware.
"""

from __future__ import annotations

from collections.abc import Iterator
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
    """Feeds touch reports in, emits a gesture when a finger lifts."""

    def __init__(self) -> None:
        self._first: int | None = None
        self._last: int | None = None

    @property
    def drag(self) -> int | None:
        if self._first is None or self._last is None:
            return None
        return self._last - self._first

    def feed(self, t: TouchReport) -> Gesture | None:
        if t.down:
            if self._first is None:
                self._first = t.x
            self._last = t.x
            return None
        if self._first is None:
            return None
        g = classify(self._first, self._last if self._last is not None else self._first)
        self._first = self._last = None
        return g


class Nexus:
    def __init__(self, dev) -> None:
        self._dev = dev
        self._tracker = GestureTracker()

    @staticmethod
    def connected() -> bool:
        return any(i["usage_page"] == USAGE_PAGE for i in hid.enumerate(VENDOR_ID, PRODUCT_ID))

    @classmethod
    def open(cls) -> Nexus:
        for info in hid.enumerate(VENDOR_ID, PRODUCT_ID):
            if info["usage_page"] == USAGE_PAGE:
                dev = hid.device()
                dev.open_path(info["path"])
                return cls(dev)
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
