import plistlib
from pathlib import Path

import pytest

from mycue import cli, launchd


def test_plist_runs_helper_then_command_on_attach():
    p = plistlib.loads(launchd.plist("com.example.x", ["/bin/echo", "hi"], Path("/h")))
    assert p["Label"] == "com.example.x"
    assert p["ProgramArguments"] == ["/h", "/bin/echo", "hi"]
    match = p["LaunchEvents"]["com.apple.iokit.matching"]["com.example.x.attach"]
    assert (match["idVendor"], match["idProduct"]) == (0x1B1C, 0x1B8E)
    assert p["StandardOutPath"].endswith("com.example.x.log")


def test_plist_needs_a_command():
    with pytest.raises(ValueError):
        launchd.plist("x", [])


def test_install_passes_the_command_after_dashes(monkeypatch):
    got = {}
    monkeypatch.setattr(launchd, "install", lambda label, cmd: got.update(l=label, c=cmd) or "p")
    assert cli.main(["launchd", "install", "com.example.x", "--", "/bin/app", "--run"]) == 0
    assert got == {"l": "com.example.x", "c": ["/bin/app", "--run"]}


def test_demo_app_draws():
    app = cli.demo_app()
    assert len(app.frame()) == 640 * 48 * 4
    assert cli.test_pattern() and len(app.pages) == 2
