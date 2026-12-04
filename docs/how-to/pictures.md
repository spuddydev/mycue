# Pictures, GIFs and backgrounds

Everything here is optional: with none of it set, the screen looks as it always has.

## A picture on a card

```python
with ui.tab("art"):
    ui.stat("cpu", cpu)
    ui.picture("cat.gif")                   # on a card, rounded like the others
    ui.picture("logo.png", card=False, size=48)  # no card: to the box's edges
```

`ui.picture` takes a path, bytes, a Pillow image or a `Picture`. GIFs (and animated PNG and
WebP) play at their own speed.

## A whole page

```python
ui.slide("rain.gif")                         # swiped to like a tab, no header or cards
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
lets it through the cards; `margin` and `gap` widen the gaps.

## How a picture fits

`fit` is how it meets its box, set per picture, per card or slide, or on the Theme
(`image_fit`, default `"cover"`):

| fit | does |
| --- | --- |
| `cover` | fills the box, cropping what spills over |
| `contain` | fits it all in; the rest stays clear |
| `stretch` | fills the box exactly, changing the shape |
| `tile` | repeats it at its own size |
| `none` | its own size, centred and cropped |

`smooth=False` (or `Theme.image_smooth=False`) keeps pixel art crisp.

## Animation and the frame rate

The screen redraws when an animation's next frame is due, at most `Theme.frame_rate` (15)
times a second. Each frame takes about 45 ms to upload, so the Nexus shows about 20 a second
at best: a faster GIF skips frames to keep its speed. Animations keep the loop busy, so a
still picture costs less than a GIF.
