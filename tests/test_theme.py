import pytest

from mycue import render as r
from mycue.app import App, Banner
from mycue.tabs import Tab
from mycue.theme import Theme, colour
from mycue.widgets import StatWidget


def test_colour_parses_hex_and_tuples():
    assert colour("#ff8800") == (255, 136, 0)
    assert colour("0f0") == (0, 255, 0)
    assert colour((1, 2, 3, 255)) == (1, 2, 3)
    for bad in ("#12345", (1, 2), (0, 0, 300)):
        with pytest.raises(ValueError):
            colour(bad)


def test_theme_normalises_and_replaces():
    t = Theme(accent="#ff8800", font="~/x.ttf")
    assert t.accent == (255, 136, 0) and not t.font.startswith("~")
    u = t.replace(gap=6)
    assert u.gap == 6 and u.accent == t.accent and t.gap == 4
    assert Theme.light().bg != Theme.dark().bg
    assert Theme.light(accent="#000").accent == (0, 0, 0)
    assert t.tones["accent"] == t.accent


def test_theme_rejects_bad_settings():
    with pytest.raises(ValueError):
        Theme(meter_warn=0.95, meter_bad=0.9)
    with pytest.raises(ValueError):
        Theme(fade_frames=0)


def test_using_restores_the_theme():
    before = r.theme()
    with r.using(Theme(gap=9)):
        assert r.theme().gap == 9
    assert r.theme() is before


def test_app_draws_in_its_theme():
    frame = App([Tab("a")], theme=Theme(bg="#102030")).frame()
    assert frame[:3] == bytes([0x10, 0x20, 0x30])
    assert App([Tab("a")]).frame()[:3] == bytes([0, 0, 0])


def test_missing_font_falls_back():
    with r.using(Theme(font="/no/such/font.ttf")):
        assert r.font(12) is not None and r.value_font(20) is not None


def test_units_follow_the_theme():
    assert r.split_unit("95%") == ("95", "%")
    assert r.split_unit("12 ms") == ("12", "ms")
    assert r.split_unit("ms") == ("ms", "")
    with r.using(Theme(units=("rpm",))):
        assert r.split_unit("900rpm") == ("900", "rpm") and r.split_unit("5%") == ("5%", "")


def test_meter_thresholds_follow_the_theme():
    assert r.level_tone(0.8) == "warn"
    with r.using(Theme(meter_warn=0.85, meter_bad=0.95)):
        assert r.level_tone(0.8) == "good" and r.level_tone(0.96) == "bad"


def test_no_header_lays_cards_from_the_margin():
    w = StatWidget(lambda: r.Tile("A", "1"))
    tab = Tab("a", [w])
    App([tab], theme=Theme(title_width=0)).frame()
    assert tab._boxes[0][1][0] == Theme().margin


def test_banner_timeout_none_keeps_it_up():
    t = [0.0]
    b = Banner("k", "HALT")
    app = App([Tab("a")], banner=lambda: b, clock=lambda: t[0], banner_timeout=None)
    assert app.active_banner() is b
    t[0] = 10_000
    assert app.active_banner() is b


def mark_pixel(theme, tab):
    """The colour at the tap mark's centre on a 3-card tab: the first card's corner."""
    with r.using(theme):
        img, d = r.canvas()
        tab.draw(img, d, 0.0)
        right = tab._boxes[0][1][1] if tab._boxes else theme.title_width - theme.gap
        x = right - 4 - (theme.tap_size + 1) // 2
        y = theme.top + max(9, 4 + (theme.tap_size + 1) // 2)
        return img.getpixel((x, y))[:3]


def stat_tab(tap):
    return Tab("t", [StatWidget(lambda: r.Tile("A", "1"), tap=tap) for _ in range(3)])


def test_tappable_cards_get_the_tap_mark_in_the_themes_shape_and_colour():
    t = Theme()
    assert mark_pixel(t, stat_tab(lambda: None)) == t.accent
    assert mark_pixel(t, stat_tab(None)) == t.panel  # not tappable: no mark
    for kind in ("dot", "square", "diamond", "star", "finger"):
        gold = t.replace(tap_mark=kind, tap_colour="#f5c542")
        assert mark_pixel(gold, stat_tab(lambda: None)) == (245, 197, 66), kind
    assert mark_pixel(t.replace(tap_mark="none"), stat_tab(lambda: None)) == t.panel


def test_a_whole_tab_tap_marks_the_header_and_a_custom_mark_is_called():
    t = Theme()
    assert mark_pixel(t, Tab("t", tap=lambda: None)) == t.accent
    assert mark_pixel(t, Tab("t", tap=lambda: None, tap_when=lambda: False)) == t.panel
    calls = []
    custom = t.replace(tap_mark=lambda d, x, y, size, fill: calls.append((size, fill)))
    mark_pixel(custom, stat_tab(lambda: None))
    assert calls and calls[0] == (7, t.accent)


def test_tap_mark_validation():
    with pytest.raises(ValueError):
        Theme(tap_mark="heart")
    with pytest.raises(ValueError):
        Theme(tap_size=2)
    assert Theme(tap_colour="#fff").tap_colour == (255, 255, 255)


def test_default_tap_dot_matches_a_status_dot_pixel_for_pixel():
    # deskhelper drew it as status_dot(d, right - 8, top + 9, "accent"): 7 px across
    t = Theme()
    with r.using(t):
        a, da = r.canvas()
        r.tap_mark(da, 300)
        b, db = r.canvas()
        r.status_dot(db, 300 - 8, t.top + 9, "accent")
    assert a.tobytes() == b.tobytes()


@pytest.mark.parametrize("size", [5, 7, 9, 11])
def test_every_stock_tap_mark_fills_the_same_box(size):
    from PIL import Image, ImageDraw

    for kind in ("dot", "ring", "square", "diamond", "star", "finger"):
        im = Image.new("L", (40, 40))
        r.mark_shape(ImageDraw.Draw(im), kind, 20, 20, size, 255)
        left, top, right, bottom = im.getbbox()
        if kind == "star":  # a pixel bigger on purpose: a star reads smaller than a dot
            assert right - left == size + 2 and bottom - top <= size + 2
            continue
        assert abs((right - left) - size) <= 1, kind
        assert abs((bottom - top) - size) <= 1, kind
        assert left >= 20 - size // 2 and top >= 20 - size // 2, kind
        assert right <= 20 + size // 2 + 1 and bottom <= 20 + size // 2 + 1, kind


def test_a_card_whose_tap_when_is_false_has_no_mark():
    t = Theme()
    tab = Tab("t", [StatWidget(lambda: r.Tile("A", "1"), tap=lambda: None, tap_when=lambda: False)])
    assert mark_pixel(t, tab) == t.panel


@pytest.mark.parametrize("size", [5, 7, 9, 11])
def test_the_star_is_symmetric(size):
    from PIL import Image, ImageDraw

    im = Image.new("L", (41, 41))
    r.mark_shape(ImageDraw.Draw(im), "star", 20, 20, size, 255)
    for y in range(41):
        row = [im.getpixel((x, y)) for x in range(41)]
        assert row == row[::-1], y
    assert im.getpixel((20, 20)) == 255
