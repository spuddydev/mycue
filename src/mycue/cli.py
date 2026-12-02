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
from mycue.device import HEIGHT, WIDTH, Nexus, NexusNotFound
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
        elif args.cmd == "demo":
            from mycue.run import run

            run(nexus, demo_app())
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="mycue", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("info", help="show the device's name, serial and firmware")
    sub.add_parser("brightness", help="set brightness 0-100").add_argument("level", type=int)
    sub.add_parser("test", help="show a test pattern")
    sub.add_parser("image", help="show an image, scaled to 640x48").add_argument("path")
    sub.add_parser("touch", help="print gestures for a while").add_argument("seconds", type=float)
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
