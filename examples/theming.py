"""Change the look: colours, fonts, spacing. Writes a preview PNG; no device needed.

uv run python examples/theming.py
"""

import mycue as mc

THEME = mc.Theme.dark(
    accent="#f97316",  # orange headers and meters
    good="#22c55e",
    radius=10,  # rounder cards
    gap=6,
    title_width=80,  # a wider header card
    # font="~/Library/Fonts/Inter.ttf",       # any TTF or OTF
    # value_font="~/Library/Fonts/Oswald.ttf",
    meter_warn=0.6,
    meter_bad=0.85,
)


def build() -> mc.Display:
    ui = mc.Display(theme=THEME)
    with ui.tab("themed", "orange"):
        ui.stat("CPU", 0.35, fmt="{:.0%}", meter=True)
        ui.stat("RAM", 0.7, fmt="{:.0%}", meter=True)
        ui.stat("GPU", 0.9, fmt="{:.0%}", meter=True)
        ui.stat("FANS", "ok", tone="good")
    return ui


if __name__ == "__main__":
    build().preview("theming.png")
    print("wrote theming.png")
