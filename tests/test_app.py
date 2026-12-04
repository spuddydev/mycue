from mycue import render as r
from mycue.app import CLOSE, App, Banner, ClockPage, Page
from mycue.device import FRAME_BYTES, Gesture
from mycue.theme import Theme

BANNER_S = Theme().alert_timeout


class Named(Page):
    def __init__(self, name, opens=None):
        self.name, self.opens, self.taps = name, opens, []

    def draw(self, img, d, now):
        r.title(d, self.name)

    def tap(self, x, now=0.0):
        self.taps.append(x)
        return self.opens


def g(kind, x=10):
    return Gesture(kind, x)


def test_swipes_cycle_pages():
    app = App([Named("a"), Named("b"), Named("c")])
    app.handle(g("swipe_left"))
    assert app.current.name == "b"
    app.handle(g("swipe_right"))
    app.handle(g("swipe_right"))
    assert app.current.name == "c"
    app.handle(g("jitter"))
    assert app.current.name == "c"


def test_tap_opens_popup_and_swipe_closes_it():
    log = Named("log")
    a = Named("a", opens=log)
    app = App([a, Named("b")])
    app.handle(g("tap", 300))
    assert a.taps == [300] and app.current is log
    app.handle(g("tap", 5))
    assert log.taps == [5] and app.current is log
    app.handle(g("swipe_left"))
    assert app.current is a


def test_banner_takes_over_until_tapped_and_returns_on_new_key():
    state = {"b": Banner("hold:1", "HOLD")}
    a = Named("a")
    app = App([a], banner=lambda: state["b"])
    assert app.active_banner().key == "hold:1"
    app.handle(g("swipe_left"))
    app.handle(g("tap"))
    assert app.active_banner().armed  # the first tap arms it: "tap again to hide"
    app.handle(g("tap"))
    assert a.taps == [] and app.active_banner() is None
    state["b"] = Banner("hold:2", "HOLD again")
    assert app.active_banner().key == "hold:2"
    state["b"] = None
    assert app.active_banner() is None
    state["b"] = Banner("hold:1", "HOLD")
    assert app.active_banner() is not None  # cleared, so the same alert can return


def test_frames_are_full_size():
    app = App([ClockPage(), Named("x")], banner=lambda: None, clock=lambda: 0)
    assert len(app.frame()) == FRAME_BYTES
    app = App([ClockPage()], banner=lambda: Banner("k", "HOLD", "reason"))
    assert len(app.frame()) == FRAME_BYTES


def test_tiles_and_helpers_draw():
    img, d = r.canvas()
    r.tiles(d, [r.Tile("CPU", "12%", 0.12), r.Tile("RAM", "95%", 0.95), r.Tile("x", "a" * 40)])
    r.dots(d, 4, 1)
    assert r.level_tone(0.95) == "bad" and r.level_tone(0.8) == "warn"
    assert r.level_tone(0.1) == "good" and r.level_tone(None) == "dim"
    assert r.pct(None) == "--" and r.pct(0.426) == "43%"
    assert r.fit(d, "a" * 200, 20, 50) < 20


def test_tap_close_pops_popup():
    log = Named("log", opens=CLOSE)
    app = App([Named("a", opens=log)])
    app.handle(g("tap"))
    assert app.current is log
    app.handle(g("tap"))
    assert app.current.name == "a"
    app.handle(g("tap"))
    app.handle(g("tap"))  # closes it again
    assert app.stack == []


class Solid(Page):
    def __init__(self, name, colour):
        self.name, self.colour = name, colour

    def draw(self, img, d, now):
        d.rectangle([0, 0, r.WIDTH - 1, r.HEIGHT - 1], fill=self.colour)


def px(frame, x, y=24):
    i = (y * r.WIDTH + x) * 4
    return tuple(frame[i : i + 3])


def test_drag_shows_next_page_sliding_in():
    red, blue, green = (200, 0, 0), (0, 0, 200), (0, 200, 0)
    app = App([Solid("a", red), Solid("b", blue), Solid("c", green)], clock=lambda: 0)
    f = app.frame(drag=-200)  # finger moving left: the next page comes in from the right
    assert px(f, 100) == red and px(f, 600) == blue
    f = app.frame(drag=200)  # moving right: the previous page comes in from the left
    assert px(f, 100) == green and px(f, 600) == red
    assert px(app.frame(drag=None), 600) == red


def test_no_drag_over_popup_or_banner():
    red = (200, 0, 0)
    app = App([Solid("a", red), Solid("b", (0, 0, 200))], banner=lambda: Banner("k", "HOLD"))
    assert not app.can_drag()
    app = App([Solid("a", red), Solid("b", (0, 0, 200))])
    app.stack.append(Solid("log", (9, 9, 9)))
    assert px(app.frame(drag=-300), 600) == (9, 9, 9)


def test_released_swipe_shows_every_slide_frame():
    red, blue = (200, 0, 0), (0, 0, 200)
    app = App([Solid("a", red), Solid("b", blue)], clock=lambda: 0)
    app.handle(Gesture("swipe_left", 400, -100))
    assert app.index == 1 and app.animating
    lefts = []
    for _ in range(Theme().slide_frames - 1):
        f = app.frame()
        lefts.append(px(f, 5))
        assert px(f, 635) == blue
    assert lefts[0] == red  # the old page is still leaving on the first frame
    assert app.animating
    assert px(app.frame(), 5) == blue and not app.animating


def test_clip_shrinks_then_ellipsises():
    img, d = r.canvas()
    assert r.clip(d, "CPU", 11, 80) == ("CPU", 11)
    text, size = r.clip(d, "a very long label that cannot possibly fit", 11, 60)
    assert size == 9 and text.endswith("…") and d.textlength(text, font=r.font(9)) <= 60


def test_banner_hides_itself_after_a_while():
    t = [0.0]
    b = Banner("halt:csy", "HALTED")
    app = App([Named("a")], banner=lambda: b, clock=lambda: t[0])
    assert app.active_banner() is b
    t[0] = BANNER_S - 1
    assert app.active_banner() is b
    t[0] = BANNER_S + 1
    assert app.active_banner() is None
    b = Banner("halt:csz", "HALTED")  # something new shows again
    assert app.active_banner() is b


def test_page_list_can_change_and_keeps_your_place():
    a, src, detail, offline, z = (Named(n) for n in ("a", "src", "detail", "offline", "z"))
    up = [True]
    app = App(lambda: [a, src, detail, z] if up[0] else [a, offline, z])
    app.index = 3  # on z
    up[0] = False
    app.frame()
    assert app.current is z and app.index == 2
    up[0] = True
    app.sync()
    assert app.current is z
    app.index = 2  # on detail, which goes away: stay at that position
    up[0] = False
    app.sync()
    assert app.current is z and app.index == 2
    app.index = 1
    up[0] = True
    app.handle(g("swipe_left"))
    assert app.current is detail  # offline was at 1, became src at 1, then swiped to detail


def test_banner_confirm_off_hides_on_one_tap_and_the_theme_sets_the_default():
    from mycue.theme import Theme

    b = Banner("k", "HOLD", confirm=False)
    app = App([Named("a")], banner=lambda: b)
    app.handle(g("tap"))
    assert app.active_banner() is None
    b2 = Banner("k2", "HOLD")
    app = App([Named("a")], banner=lambda: b2, theme=Theme(alert_confirm=False))
    app.handle(g("tap"))
    assert app.active_banner() is None
    b3 = Banner("k3", "HOLD", confirm=True)  # the item wins over the theme
    app = App([Named("a")], banner=lambda: b3, theme=Theme(alert_confirm=False))
    app.handle(g("tap"))
    assert app.active_banner() is b3 and b3.hint() == "TAP AGAIN TO HIDE"


def test_an_armed_banner_disarms_after_confirm_for():
    t = [0.0]
    b = Banner("k", "HOLD")
    app = App([Named("a")], banner=lambda: b, clock=lambda: t[0])
    app.handle(g("tap"))
    t[0] = 5.0
    assert not app.active_banner().armed
    app.handle(g("tap"))  # arms again rather than hiding
    assert app.active_banner() is b


def test_dismiss_hides_a_banner_while_true_and_it_stays_hidden_for_that_key():
    gone = [False]
    b = Banner("k", "HOLD", dismiss=lambda: gone[0])
    app = App([Named("a")], banner=lambda: b)
    assert app.active_banner() is b
    gone[0] = True
    assert app.active_banner() is None
    gone[0] = False
    assert app.active_banner() is None  # hidden as if tapped, until a new key


def test_app_defaults_come_from_the_theme_and_items_override_them():
    import mycue as mc
    from mycue import render as r
    from mycue.widgets import ButtonWidget, ClockWidget

    t = Theme(alert_timeout=5.0, alert_tone="warn", home_after=7.0, button_text="go",
              clock_format="%H.%M", text_tone="good")  # fmt: skip
    ui = mc.Display(theme=t)
    assert ui.app.banner_timeout == 5.0
    assert mc.Display(theme=t, banner_timeout=None).app.banner_timeout is None
    with ui.tab("home", home=True) as home:
        txt = ui.text("hi")
    with ui.tab("other", home=True, home_after=3.0) as other:
        pass
    assert home.home_after == 7.0 and other.home_after == 3.0
    with mc.Display(theme=t, home_after=None).tab("h", home=True) as never:
        pass
    assert never.home_after is None  # None still means never
    with r.using(t):
        assert Banner("k", "x").tone == "warn" and Banner("k", "x", tone="bad").tone == "bad"
        img, d = r.canvas()
        ButtonWidget("B", lambda: None).draw(d, 0, 200, 0.0)
        ClockWidget().draw(d, 0, 200, 0.0)
        txt.draw(d, 0, 200, 0.0)


def _settle(app):
    app.frame()
    while app.animating:
        app.frame()


def test_a_tab_alert_shows_only_on_its_tab_and_marks_its_dot_elsewhere():
    from mycue.tabs import Tab

    on = [False]
    a, b = Tab("a"), Tab("b")
    b.add_alert(lambda: Banner("hot", "Too hot") if on[0] else None)
    app = App().add_tab(a).add_tab(b)
    on[0] = True
    _settle(app)
    assert app.active_banner() is None and app._marks == {1: "bad"}  # waiting on b
    app.handle(g("swipe_left"))
    _settle(app)
    assert app.current is b and app.active_banner().key == "hot"
    app.handle(g("swipe_right"))  # a tab's banner can be swiped away from
    _settle(app)
    assert app.current is a and app.active_banner() is None


def test_app_wide_alerts_win_over_a_tab_alert():
    from mycue.tabs import Tab

    t = Tab("t")
    t.add_alert(lambda: Banner("tab", "Tab"))
    app = App(banner=lambda: Banner("app", "App")).add_tab(t)
    assert app.active_banner().key == "app"
    app.handle(g("swipe_left"))  # an app banner holds the screen: no swipe
    assert app.current is t


def test_a_tab_alert_with_switch_jumps_to_its_tab_once():
    from mycue.tabs import Tab

    on = [False]
    a, b = Tab("a"), Tab("b")
    b.add_alert(lambda: Banner("hot", "Too hot", confirm=False, switch=True) if on[0] else None)
    app = App().add_tab(a).add_tab(b)
    _settle(app)
    on[0] = True
    _settle(app)
    assert app.current is b and app.active_banner().key == "hot"
    app.handle(g("tap"))  # hidden
    app.handle(g("swipe_right"))
    _settle(app)
    _settle(app)
    assert app.current is a  # no jump back for the same key


def test_ui_alert_tab_true_goes_on_the_tab():
    import pytest

    import mycue as mc

    ui = mc.Display()
    with ui.tab("t") as t:
        ui.alert("Hot", when=lambda: True, tab=True, switch=True)
    assert len(t.alerts) == 1 and ui.app.alerts == []
    assert t.alerts[0]().switch
    with pytest.raises(RuntimeError):
        ui.alert("x", when=lambda: True, tab=True)
