# Change the look

Everything visual lives in one `Theme`. Pass it to `Display` (or `App`):

```python
ui = mc.Display(theme=mc.Theme(accent="#f97316"))
```

## Presets and tweaks

```python
mc.Theme()  # the default: dark
mc.Theme.dark()  # the same
mc.Theme.light()  # light cards on a pale grey
mc.Theme.light(accent="#7c3aed")  # a preset with changes
base.replace(gap=6, radius=10)  # a copy of any theme with changes
```

Themes are frozen, so `replace` returns a new one. To change the theme while running, set
`ui.theme = ...`.

## Colours

Colours take `"#rrggbb"`, `"#rgb"` or `(r, g, b)`:

| Field | Used for |
| --- | --- |
| `bg` | the screen behind the cards |
| `panel` | cards |
| `text` | values and titles |
| `dim` | labels, units, sub lines, stale values |
| `faint` | inactive page dots, empty meters |
| `accent` | header names and meters below `meter_warn` |
| `good`, `warn`, `bad` | status dots, meters and alerts |

## Fonts

```python
mc.Theme(
    font="~/Library/Fonts/Inter.ttf",  # labels, titles, text
    value_font="~/Library/Fonts/Oswald.ttf",  # big numbers (defaults to font)
    mono_font="~/Library/Fonts/JetBrainsMono.ttf",
)
```

Any TTF or OTF works. With no font set, mycue uses the system font: SF Pro on macOS, DejaVu
on Linux, Segoe UI on Windows. If it finds none, it falls back to Pillow's built-in font.

Variable fonts can carry named styles. `value_style` ("Condensed Semibold"), `label_style`,
`title_style` and `text_style` pick them, and they do nothing with a plain font. Condensed
faces suit the strip: numbers stay large in narrow cards.

## Sizes and layout

```python
mc.Theme(
    value_size=24,  # biggest a value may be; it shrinks to fit
    title_size=18,
    margin=2,
    gap=6,
    radius=10,
    title_width=0,  # no header card: cards start at the left edge
    meter_height=4,
)
```

See the [Theme reference](../reference/theme.md) for every field.

## Animation

`slide_frames` (5) and `fade_frames` (4) set how many frames a swipe slide or a fade takes. One
frame is about 45 ms on the device, so a lower number is a snappier animation.

## Seeing it

```python
ui.preview("look.png")
```

[examples/theming.py](https://github.com/spuddydev/mycue/blob/main/examples/theming.py) is a starting point.
