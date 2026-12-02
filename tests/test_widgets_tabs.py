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

    def tap(self, x, now=0.0):
        return self.opens


def draw(tab, now=0.0):
    img, d = r.canvas()
    tab.draw(img, d, now)


def test_tab_lays_out_visible_widgets_and_routes_taps():
    popup = Page()
    a, hidden, b = Spy("a", opens=popup), Spy("h", shown=False), Spy("b")
    fallback = Page()
    tab = Tab("t", [a, hidden, b], tap=lambda: fallback)
    draw(tab)
    assert hidden.boxes == [] and a.boxes and b.boxes
    assert tab.tap(a.boxes[0][0] + 5) is popup
    assert tab.tap(b.boxes[0][0] + 5) is fallback  # b takes no taps, so the tab does
    assert tab.tap(10) is fallback  # the header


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
