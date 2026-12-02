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
