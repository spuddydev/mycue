"""mycue: drive the Nexus by hand, run a demo, and install a launchd agent."""

from __future__ import annotations

import argparse
import logging
import random
import sys
import time

from PIL import Image, ImageDraw

from mycue import launchd
from mycue.app import App
from mycue.device import HEIGHT, WIDTH, Calibration, Nexus, NexusNotFound
from mycue.display import Display


def test_pattern() -> bytes:
    img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 255))
    d = ImageDraw.Draw(img)
    for i, colour in enumerate([(220, 40, 40), (40, 200, 60), (40, 90, 230), (230, 200, 40)]):
        d.rectangle([i * 160, 0, i * 160 + 159, 7], fill=colour)
    d.text((8, 18), "mycue  -  tap or swipe me", fill=(255, 255, 255))
    return img.tobytes()


def image_frame(path: str) -> bytes:
    with Image.open(path) as im:
        return im.convert("RGBA").resize((WIDTH, HEIGHT)).tobytes()


TARGETS = (40, 180, 320, 460, 600)  # clear of the left edge, which barely registers


def calibration_frame(targets: tuple[int, ...], current: int, got: int, taps: int) -> bytes:
    """Lines at each target, the one to tap bright, and how many taps it still wants."""
    img = Image.new("RGBA", (WIDTH, HEIGHT), (0, 0, 0, 255))
    d = ImageDraw.Draw(img)
    for i, x in enumerate(targets):
        live = i == current
        d.rectangle([x - 1, 0, x + 1, HEIGHT - 1], fill=(51, 140, 237) if live else (60, 60, 60))
        if live:
            text = f"tap this line  {got + 1}/{taps}"
            tx = x + 8 if x < WIDTH // 2 else x - 8 - int(d.textlength(text))
            d.text((tx, 18), text, fill=(255, 255, 255))
    return img.tobytes()


def calibrate(
    nexus: Nexus,
    targets: tuple[int, ...] = TARGETS,
    taps: int = 2,
    timeout: float = 60.0,
) -> list[tuple[int, int]]:
    """Ask for taps on each target line in turn and return (screen x, panel x) pairs.

    Gestures report the panel's raw x meanwhile. The Nexus's calibration is put back after.
    Stops early when timeout seconds pass, with whatever pairs it has.
    """
    saved = nexus.calibration
    nexus.calibration = Calibration.identity()
    pairs: list[tuple[int, int]] = []
    i = got = 0
    end = time.monotonic() + timeout
    try:
        nexus.show(calibration_frame(targets, i, got, taps))
        while i < len(targets) and time.monotonic() < end:
            for g in nexus.poll(100).gestures:
                if g.kind != "tap" or i >= len(targets):
                    continue
                pairs.append((targets[i], g.x))
                got += 1
                if got == taps:
                    i, got = i + 1, 0
                if i < len(targets):
                    nexus.show(calibration_frame(targets, i, got, taps))
    finally:
        nexus.calibration = saved
    nexus.blank()
    return pairs


def _report_calibration(pairs: list[tuple[int, int]]) -> int:
    try:
        cal = Calibration.fit(pairs)
    except ValueError as e:
        print(f"calibration failed: {e}", file=sys.stderr)
        return 1
    before = Calibration().rms(pairs)
    print(f"scale {cal.scale}  offset {cal.offset}")
    print(f"miss {cal.rms(pairs):.1f} px from {len(pairs)} taps ({before:.1f} px with the default)")
    print(f"use it with: mc.Display(calibration=mc.Calibration({cal.scale}, {cal.offset}))")
    return 0


def demo_app() -> App:
    """Two tabs of made-up numbers: enough to try swiping, tapping and the issues log."""
    ui = Display()

    def wobble(base: float) -> float:
        return min(1.0, max(0.0, base + random.uniform(-0.05, 0.05)))

    with ui.tab("home", "mycue", home=True):
        ui.clock()
        ui.issues()
    with ui.tab("demo", "swipe me"):
        ui.stat("CPU", lambda: wobble(0.3), fmt="{:.0%}", meter=True)
        ui.stat("RAM", lambda: wobble(0.8), fmt="{:.0%}", meter=True)
        ui.stat("DISK", 0.93, fmt="{:.0%}", meter=True, warn=0.75, bad=0.9)
        ui.stat("TEMP", 48, unit="°C", warn=70, bad=85)
    ui.issue("demo", lambda: ["this is what an issue looks like"])
    return ui.app


def _device(args: argparse.Namespace) -> int:
    try:
        nexus = Nexus.open()
    except NexusNotFound as e:
        print(e, file=sys.stderr)
        return 2
    with nexus:
        if args.cmd == "info":
            for k, v in nexus.info().items():
                print(f"{k:12} {v}")
        elif args.cmd == "brightness":
            nexus.set_brightness(args.level)
        elif args.cmd == "test":
            nexus.show(test_pattern())
        elif args.cmd == "image":
            nexus.show(image_frame(args.path))
        elif args.cmd == "touch":
            end = time.monotonic() + args.seconds
            while time.monotonic() < end:
                for g in nexus.poll(100).gestures:
                    print(g.kind, g.x, g.dx, flush=True)
        elif args.cmd == "calibrate":
            print("tap each bright line on the Nexus, in turn", flush=True)
            return _report_calibration(calibrate(nexus, taps=args.taps, timeout=args.timeout))
        elif args.cmd == "demo":
            from mycue.run import exit_now, run

            run(nexus, demo_app())
            nexus.close()
            exit_now(0)
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="mycue", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("info", help="show the device's name, serial and firmware")
    sub.add_parser("brightness", help="set brightness 0-100").add_argument("level", type=int)
    sub.add_parser("test", help="show a test pattern")
    sub.add_parser("image", help="show an image, scaled to 640x48").add_argument("path")
    sub.add_parser("touch", help="print gestures for a while").add_argument("seconds", type=float)
    cal = sub.add_parser("calibrate", help="measure where touches land and print a Calibration")
    cal.add_argument("--taps", type=int, default=2, help="taps per line (default 2)")
    cal.add_argument("--timeout", type=float, default=60.0, help="seconds to wait (default 60)")
    sub.add_parser("demo", help="run a demo app until the Nexus is unplugged")
    ld = sub.add_parser("launchd", help="run a command whenever the Nexus is plugged in (macOS)")
    ldsub = ld.add_subparsers(dest="action", required=True)
    inst = ldsub.add_parser("install", help="install and load an agent")
    inst.add_argument("label", help="a reverse-DNS name, e.g. com.example.myapp")
    inst.add_argument("command", nargs=argparse.REMAINDER, help="-- then an absolute command")
    ldsub.add_parser("uninstall", help="unload and remove an agent").add_argument("label")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(name)s: %(message)s")

    if args.cmd == "launchd":
        if args.action == "uninstall":
            launchd.uninstall(args.label)
            print(f"removed {args.label}")
            return 0
        command = args.command[1:] if args.command[:1] == ["--"] else args.command
        if not command:
            p.error("launchd install needs a command after --")
        path = launchd.install(args.label, command)
        print(f"installed {args.label} ({path})")
        return 0
    return _device(args)


if __name__ == "__main__":
    sys.exit(main())
