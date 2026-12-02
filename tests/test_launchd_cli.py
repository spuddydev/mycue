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


class TouchDev:
    """Queued touch reports in, frames and feature reports out."""

    def __init__(self, xs):
        self.reads = []
        for x in xs:
            self.reads += [[1, 2, 0x21, 0, 0, 1, x & 0xFF, x >> 8], [1, 2, 0x21, 0, 0, 0, 0, 0]]
        self.writes, self.features = [], []

    def read(self, size, timeout):
        return self.reads.pop(0) if self.reads else []

    def write(self, data):
        self.writes.append(bytes(data))
        return len(data)

    def send_feature_report(self, data):
        self.features.append(bytes(data))


def test_calibrate_pairs_raw_taps_with_each_line_and_restores_calibration(capsys):
    from mycue.device import Calibration, Nexus

    truth = Calibration(1.03, -18.0)
    raws = [round(truth.scale * t + truth.offset) for t in cli.TARGETS for _ in range(2)]
    n = Nexus(TouchDev(raws))
    pairs = cli.calibrate(n, timeout=1.0)
    lines = [t for t in cli.TARGETS for _ in range(2)]
    assert pairs == list(zip(lines, raws, strict=True))
    assert n.calibration == Calibration() and n._dev.features[-1] == bytes([3, 4])
    assert cli._report_calibration(pairs) == 0
    out = capsys.readouterr().out
    assert "mc.Calibration(1.03" in out
    assert cli._report_calibration(pairs[:2]) == 1  # one line only


def test_calibration_frame_marks_the_current_line():
    from PIL import Image

    img = Image.frombytes("RGBA", (640, 48), cli.calibration_frame(cli.TARGETS, 1, 0, 2))
    assert img.getpixel((180, 5))[:3] == (51, 140, 237)
    assert img.getpixel((40, 5))[:3] == (60, 60, 60)
