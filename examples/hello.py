"""The smallest mycue app: a clock and one number.

uv run python examples/hello.py
"""

import mycue as mc


def build() -> mc.Display:
    ui = mc.Display()
    with ui.tab("hello", "mycue"):
        ui.clock()
        ui.stat("ANSWER", 42)
    return ui


if __name__ == "__main__":
    raise SystemExit(build().run())
