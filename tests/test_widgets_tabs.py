import pytest

from mycue import render as r
from mycue.app import Page
from mycue.poll import Poller
from mycue.tabs import Tab
from mycue.widgets import ClockWidget, MessageWidget, StatWidget, Widget


def test_slots_equal_fixed_and_weighted():
    eq = r.slots(66, 637, [1.0, 1.0, 1.0])
    assert eq[0][0] == 66 and eq[-1][1] == 637
    gaps = [b[0] - a[1] for a, b in zip(eq, eq[1:], strict=False)]
    assert all(
        g in (r.theme().gap, r.theme().gap + 1) for g in gaps
    )  # rounding moves a gap by a pixel at most
    mixed = r.slots(66, 637, [92, 1.0, 2.0])
    assert mixed[0] == (66, 66 + 92 - r.theme().gap)
    w1 = mixed[1][1] - mixed[1][0]
    w2 = mixed[2][1] - mixed[2][0]
    assert abs((w2 + r.theme().gap) - 2 * (w1 + r.theme().gap)) <= 1 and mixed[2][1] == 637


class Spy(Widget):
    def __init__(self, name, opens=None, size=1.0, shown=True):
        self.name, self.opens, self.size, self.shown = name, opens, size, shown
        self.boxes = []

    def visible(self):
        return self.shown

    def draw(self, d, left, right, now):
        self.boxes.append((left, right))

    @property
    def tappable(self):
        return self.opens is not None

    def tap(self, x, now=0.0):
        return self.opens


def draw(tab, now=0.0):
    img, d = r.canvas()
    tab.draw(img, d, now)


def test_tab_lays_out_visible_widgets_and_routes_taps():
    popup = Page()
    a, hidden, b = Spy("a", opens=popup), Spy("h", shown=False), Spy("b")
    tab = Tab("t", [a, hidden, b])
    draw(tab)
    assert hidden.boxes == [] and a.boxes and b.boxes
    assert tab.tap(a.boxes[0][0] + 5) is popup
    assert tab.tap(b.boxes[0][0] + 5) is None  # a is tappable, so b's card does nothing
    assert tab.tap(10) is None  # nor does the header
    plain = Tab("p", [Spy("x"), Spy("y")])
    draw(plain)
    assert plain.tap(10) is None and plain.tap(300) is None  # no tappable cards


def test_tab_message_replaces_widgets_and_visible_and_add():
    w = Spy("w")
    msg = [("no data", "warn")]
    tab = Tab("t", visible=lambda: False, message=lambda: msg[0]).add(w)
    assert not tab.visible() and tab.widgets == [w]
    draw(tab)
    assert w.boxes == [] and tab.tap(300) is None
    msg[0] = None
    draw(tab)
    assert w.boxes


def test_tab_head():
    assert Tab("nas", sub="x").head(0) == ("nas", "x", "accent")
    t = Tab("ci", head=lambda now: ("ci", "offline", "warn"))
    assert t.head(0) == ("ci", "offline", "warn")


def test_stat_widget_reads_dims_hides_and_taps():
    stale = Poller("x", lambda: None, 10, clock=lambda: 0.0)
    w = StatWidget(lambda: r.Tile("CPU", "5%", 0.05), source=stale, visible=lambda: False,
                   tap=lambda: "opened")  # fmt: skip
    assert not w.visible() and w.tap(0) == "opened"
    img, d = r.canvas()
    w.draw(d, 70, 160, 0)
    assert StatWidget(lambda: r.Tile("A", "1")).visible()


def test_clock_and_message_widgets_draw():
    img, d = r.canvas()
    ClockWidget().draw(d, 66, 154, 0)
    MessageWidget(lambda: "source is not connected").draw(d, 66, 637, 0)


def test_issues_widget_with_no_issues_draws():
    from mycue.issues import Issues, issues_widget

    w = issues_widget(Issues())
    assert w.read() == r.Tile("ISSUES", "none", tone="good")
    img, d = r.canvas()
    w.draw(d, 70, 160, 0)


def test_taps_go_to_the_nearest_card():
    a, b = Spy("a", opens="A"), Spy("b", opens="B")
    tab = Tab("t", [a, b])
    draw(tab)
    ar, (bl, br) = a.boxes[0][1], b.boxes[0]
    assert tab.hit(ar + 1) is a and tab.hit(bl - 1) is b  # in the gap: the nearer card
    assert tab.hit(br + 5) is b and tab.hit(r.content_left() - 1) is a  # past the edges
    assert tab.hit(10) is None  # the header
    assert tab.tap(ar - 1) == "A" and tab.tap(bl + 1) == "B"


def test_a_widget_is_tappable_when_it_overrides_tap():
    class Plain(Widget):
        def draw(self, d, left, right, now):
            pass

    class Opens(Plain):
        def tap(self, x, now=0.0):
            return "page"

    assert not Plain().tappable and Opens().tappable
    assert not StatWidget(lambda: r.Tile("A", "1")).tappable
    assert StatWidget(lambda: r.Tile("A", "1"), tap=lambda: "page").tappable


def test_a_card_greys_when_a_source_it_reads_goes_stale():
    from mycue.poll import tracking

    t = [1000.0]
    fresh = Poller("a", lambda: 1, 10, clock=lambda: t[0])
    other = Poller("b", lambda: 2, 1000, clock=lambda: t[0])
    fresh.poll_once()
    other.poll_once()
    seen = []

    def tile_spy(d, left, right, tile, dim=False, tappable=False):
        seen.append(dim)

    w = StatWidget(lambda: r.Tile("A", str(fresh.value + other.value)))
    orig, r.tile = r.tile, tile_spy
    try:
        img, d = r.canvas()
        w.draw(d, 0, 100, 0)
        t[0] += 100  # a is three intervals and ten seconds quiet, b is not
        w.draw(d, 0, 100, 0)
    finally:
        r.tile = orig
    assert seen == [False, True]
    with tracking() as outer:
        with tracking() as inner:
            _ = other.value
        assert inner == {other}
    assert outer == {other}  # nested blocks report up


def test_issues_count_stays_current_when_its_sources_go_stale():
    from mycue.issues import Issues, issues_widget

    t = [1000.0]
    src = Poller("pm", lambda: {"up": False}, 10, clock=lambda: t[0])
    src.poll_once()
    issues = Issues()
    issues.add("pm", lambda: ["pm offline"], when=lambda: not src.value["up"])
    w = issues_widget(issues)
    seen = []
    orig, r.tile = r.tile, lambda d, left, right, tile, dim=False, tappable=False: seen.append(dim)
    try:
        t[0] += 100  # pm is stale
        w.draw(r.canvas()[1], 0, 100, 0)
    finally:
        r.tile = orig
    assert seen == [False]


def test_tap_when_makes_a_card_tappable_only_while_true():
    popup, live = Page(), [False]
    w = StatWidget(lambda: r.Tile("A", "1"), tap=lambda: popup, tap_when=lambda: live[0])
    other = Spy("b", opens=Page())
    tab = Tab("t", [w, other])
    draw(tab)
    assert not w.tappable and w.tap(0) is None
    assert tab.tap(tab._boxes[0][1][0] + 5) is None
    live[0] = True
    assert w.tappable and tab.tap(tab._boxes[0][1][0] + 5) is popup


def test_issues_widget_is_tappable_only_with_issues():
    from mycue.issues import Issues, issues_widget

    found: list[str] = []
    w = issues_widget(Issues().add("nas", lambda: found))
    assert not w.tappable and w.tap(0) is None
    found.append("disk full")
    assert w.tappable and w.tap(0) is not None


def _settle(button, timeout=2.0):
    import time

    end = time.monotonic() + timeout
    while button.state == "running" and time.monotonic() < end:
        time.sleep(0.005)


def test_button_needs_a_second_tap_to_run_and_shows_the_outcome():
    from mycue.widgets import ButtonWidget

    runs = []
    b = ButtonWidget("GO", lambda: runs.append(1))
    assert b.tappable and b.tap(0, now=10.0) is None
    assert b.state == "armed" and runs == []
    b.tap(0, now=11.0)
    _settle(b)
    assert runs == [1] and b.state == "done"
    draw(Tab("t", [b]), now=12.0)  # the outcome starts showing
    draw(Tab("t", [b]), now=18.0)  # and clears after show_for
    assert b.state == "idle"


def test_an_armed_button_disarms_after_arm_for():
    from mycue.widgets import ButtonWidget

    runs = []
    b = ButtonWidget("GO", lambda: runs.append(1))
    b.tap(0, now=0.0)
    b.tap(0, now=5.0)  # too late: this arms it again instead
    assert b.state == "armed" and runs == []


def test_button_without_confirm_runs_on_one_tap_and_reports_a_failure():
    import threading

    from mycue import poll
    from mycue.widgets import ButtonWidget

    gate = threading.Event()

    def boom():
        gate.wait(1)
        raise RuntimeError("nope")

    poll.updated.clear()
    b = ButtonWidget("GO", boom, confirm=False)
    b.tap(0, now=0.0)
    assert b.state == "running" and not b.tappable
    b.tap(0, now=0.1)  # ignored while it runs
    gate.set()
    _settle(b)
    assert b.state == "failed" and b.error == "RuntimeError: nope"
    assert poll.updated.is_set()  # the outcome wakes the run loop


def test_ui_button_goes_in_the_tab():
    import mycue as mc

    ui = mc.Display()
    with ui.tab("t") as tab:
        b = ui.button("GO", lambda: None, confirm=False, text="start")
    assert tab.widgets == [b] and b.text == "start" and not b.confirm


def test_tab_theme_changes_colours_and_layout():
    from PIL import Image

    from mycue import App, MessageWidget, Theme

    app = App(theme=Theme())
    app.add_tab(Tab("a", [MessageWidget(lambda: "hi")]))
    app.add_tab(Tab("b", [MessageWidget(lambda: "hi")], theme={"bg": "#203040", "margin": 6}))
    plain = Image.frombytes("RGBA", (640, 48), app.frame())
    assert plain.getpixel((0, 0))[:3] == (0, 0, 0)
    app.index = 1
    styled = Image.frombytes("RGBA", (640, 48), app.frame())
    assert styled.getpixel((0, 0))[:3] == (0x20, 0x30, 0x40)
    assert styled.getpixel((4, 4))[:3] == (0x20, 0x30, 0x40)  # inside the wider margin
    assert app.theme.bg == (0, 0, 0)  # the app's theme is untouched


def test_tab_theme_rejects_unknown_fields():
    with pytest.raises(TypeError):
        Tab("a", [], theme={"nope": 1})


def test_card_opacity_shows_the_surface_through():
    from mycue import Theme
    from mycue import render as r

    t = Theme(bg="#ff0000", panel="#000000", card_opacity=0.5)
    with r.using(t):
        img, d = r.canvas()
        r.card(d, 100, 200)
    red = img.getpixel((150, 24))[0]
    assert 120 < red < 136
    assert img.getpixel((150, 24))[3] == 255
    with pytest.raises(ValueError):
        Theme(card_opacity=1.5)


def test_a_card_can_round_its_own_corners():
    from PIL import Image

    from mycue import App, Theme

    def corner(radius):
        w = MessageWidget(lambda: "hi")
        w.radius = radius
        app = App(theme=Theme(bg="#ff0000"))
        app.add_tab(Tab("a", [w]))
        img = Image.frombytes("RGBA", (640, 48), app.frame())
        t = app.theme
        return img.getpixel((t.title_width, t.top))[:3]

    assert corner(None) == (255, 0, 0)  # the theme's radius 6 leaves the corner clear
    assert corner(0) == Theme().panel  # square: the card reaches its corner
    assert corner(12) == (255, 0, 0)


def test_display_cards_take_radius():
    from mycue import Display, Theme

    ui = Display(theme=Theme())
    with ui.tab("a"):
        s = ui.stat("x", 1, radius=0)
        t = ui.text("hi")
    assert s.radius == 0 and t.radius is None
    with pytest.raises(ValueError):
        Theme(radius=-1)
