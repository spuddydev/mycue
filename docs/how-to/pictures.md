# Pictures, GIFs, backgrounds and your own art

Everything here is optional: with none of it set, the screen looks as it always has.

## A picture on a card

```python
with ui.tab("art"):
    ui.stat("cpu", cpu)
    ui.picture("cat.gif")  # on a card, rounded like the others
    ui.picture("logo.png", card=False, size=48)  # no card: to the box's edges
```

`ui.picture` takes a path, bytes, a Pillow image or a `Picture`. GIFs (and animated PNG and
WebP) play at their own speed.

## A whole page

```python
ui.slide("rain.gif")  # swiped to like a tab, no header or cards
ui.slide("pixels.png", "art", smooth=False)  # nearest-neighbour scaling for pixel art
```

## Colours and a background

The `bg` colour is the surface and `panel` is the cards. A `background` picture draws over
`bg` behind everything. Set them for the whole app on the Theme, or for one tab:

```python
ui = mc.Display(theme=mc.Theme(background="stars.gif", card_opacity=0.6))

with ui.tab("music", theme={"bg": "#1a1030", "panel": "#2a1848"}):
    ...
```

Cards are opaque by default, so a background shows only in the gaps. `card_opacity` below 1
lets it through the cards. `margin` and `gap` widen the gaps.

## How a picture fits

`fit` is how it meets its box, set per picture, per card or slide, or on the Theme
(`image_fit`, default `"cover"`):

| fit | does |
| --- | --- |
| `cover` | fills the box, cropping what spills over |
| `contain` | fits it all in and leaves the rest clear |
| `stretch` | fills the box exactly, changing the shape |
| `tile` | repeats it at its own size |
| `none` | its own size, centred and cropped |

`smooth=False` (or `Theme.image_smooth=False`) keeps pixel art crisp.

## Painting your own

A function `paint(c, now)` draws on a clear `Canvas` the size of its box, every time the
box is drawn. Coordinates start at 0, 0, the box's top left.

```python
def heart(c, now):
    for x, y in HEART_PIXELS:
        c.pixel(x, y, "bad")


with ui.tab("art"):
    ui.canvas(heart, scale=3)  # a card, in pixels three screen pixels wide
    ui.canvas(wave, every=0.1, size=2.0)  # redrawn ten times a second

ui.slide(mc.Sketch(stars, scale=2, every=0.1))  # a whole page
mc.Theme(background=mc.Sketch(stars, every=0.1))  # behind everything
```

| Canvas | does |
| --- | --- |
| `width`, `height` | its size, after `scale` |
| `pixel(x, y, colour)` / `get(x, y)` | set or read one pixel |
| `line(x0, y0, x1, y1, colour, width=1)` | a line |
| `rect(x0, y0, x1, y1, colour, fill=True)` | a rectangle, corners included |
| `circle(x, y, radius, colour, fill=True)` | a circle |
| `text(x, y, text, colour="text", size=11)` | text, top left at x, y |
| `image(source, x=0, y=0, w=None, h=None, fit="contain", smooth=False, now=0.0)` | a picture, or a GIF's frame at `now` |
| `clear(colour=None)` | fill it all, or make it clear |
| `img`, `draw` | the Pillow image and ImageDraw, for anything else |

A colour is a tone name (`"accent"`, `"good"`, `"dim"`...), a hex string, a CSS name, or an
`(r, g, b)` or `(r, g, b, a)` tuple.

`scale` paints at a fraction of the size and scales up with crisp pixels: `scale=4` over the
whole screen is 160 x 12. `every` asks for a redraw that often. Without it the art redraws
only when the screen does, about once a second when idle. A paint function that raises draws
nothing for that frame, and its error is logged once. [`examples/art.py`](../../examples/art.py)
has all three kinds.

## Animation and the frame rate

The screen redraws when an animation's next frame is due, at most `Theme.frame_rate` (15)
times a second. Each frame takes about 45 ms to upload, so the Nexus shows about 20 a second
at best: a faster GIF skips frames to keep its speed. Animations keep the loop busy, so a
still picture costs less than a GIF or a canvas with `every`.
