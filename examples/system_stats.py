"""This Mac's load, disk and uptime, using only the standard library.

uv run python examples/system_stats.py
"""

import os
import shutil
import subprocess
import time

import mycue as mc


def read_stats() -> dict:
    load1, _, _ = os.getloadavg()
    disk = shutil.disk_usage("/")
    boot = subprocess.run(["sysctl", "-n", "kern.boottime"], capture_output=True, text=True)
    # "{ sec = 1764000000, usec = 0 } ..." on macOS; empty elsewhere
    sec = boot.stdout.split("sec = ")[1].split(",")[0] if "sec = " in boot.stdout else None
    return {
        "load": load1 / (os.cpu_count() or 1),
        "disk": disk.used / disk.total,
        "free_gb": disk.free / 1e9,
        "up_h": (time.time() - int(sec)) / 3600 if sec else None,
    }


def build() -> mc.Display:
    ui = mc.Display(brightness=60)
    stats = ui.source("stats", read_stats, every=5)

    with ui.tab("home", home=True):
        ui.clock()
        ui.issues()

    with ui.tab("mac", "this machine", source=stats):
        ui.stat("LOAD", lambda: stats.value["load"], fmt="{:.0%}", meter=True)
        ui.stat("DISK", lambda: stats.value["disk"], fmt="{:.0%}", meter=True)
        ui.stat("FREE", lambda: stats.value["free_gb"], fmt="{:.0f}", unit=" GB", warn=50, bad=10)
        ui.stat("UP", lambda: stats.value["up_h"], fmt="{:.0f}", unit="h")

    ui.issue("disk", lambda: ["disk over 90% full"] if stats.value["disk"] > 0.9 else [])
    ui.alert("Disk almost full", when=lambda: stats.value["free_gb"] < 5, sub="under 5 GB free")
    return ui


if __name__ == "__main__":
    raise SystemExit(build().run())
