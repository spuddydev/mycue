import logging

from PIL import Image

import mycue as mc
from mycue import App, Page, Popup, Tab, Theme, Widget
from mycue.device import Gesture
from mycue.faults import Faults, describe


def frame(app):
    return Image.frombytes("RGBA", (640, 48), app.frame())


class Broken(Widget):
    def __init__(self, fail_draw=True, fail_visible=False):
        self.fail_draw, self.fail_visible, self.taps = fail_draw, fail_visible, 0

    def visible(self):
        if self.fail_visible:
            raise KeyError("gone")
        return True

    def draw(self, d, left, right, now):
        if self.fail_draw:
            d.rectangle([left, 0, right, 47], fill=(0, 255, 0))  # half drawn, then
            raise ValueError("bad data\nsecond line")
        mc.render.card(d, left, right)

    def tap(self, x, now=0.0):
        self.taps += 1
        return Popup(Tab("p", []))


def tap_at(x):
    return Gesture("tap", x, 0)


def test_describe_is_one_line():
    assert describe(ValueError("a\nb")) == "ValueError: a"
    assert describe(KeyError()) == "KeyError"


def test_faults_log_once_until_recovered(caplog):
    f = Faults()
    with caplog.at_level(logging.INFO, logger="mycue.faults"):
        for _ in range(3):
            f.fail(("k",), "thing", ValueError("x"))
        f.ok(("k",), "thing")
        f.fail(("k",), "thing", ValueError("x"))
    errors = [rec for rec in caplog.records if rec.levelno == logging.ERROR]
    assert len(errors) == 2
    assert any("works again" in rec.getMessage() for rec in caplog.records)


def test_a_broken_widget_shows_an_error_and_the_rest_draws():
    ok = mc.MessageWidget(lambda: "fine")
    bad = Broken()
    app = App(theme=Theme())
    app.add_tab(Tab("a", [ok, bad]))
    img = frame(app)  # does not raise
    t = app.theme
    tab = app.pages[0]
    (_, (l0, r0)), (_, (l1, r1)) = tab._boxes
    assert img.getpixel(((l1 + r1) // 2, 24))[:3] != (0, 255, 0)  # half-drawn card undone
    tint = mc.render.mix(t.panel, t.bad, 0.18)
    assert img.getpixel((l1 + 3, 24))[:3] == tint
    assert img.getpixel((l0 + 3, 24))[:3] == t.panel


def test_a_broken_widget_ignores_taps():
    bad = Broken()
    app = App(theme=Theme())
    app.add_tab(Tab("a", [bad]))
    app.frame()
    app.handle(tap_at(300))
    assert bad.taps == 0 and not app.stack
    bad.fail_draw = False  # it recovers
    app.frame()
    app.handle(tap_at(300))
    assert bad.taps == 1 and app.stack


def test_a_widget_whose_visible_raises_shows_an_error():
    bad = Broken(fail_draw=False, fail_visible=True)
    app = App(theme=Theme())
    app.add_tab(Tab("a", [bad]))
    img = frame(app)
    left = app.pages[0]._boxes[0][1][0]
    assert img.getpixel((left + 3, 24))[:3] == mc.render.mix(Theme().panel, Theme().bad, 0.18)


def test_a_tap_that_raises_opens_nothing():
    class BadTap(mc.MessageWidget):
        def tap(self, x, now=0.0):
            raise RuntimeError("no")

    app = App(theme=Theme())
    app.add_tab(Tab("a", [BadTap(lambda: "x")]))
    app.frame()
    app.handle(tap_at(300))
    assert not app.stack


def test_broken_header_and_message():
    def head(now):
        raise ValueError("h")

    def message():
        raise ValueError("m")

    app = App(theme=Theme())
    app.add_tab(Tab("a", [mc.MessageWidget(lambda: "x")], head=head, message=message))
    frame(app)
    assert app.pages[0]._boxes == []


def test_a_broken_page_shows_an_error_and_others_still_work():
    class BadPage(Page):
        name = "bad"

        def draw(self, img, d, now):
            raise RuntimeError("page")

        def visible(self):
            raise RuntimeError("vis")

    app = App(theme=Theme())
    app.add_tab(BadPage())
    app.add_tab(Tab("ok", [mc.MessageWidget(lambda: "x")]))
    assert len(app.pages) == 2  # a visible() that raises keeps the page, to show its error
    frame(app)
    app.handle(Gesture("swipe_left", 0, -200))
    for _ in range(10):
        app.frame()
    assert app.current.name == "ok"


def test_a_popup_whose_expiry_raises_closes():
    class BadPopup(Popup):
        def expired(self, now):
            raise RuntimeError("e")

    app = App(theme=Theme())
    app.add_tab(Tab("a", []))
    app.stack.append(BadPopup(Tab("p", [])))
    app.frame()
    assert not app.stack


def test_error_tone_and_detail_on_theme_and_card():
    bad = Broken()
    bad.error_tone = "warn"
    app = App(theme=Theme(error_detail=False))
    app.add_tab(Tab("a", [bad]))
    img = frame(app)
    left = app.pages[0]._boxes[0][1][0]
    assert img.getpixel((left + 3, 24))[:3] == mc.render.mix(Theme().panel, Theme().warn, 0.18)


def test_a_card_that_cannot_be_made_becomes_an_error_card():
    ui = mc.Display(theme=Theme())
    with ui.tab("a"):
        ui.stat("CPU", 1)
        w = ui.picture("/no/such/file.gif", size=80)
        ui.canvas(lambda c, now: None, scale=0)
        ui.text("after")  # the script carries on
    tab = ui.app.pages[0]
    kinds = [type(x).__name__ for x in tab.widgets]
    assert kinds == ["StatWidget", "ErrorWidget", "ErrorWidget", "MessageWidget"]
    assert isinstance(w, mc.ErrorWidget) and w.size == 80
    assert "FileNotFoundError" in w.text
    frame(ui.app)


def test_a_card_outside_a_tab_still_raises():
    import pytest

    ui = mc.Display(theme=Theme())
    with pytest.raises(RuntimeError):
        ui.picture("/no/such/file.gif")


def test_a_bad_tab_or_slide_becomes_an_error():
    ui = mc.Display(theme=Theme())
    with ui.tab("t", theme={"nope": 1}):
        ui.text("still added")
    s = ui.slide("/no/such/file.gif", "art")
    tab = ui.app.pages[0]
    assert type(tab.widgets[0]).__name__ == "ErrorWidget"
    assert type(tab.widgets[1]).__name__ == "MessageWidget"
    assert isinstance(s, mc.ErrorPage) and ui.app.pages[1] is s
    frame(ui.app)


def test_an_error_card_draws_its_own_message():
    w = mc.ErrorWidget("FileNotFoundError: x")
    app = App(theme=Theme())
    app.add_tab(Tab("a", [w]))
    frame(app)
    from mycue.faults import faults

    assert faults.broken((id(w), "draw")) is None  # drew cleanly, not as a fault


def stat_frame(theme, **kw):
    ui = mc.Display(theme=theme)
    with ui.tab("a"):
        w = ui.stat("X", lambda: 1 / 0, **kw)
    img = frame(ui.app)
    left = ui.app.pages[0]._boxes[0][1][0]
    return w, img.getpixel((left + 3, 24))[:3]


def test_a_raising_stat_shows_dashes_by_default_and_logs_once(caplog):
    with caplog.at_level(logging.ERROR, logger="mycue.faults"):
        w, px = stat_frame(Theme())
    assert px == Theme().panel  # a plain card, not the red one
    assert w.tappable is False
    assert len([rec for rec in caplog.records if "ZeroDivisionError" in rec.getMessage()]) == 1


def test_a_raising_stat_can_show_the_error_card():
    tint = mc.render.mix(Theme().panel, Theme().bad, 0.18)
    assert stat_frame(Theme(stat_error="card"))[1] == tint
    assert stat_frame(Theme(), error="card")[1] == tint
    assert stat_frame(Theme(stat_error="card"), error="dash")[1] == Theme().panel


def test_stat_error_is_checked():
    import pytest

    with pytest.raises(ValueError):
        Theme(stat_error="red")
    with pytest.raises(ValueError):
        mc.StatWidget(lambda: None, error="red")
