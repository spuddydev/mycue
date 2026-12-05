import pytest

import mycue as mc
from mycue import render as r
from mycue.display import Log, stat_tile
from mycue.logpage import Row
from mycue.tabs import Tab


def read(w):
    return w.read()


def test_stat_tile_formats_units_meters_and_tones():
    assert stat_tile("CPU", 0.42, "{:.0%}", meter=True) == r.Tile("CPU", "42%", 0.42)
    assert stat_tile("T", 48, unit="°C", warn=70, bad=85).tone == "good"
    assert stat_tile("T", 72, warn=70, bad=85).tone == "warn"
    assert stat_tile("T", 90, warn=70, bad=85).tone == "bad"
    # downward thresholds: less is worse
    assert stat_tile("FREE", 5, warn=20, bad=10).tone == "bad"
    assert stat_tile("FREE", 50, warn=20, bad=10).tone == "good"
    assert stat_tile("X", 5, lo=0, hi=10, meter=True).frac == 0.5
    assert stat_tile("X", None, meter=True) == r.Tile("X", "--", 0.0)
    assert stat_tile("X", 3, fmt=lambda v: f"#{v}").value == "#3"
    assert stat_tile("X", 1.5).value == "1.5" and stat_tile("X", "up").value == "up"
    assert stat_tile("X", 1, tone="dim").tone == "dim"


def test_display_builds_tabs_cards_and_frames():
    ui = mc.Display(theme=mc.Theme(accent="#ff8800"))
    with ui.tab("home", "sub", home=True) as home:
        ui.clock()
        ui.issues()
        ui.text("hello")
    with ui.tab("b"):
        cpu = ui.stat("CPU", lambda: 0.5, fmt="{:.0%}", meter=True, size=2.0)
    assert isinstance(home, Tab) and home.home_after == 30.0
    assert [t.name for t in ui.app.pages] == ["home", "b"]
    assert len(home.widgets) == 3 and cpu.size == 2.0
    assert read(cpu) == r.Tile("CPU", "50%", 0.5)
    assert len(ui.frame()) == 640 * 48 * 4
    assert ui.image().size == (640, 48)


def test_cards_need_a_tab():
    with pytest.raises(RuntimeError):
        mc.Display().stat("X", 1)


def test_a_failing_value_raises_for_the_tab_to_show():
    ui = mc.Display()
    with ui.tab("a"):
        w = ui.stat("X", lambda: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        read(w)


def test_a_value_waiting_on_its_first_poll_shows_dashes():
    ui = mc.Display()
    src = ui.source("s", lambda: {"x": 1}, every=10)
    with ui.tab("a"):
        w = ui.stat("X", lambda: src()["x"])  # no source given: it is found by reading
    assert read(w) == r.Tile("X", "--")
    src.poll_once()
    assert read(w).value == "1"


def test_tab_source_greys_cards_and_marks_header():
    ui = mc.Display()
    src = ui.source("s", lambda: 1, every=10)
    with ui.tab("a", source=src) as t:
        w = ui.stat("X", lambda: src.value)
    assert w.source is src and t.head(0) == ("a", "waiting", "warn")
    src.poll_once()
    assert t.head(0) == ("a", "", "accent") and read(w).value == "1"


def test_tab_message_visible_and_tone():
    ui = mc.Display()
    on = [True]
    with ui.tab("a", tone=lambda: "warn", message=lambda: "offline", visible=lambda: on[0]) as t:
        pass
    with ui.tab("b"):
        pass
    assert t.head(0)[2] == "warn" and t._message() == ("offline", "dim")
    on[0] = False
    ui.frame()
    assert [p.name for p in ui.app.pages] == ["b"]


def test_alerts_issues_and_logs():
    ui = mc.Display()
    hot = [False]
    ui.alert("Too hot", when=lambda: hot[0], sub="cpu")
    ui.alert("broken", when=lambda: 1 / 0)
    ui.issue("nas", lambda: ["nas disk full", "fan"])
    ui.issue("bad", lambda: 1 / 0)
    with ui.tab("a"):
        pass
    assert ui.app.active_banner() is None
    hot[0] = True
    assert ui.app.active_banner().text == "Too hot"
    texts = ui.issue_list.texts()
    assert texts[:2] == ["nas disk full", "nas fan"] and "could not check" in texts[2]
    opened = ui.log(
        "events", lambda: ["a", ("tag", "b"), ("t", "c", "bad"), Row("x", "good", "d")]
    )()
    assert isinstance(opened, Log) and [row.text for row in opened.rows()] == ["a", "b", "c", "d"]
    assert opened.rows()[2].tone == "bad"


def test_tap_takes_a_page_or_a_function():
    ui = mc.Display()
    page = Log("l", lambda: [])
    with ui.tab("a"):
        w1 = ui.stat("X", 1, tap=page)
        w2 = ui.stat("Y", 1, tap=lambda: page)
    assert w1.tap(0) is page and w2.tap(0) is page


def test_preview_renders_every_tab(tmp_path):
    ui = mc.Display()
    src = ui.source("s", lambda: 7)
    for name in "abc":
        with ui.tab(name):
            ui.stat("V", lambda: src.value)
    out = tmp_path / "p.png"
    img = ui.preview(out, scale=1)
    assert out.exists() and img.size == (640, 3 * 52) and src.value == 7
    assert ui.app.index == 0


def test_clocked_stat_reads_the_frame_time():
    import mycue as mc
    from mycue.widgets import StatWidget

    t = [1000.0]
    ui = mc.Display(clock=lambda: t[0])
    start = 1000.0 + 25 * 60
    with ui.tab("cal"):
        card = ui.stat(
            "NEXT",
            lambda now: "now" if now >= start else f"in {(start - now) / 60:.0f}m",
            tone=lambda now: "warn" if 0 < start - now <= 900 else None,
            clocked=True,
            tap=ui.log("l", lambda: []),
        )
    seen = []
    card.read = (lambda f: lambda now: seen.append(f(now)) or seen[-1])(card.read)
    ui.frame()
    t[0] = start - 600
    ui.frame()
    t[0] = start
    ui.frame()
    assert [(x.value, x.tone) for x in seen] == [
        ("in 25m", "text"),
        ("in 10m", "warn"),
        ("now", "text"),
    ]
    plain = StatWidget(lambda: mc.render.Tile("A", "1"))
    assert not plain.clocked and card.clocked and card.tappable


def test_every_makes_a_function_a_source():
    import mycue as mc
    from mycue.poll import Poller

    ui = mc.Display()

    @ui.every(30, retry=90)
    def disk():
        return {"used": 0.5}

    assert isinstance(disk, Poller) and ui.sources == [disk]
    assert (disk.name, disk.interval, disk.retry) == ("disk", 30, 90)
    assert disk() is None
    with ui.tab("disk", source=disk):
        card = ui.stat("USED", lambda: disk()["used"], fmt="{:.0%}")
    assert card.read().value == "--"  # no value yet
    disk.poll_once()
    assert disk() == {"used": 0.5} and card.read().value == "50%"
    assert ui.every(5, name="nas")(lambda: 1).name == "nas"
