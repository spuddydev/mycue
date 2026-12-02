"""Run a command only while the Nexus is plugged in, on macOS, with a launchd agent.

launchd starts a job whose plist has a com.apple.iokit.matching LaunchEvent when the device
appears. Unless the job takes that event off the stream, launchd starts it again every time
it exits, so the agent runs a small C helper (nexus-launch.c, shipped with this package)
that drains the event and then execs the command. The command should exit when the Nexus
goes away, as mycue.run does.
"""

from __future__ import annotations

import os
import plistlib
import shutil
import subprocess
from importlib.resources import files
from pathlib import Path

from mycue.device import PRODUCT_ID, VENDOR_ID

HELPER = Path.home() / ".local" / "libexec" / "nexus-launch"
AGENTS = Path.home() / "Library" / "LaunchAgents"
LOGS = Path.home() / "Library" / "Logs"


def plist(label: str, command: list[str], helper: Path = HELPER, log: Path | None = None) -> bytes:
    """The agent's plist: run helper, then command, each time the Nexus attaches."""
    if not command:
        raise ValueError("command is empty")
    log = log or LOGS / f"{label}.log"
    return plistlib.dumps(
        {
            "Label": label,
            "ProgramArguments": [str(helper), *command],
            "LaunchEvents": {
                "com.apple.iokit.matching": {
                    f"{label}.attach": {
                        "IOProviderClass": "IOUSBHostDevice",
                        "idVendor": VENDOR_ID,
                        "idProduct": PRODUCT_ID,
                        "IOMatchLaunchStream": True,
                    }
                }
            },
            "StandardOutPath": str(log),
            "StandardErrorPath": str(log),
            "ProcessType": "Background",
        }
    )


def _domain() -> str:
    return f"gui/{os.getuid()}"


def _bootout(label: str) -> None:
    subprocess.run(["launchctl", "bootout", f"{_domain()}/{label}"], capture_output=True)


def build_helper(dest: Path = HELPER) -> Path:
    """Compile nexus-launch.c to dest with the system C compiler."""
    cc = shutil.which("cc")
    if cc is None:
        raise RuntimeError("no C compiler: install the Xcode command line tools")
    dest.parent.mkdir(parents=True, exist_ok=True)
    src = files("mycue").joinpath("nexus-launch.c").read_text()
    subprocess.run([cc, "-O2", "-x", "c", "-o", str(dest), "-"], input=src.encode(), check=True)
    return dest


def install(label: str, command: list[str], log: Path | None = None) -> Path:
    """Build the helper, write the agent's plist and load it. Returns the plist's path.

    command must be absolute (launchd has no PATH of yours), e.g.
    ["/Users/me/.local/bin/uv", "run", "--project", "/Users/me/myapp", "myapp"].
    """
    _bootout(label)
    helper = build_helper()
    path = AGENTS / f"{label}.plist"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(plist(label, command, helper, log))
    subprocess.run(["launchctl", "bootstrap", _domain(), str(path)], check=True)
    return path


def uninstall(label: str) -> None:
    """Unload the agent and remove its plist. The shared helper stays."""
    _bootout(label)
    (AGENTS / f"{label}.plist").unlink(missing_ok=True)
