# Theme reference

`mycue.Theme` is a frozen dataclass. Construct it with keyword arguments. Use
`Theme.dark(**changes)` or `Theme.light(**changes)` for a preset, and `theme.replace(**changes)`
for a copy with changes. Colours accept `"#rrggbb"`, `"#rgb"` or `(r, g, b)` and are stored as
tuples. Font paths expand `~`.

| Field | Default | Notes |
| --- | --- | --- |
| `bg` | `#000000` | surface |
| `panel` | `#14161b` | cards |
| `text` | `#efefef` | values and titles |
| `dim` | `#8c8e96` | labels, units, stale values |
| `faint` | `#50525a` | inactive page dots |
| `accent` | `#338ced` | headers, meters |
| `good` | `#0aac23` | status |
| `warn` | `#e2980a` | status, meters from meter_warn |
| `bad` | `#eb6263` | status, meters from meter_bad, alerts |
| `font` | `None` | labels, titles, text |
| `mono_font` | `None` | log figures |
| `value_font` | `None` | the big numbers, or the font when None |
| `value_style` | `'Condensed Semibold'` | variable-font style for values |
| `label_style` | `'Semibold'` | labels, units, page hints |
| `title_style` | `'Semibold'` | header titles, banner text |
| `text_style` | `'Medium'` | sub lines, messages, log rows |
| `title_size` | `16` | header title |
| `sub_size` | `10` | header sub line |
| `label_size` | `9` | card labels |
| `value_size` | `21` | card values |
| `unit_size` | `11` | units after values |
| `message_size` | `14` | one-line messages |
| `row_size` | `11` | log rows |
| `clock_size` | `32` | the clock |
| `margin` | `3` | around the edge of the screen |
| `gap` | `4` | between cards |
| `radius` | `6` | card corners, overridden by a card's own `radius=` |
| `card_opacity` | `1.0` | 0 to 1. Below 1 the surface (or a background) shows through the cards |
| `background` | `None` | a picture over `bg` behind everything: a path, bytes, a Pillow image or a `Picture`. GIFs animate |
| `image_fit` | `'cover'` | how pictures fit their box unless they say: `cover`, `contain`, `stretch`, `tile`, `none` |
| `image_smooth` | `True` | False scales pictures with nearest neighbour, for pixel art |
| `frame_rate` | `15.0` | the most redraws a second an animation asks for |
| `title_width` | `66` | the header card with its gap, 0 for none |
| `meter_height` | `3` | bar thickness |
| `tap_mark` | `'dot'` | what marks a card a tap opens: `dot`, `ring`, `square`, `diamond`, `star`, `finger`, `none`, or a function |
| `tap_colour` | `None` | the tap mark's colour, or the accent when None |
| `tap_size` | `7` | the tap mark's size in pixels, at least 3 |
| `meter_warn` | `0.75` | meter turns warn at this fraction |
| `meter_bad` | `0.9` | meter turns bad at this fraction |
| `units` | `('%', '°C', '°F', 'ms', 'KB', 'MB', 'GB', 'TB')` | suffixes drawn smaller after a number |
| `slide_frames` | `5` | frames a swipe's slide takes |
| `fade_frames` | `4` | frames each half of a fade takes |
| `confirm_for` | `3.0` | seconds a first tap stays armed, waiting for the second |
| `alert_confirm` | `True` | an alert's banner hides on a second tap (per alert: `confirm=`) |
| `button_confirm` | `True` | a button runs on a second tap (per button: `confirm=`) |
| `button_show_for` | `5.0` | seconds a button shows done or failed (per button: `show_for=`) |
| `popup_exits` | `('double_tap', 'idle')` | how a popup closes: any of `double_tap`, `idle`, `swipe_back` (per popup: `exits=`) |
| `popup_idle` | `30.0` | seconds untouched before the `idle` exit closes a popup (per popup: `idle=`) |
| `popup_transition` | `'cut'` | `cut` or `fade`, for opening, closing and changing tab (per popup: `transition=`) |
| `popup_confirm` | `True` | the `double_tap` exit takes two taps, or one when False (per popup: `confirm=`) |
| `double_tap_for` | `0.6` | most seconds between a popup's two closing taps |
| `log_scroll_every` | `2.5` | seconds between a log's auto-scroll steps (per log: `scroll_every=`) |
| `log_hold` | `15.0` | seconds a log's auto-scroll waits after a swipe (per log: `hold=`) |
| `log_empty` | `'nothing to show'` | what an empty log says (per log: `empty=`) |
| `log_empty_tone` | `'dim'` | its tone (per log: `empty_tone=`) |
| `alert_timeout` | `60.0` | seconds a banner shows before hiding as if tapped. None waits for the tap (per app: `banner_timeout=`) |
| `alert_tone` | `'bad'` | a banner's colour (per alert: `tone=`) |
| `alert_switch` | `False` | a tab's alert jumps to its tab when it starts holding (per alert: `switch=`) |
| `home_after` | `30.0` | seconds untouched before a home tab takes the screen back (per Display or tab: `home_after=`) |
| `button_text` | `'run'` | what an idle button says (per button: `text=`) |
| `clock_format` | `'%H:%M'` | a clock card's strftime format (per clock: `fmt=`) |
| `text_tone` | `'dim'` | a text card's tone (per card: `tone=`) |
| `error_tone` | `'bad'` | an error card's colour (per widget: `error_tone`) |
| `stat_error` | `'dash'` | what a stat whose value raises shows: `dash` (`--`) or `card` (an error card). Per stat, `error=` |
| `error_detail` | `True` | an error card shows the exception, not just ERROR (per widget: `error_detail`) |

Every default an item has lives here, and the item's own argument overrides it. Where None
already means something (a `banner_timeout` or `home_after` of None means never), leaving
the argument out is what takes the theme's: its default is `mycue.theme.DEFAULT`.

`font`, `mono_font` and `value_font` are None by default, which means the system font. The
`*_style` fields name an instance of a variable font. Sizes are the largest the text may be,
and text shrinks to fit its card.

## One tab's theme

A tab can draw in a theme of its own: a whole `Theme`, or a dict of fields changed from the
app's. The rest of the app, its banners and page dots keep the app's theme.

```python
with ui.tab("music", theme={"bg": "#1a1030", "panel": "#2a1848", "card_opacity": 0.7}):
    ...
```

A tab's theme can set its own `background`, and `margin` and `gap` change there too. Cards keep their text at fixed offsets, so a margin over
about 4 crowds the label onto the value.

## The tap mark

A small mark in a card's top-right corner says that tapping the card opens something. A
status dot moves just left of it. Cards without a mark don't react to taps.

```python
mc.Theme(tap_mark="star", tap_colour="#f5c542", tap_size=9)
mc.Theme(tap_mark="none")  # no marks


def heart(d, x, y, size, fill):  # your own: draw centred on x, y
    d.text((x, y), "♥", fill=fill, anchor="mm")


mc.Theme(tap_mark=heart)
```

Properties: `tones` (a dict from tone name to colour), `top` and `bottom` (the y range cards
fill).

Light preset colours: bg `#eceef2`, panel `#ffffff`, text `#14161b`, dim `#60646e`, faint
`#bec2ca`, accent `#146ed2`, good `#0e8c28`, warn `#c47800`, bad `#d23232`.

## The active theme

Drawing reads the active theme: `mycue.render.theme()`. An App makes its own theme active only
while it draws a frame or handles a gesture, so code in `draw` methods should call
`render.theme()`, not hold a theme of its own. Outside an App, `render.use(theme)` sets it and
`with render.using(theme):` sets it for a block.

`render.use` has no effect on an App: an App draws in its own theme, `Theme()` unless you
pass one, so give it as `App(theme=...)` or `Display(theme=...)`.

