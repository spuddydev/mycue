"""Is a website up, and how fast does it answer? With a popup log of recent checks.

uv run python examples/website_check.py https://example.com
"""

import sys
import time
import urllib.request
from collections import deque

import mycue as mc

URL = sys.argv[1] if len(sys.argv) > 1 else "https://example.com"
history: deque[tuple[str, str, str]] = deque(maxlen=50)


def check() -> dict:
    start = time.monotonic()
    try:
        with urllib.request.urlopen(URL, timeout=10) as resp:
            code = resp.status
    except Exception as e:
        history.appendleft(("down", f"{time.strftime('%H:%M')} {e}", "bad"))
        raise
    ms = (time.monotonic() - start) * 1000
    history.appendleft(("up", f"{time.strftime('%H:%M')} {code} in {ms:.0f} ms", "good"))
    return {"code": code, "ms": ms}


def build() -> mc.Display:
    ui = mc.Display()
    site = ui.source("site", check, every=30, retry=60)

    checks = ui.log("checks", lambda: history)
    with ui.tab("site", URL.split("//")[-1], source=site):
        ui.stat(
            "STATUS",
            lambda: site.value["code"],
            tone=lambda: "good" if site.value else "bad",
            tap=checks,
        )
        ui.stat("LATENCY", lambda: site.value["ms"], fmt="{:.0f}", unit="ms", warn=500, bad=2000)

    ui.alert(f"{URL} is down", when=lambda: site.error is not None, sub=lambda: site.error or "")
    return ui


if __name__ == "__main__":
    build().run(exit=True)
