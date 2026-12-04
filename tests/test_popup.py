from mycue.app import CLOSE, App, Page
from mycue.device import Gesture
from mycue.popup import Popup
from mycue.tabs import Tab
from mycue.theme import Theme

DOUBLE_TAP_S, IDLE_S = Theme().double_tap_for, Theme().popup_idle


class Card(Popup):
    def __init__(self, relevant=True):
        super().__init__()
        self.relevant = relevant

    def draw(self, img, d, now):
        pass

    def still_relevant(self):
        return self.relevant


class Opens(Page):
    def __init__(self, popup):
        self.popup = popup

    def draw(self, img, d, now):
        pass

    def tap(self, x, now=0.0):
        return self.popup


def test_double_tap_closes_and_arms_in_between():
    p = Card()
    assert p.tap(0, 10.0) is None and p.closing(10.0)
    assert not p.closing(10.0 + DOUBLE_TAP_S + 0.1)
    assert p.tap(0, 10.3) is CLOSE


def test_swipes_are_swallowed_and_disarm():
    p = Card()
    p.tap(0, 5.0)
    assert p.swipe("swipe_left", 5.1) is True
    assert not p.closing(5.2) and p.tap(0, 5.2) is None


def test_expires_when_idle_or_irrelevant():
    p = Card()
    p.opened(0.0)
    assert not p.expired(IDLE_S - 1)
    p.tap(0, 30.0)
    assert not p.expired(30.0 + IDLE_S - 1) and p.expired(30.0 + IDLE_S + 1)
    gone = Card(relevant=False)
    gone.opened(0.0)
    assert gone.expired(0.0)


def test_app_opens_times_and_closes_a_popup():
    t = [0.0]
    popup = Card()
    app = App([Opens(popup)], clock=lambda: t[0])
    app.handle(Gesture("tap", 10))
    assert app.current is popup and popup.touched == 0.0
    app.handle(Gesture("swipe_left", 10, -80))
    assert app.current is popup  # swallowed, not a page change
    t[0] = IDLE_S + 1
    app.frame()
    assert app.current is not popup


class Seen(Page):
    """A tab that records what reaches it."""

    def __init__(self, name, opens=None, shown=True):
        self.name, self.opens, self.shown = name, opens, shown
        self.taps, self.swipes, self.drawn = [], [], 0

    def visible(self):
        return self.shown

    def head(self, now):
        return self.name, "", "accent"

    def draw(self, img, d, now):
        self.drawn += 1

    def tap(self, x, now=0.0):
        self.taps.append(x)
        return self.opens

    def swipe(self, kind, now=0.0):
        self.swipes.append(kind)
        return True


def canvas():
    from mycue import render as r

    return r.canvas()


def test_popup_with_tabs_pages_between_them_and_skips_hidden_ones():
    a, hidden, b = Seen("a"), Seen("h", shown=False), Seen("b")
    p = Popup(a, hidden, b)
    assert p.tab is a
    p.swipe("swipe_left", 1.0)
    assert p.tab is b and a.swipes == []  # several tabs: the swipe pages
    p.swipe("swipe_left", 1.1)
    assert p.tab is b  # stops at the end
    p.swipe("swipe_right", 1.2)
    assert p.tab is a
    img, d = canvas()
    p.draw(img, d, 2.0)
    assert a.drawn == 1 and b.drawn == 0 and hidden.drawn == 0


def test_popup_with_one_tab_hands_it_the_swipe():
    log = Seen("log")
    p = Popup(log)
    assert p.swipe("swipe_left", 1.0) is True and log.swipes == ["swipe_left"]


def test_popup_taps_reach_the_tab_but_open_nothing():
    a = Seen("a", opens=Card())
    p = Popup(a)
    assert p.tap(300, 1.0) is None and a.taps == [300]  # no popups in popups
    assert p.closing(1.1)
    img, d = canvas()
    p.draw(img, d, 1.1)  # the tap again hint over the tab's header
    assert p.tap(300, 1.2) is CLOSE


def test_exits_are_chosen():
    p = Popup(Seen("a"), Seen("b"), exits={"swipe_back"})
    assert p.tap(0, 1.0) is None and not p.closing(1.1) and p.tap(0, 1.2) is None
    p.opened(0.0)
    assert not p.expired(10_000.0)  # no idle exit
    assert p.swipe("swipe_left", 2.0) and p.tab.name == "b"
    assert p.swipe("swipe_right", 2.1) and p.tab.name == "a"
    assert p.swipe("swipe_right", 2.2) is False  # back from the first tab: close


def test_idle_and_swipe_back_defaults_and_unknown_exits():
    import pytest

    p = Popup(Seen("a"), idle=5.0)
    p.opened(0.0)
    assert not p.expired(4.0) and p.expired(6.0)
    assert p.swipe("swipe_right", 1.0) is True  # swipe_back is off by default
    with pytest.raises(ValueError):
        Popup(exits={"shake"})


def test_one_tab_takes_the_swipe_before_swipe_back():
    log = Seen("log")  # consumes every swipe, as a scrolling log does
    assert Popup(log, exits={"swipe_back"}).swipe("swipe_right", 1.0) is True
    plain = Tab("plain")
    assert Popup(plain, exits={"swipe_back"}).swipe("swipe_right", 1.0) is False


def test_popup_relevance_from_its_function_or_its_popup_tabs():
    flag = [True]
    p = Popup(Seen("a"), relevant=lambda: flag[0])
    assert p.still_relevant()
    flag[0] = False
    assert not p.still_relevant()
    assert not Popup(Seen("a"), Card(relevant=False)).still_relevant()
    assert Popup(Seen("a"), Card()).still_relevant()


def test_popup_of_tabs_in_the_app():
    t = [0.0]
    inner = Card()
    a, b = Seen("a", opens=inner), Seen("b")
    popup = Popup(a, b)
    app = App([Opens(popup)], clock=lambda: t[0])
    app.handle(Gesture("tap", 10))
    app.handle(Gesture("swipe_left", 300, -80))
    assert app.current is popup and popup.tab is b
    app.handle(Gesture("swipe_right", 300, 80))
    t[0] = 5.0
    app.handle(Gesture("tap", 300))
    assert app.current is popup  # a's popup is not opened over this one
    back = Popup(Seen("x"), Seen("y"), exits={"swipe_back"})
    app = App([Opens(back)], clock=lambda: t[0])
    app.handle(Gesture("tap", 10))
    app.handle(Gesture("swipe_right", 300, 80))
    assert app.current is not back and app.index == 0  # closed, no page change
    app.frame()
    img, d = canvas()
    Popup().draw(img, d, 0.0)  # no tabs at all still draws


class Solid(Page):
    def __init__(self, rgb):
        self.rgb = rgb

    def draw(self, img, d, now):
        d.rectangle([0, 0, 639, 47], fill=self.rgb)


def lit(frame, x=300, y=24):
    i = (y * 640 + x) * 4
    return frame[i]


class RedOpens(Opens):
    def draw(self, img, d, now):
        d.rectangle([0, 0, 639, 47], fill=(100, 0, 0))


def test_fade_popup_fades_out_to_black_then_in_and_back():
    FADE_FRAMES = Theme().fade_frames

    t = [0.0]
    popup = Popup(Solid((200, 200, 200)), transition="fade")
    app = App([RedOpens(popup)], clock=lambda: t[0])
    first = app.frame()
    assert lit(first) == 100
    app.handle(Gesture("tap", 10))
    assert app.animating and not app.can_drag()
    seen = [lit(app.frame()) for _ in range(2 * FADE_FRAMES)]
    out, back_in = seen[:FADE_FRAMES], seen[FADE_FRAMES:-1]
    assert out == sorted(out, reverse=True) and out[-1] == 0  # down to black
    assert back_in == sorted(back_in) and 0 < back_in[-1] < 200  # up toward the popup
    assert lit(app.frame()) == 200 and not app.animating
    app.handle(Gesture("tap", 10))
    app.handle(Gesture("tap", 10))  # double tap: closes, fading too
    assert app.current is not popup and app.animating


def test_cut_popup_does_not_fade_and_unknown_transition_fails():
    import pytest

    app = App([Opens(Popup(Solid((1, 2, 3))))], clock=lambda: 0.0)
    app.frame()
    app.handle(Gesture("tap", 10))
    assert not app.animating
    with pytest.raises(ValueError):
        Popup(transition="spin")


def test_popup_expiring_fades_when_set():
    t = [0.0]
    popup = Popup(Solid((9, 9, 9)), transition="fade", idle=1.0)
    app = App([Opens(popup)], clock=lambda: t[0])
    app.frame()
    app.handle(Gesture("tap", 10))
    while app.animating:
        app.frame()
    t[0] = 5.0
    app.frame()
    assert app.current is not popup and app.animating


def test_home_tab_fades_back_after_its_timer():
    FADE_FRAMES = Theme().fade_frames

    t = [0.0]
    home = Tab("home", home_after=30.0)
    popup = Popup(Solid((5, 5, 5)), exits={"double_tap"})
    from mycue import render as rr
    from mycue.widgets import StatWidget

    other = Tab("other", [StatWidget(lambda: rr.Tile("A", "1"), tap=lambda: popup)])
    app = App(clock=lambda: t[0]).add_tab(home).add_tab(other)
    assert app.home() == 0
    app.frame()
    app.handle(Gesture("swipe_left", 300, -80))
    while app.animating:
        app.frame()
    app.handle(Gesture("tap", 300))
    assert app.current is popup
    t[0] = 29.0
    app.frame(drag=None)
    assert app.current is popup  # not yet
    t[0] = 40.0
    app.frame(drag=-10)  # a finger on the strip counts as touching
    t[0] = 69.0
    app.frame()
    assert app.current is popup
    t[0] = 71.0
    app.frame()
    assert app.current is home and not app.stack and app.animating
    for _ in range(2 * FADE_FRAMES):
        app.frame()
    assert not app.animating
    t[0] = 500.0
    app.frame()
    assert not app.animating  # already home: nothing to do


def test_no_home_tab_means_no_return():
    t = [0.0]
    app = App(clock=lambda: t[0]).add_tab(Tab("a")).add_tab(Tab("b"))
    assert app.home() is None
    app.handle(Gesture("swipe_left", 300, -80))
    t[0] = 10_000.0
    app.frame()
    assert app.index == 1


def test_popup_defaults_come_from_the_theme_and_items_override_them():
    from mycue import render as r
    from mycue.app import CLOSE

    t = Theme(popup_idle=5.0, popup_exits=("double_tap", "idle", "swipe_back"),
              popup_transition="fade", popup_confirm=False)  # fmt: skip
    p = Popup(Page())
    with r.using(t):
        assert p.idle == 5.0 and "swipe_back" in p.exits and p.transition == "fade"
        assert p.tap(0, now=1.0) is CLOSE  # confirm off: one tap closes
        mine = Popup(Page(), idle=9.0, transition="cut", confirm=True, exits={"double_tap"})
        assert mine.idle == 9.0 and mine.transition == "cut" and mine.exits == {"double_tap"}
        assert mine.tap(0, now=1.0) is None and mine.tap(0, now=1.1) is CLOSE


def test_log_defaults_come_from_the_theme():
    from mycue import render as r
    from mycue.display import Log

    rows = [f"row {i}" for i in range(9)]
    with r.using(Theme(log_scroll_every=1.0, log_hold=2.0, log_empty="all clear")):
        log = Log("l", lambda: rows)
        assert log.offset(0.0, 9) == 0 and log.offset(1.5, 9) == 1
        own = Log("l", lambda: rows, scroll_every=10.0)
        assert own.offset(0.0, 9) == 0 and own.offset(5.0, 9) == 0
        img, d = r.canvas()
        Log("e", list).draw(img, d, 0.0)  # the theme's empty text, drawn without error


def test_theme_rejects_bad_popup_defaults():
    import pytest

    with pytest.raises(ValueError):
        Theme(popup_exits=("wave",))
    with pytest.raises(ValueError):
        Theme(popup_transition="wipe")
