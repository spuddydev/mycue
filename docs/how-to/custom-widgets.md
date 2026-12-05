# Write your own widget

When cards with numbers are not enough, subclass `Widget` and draw with Pillow:

```python
import mycue as mc
from mycue import render as r


class Bars(mc.Widget):
    size = 2.0  # a float share of the row, or an int width in pixels

    def __init__(self, values):
        self.values = values  # a function returning a list of 0..1

    def draw(self, d, left, right, now):
        t = r.theme()  # draw in the app's theme
        r.card(d, left, right)
        vals = self.values()
        w = (right - left - 12) / max(1, len(vals))
        for i, v in enumerate(vals):
            x = left + 6 + i * w
            top = t.bottom - 4 - v * (t.bottom - t.top - 8)
            d.rectangle([x, top, x + w - 2, t.bottom - 4], fill=r.meter_colour(r.level_tone(v)))

    def visible(self):  # optional: hide the card
        return True

    def tap(self, x, now=0.0):  # optional: return a page to open, or None
        return mc.Log("bars", lambda: [f"{v:.0%}" for v in self.values()])


with ui.tab("custom"):
    ui.widget(Bars(lambda: [0.2, 0.5, 0.9]))
```

Defining `tap` makes the card tappable. On a tab with any tappable card, only those cards
react to taps. A tap in a gap goes to the nearest card. If whether your card opens something
depends on state, override the `tappable` property too. The tab draws the theme's tap mark
in the card's top-right corner, so leave `r.tap_room()` pixels clear there.

`d` is a Pillow `ImageDraw` for the whole 640x48 screen, and `left` and `right` are your
card's edges. Useful helpers in `mycue.render`:

| Helper | Does |
| --- | --- |
| `theme()` | the active Theme: colours, sizes, `top`, `bottom`, `gap` |
| `card(d, left, right, fill=None)` | the rounded card |
| `tile(d, left, right, Tile(...), dim=False)` | a whole stat card |
| `meter(d, x0, x1, y, frac)` | a thin bar |
| `status_dot(d, x, y, tone)` | a coloured dot |
| `pill(d, x, y, text, tone)` | a small tag |
| `font(size, mono=False, style=...)`, `value_font(size)` | the theme's fonts |
| `fit(d, text, size, width)`, `clip(...)` | shrink, then ellipsise, text to a width |
| `ink(tone)`, `mix(a, b, t)` | a tone's colour, and a blend of two colours |

`draw` runs about once a second, and every frame (about 20 a second) while something moves.
Keep it quick: read data from a source rather than fetching here.

## A whole page

To own the whole screen, subclass `mc.Page`: implement `draw(img, d, now)`, and optionally
`tap`, `swipe` and `visible`. Then add it with `ui.app.add_tab(page)`. See the
[framework reference](../reference/framework.md).
