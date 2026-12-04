import pytest
from PIL import Image

from mycue import App, Canvas, Display, PictureWidget, Sketch, Slide, Tab, Theme
from mycue import render as r
from mycue.canvas import ink


def frame_of(app):
    return Image.frombytes("RGBA", (640, 48), app.frame())


def test_ink_takes_tones_hex_names_and_tuples():
    with r.using(Theme()):
        assert ink("good") == (*Theme().good, 255)
        assert ink("#102030") == (16, 32, 48, 255)
        assert ink("white") == (255, 255, 255, 255)
        assert ink((1, 2, 3)) == (1, 2, 3, 255)
        assert ink((1, 2, 3, 4)) == (1, 2, 3, 4)


def test_canvas_shapes():
    c = Canvas(10, 10)
    c.pixel(1, 1, "#ff0000")
    c.pixel(50, 50, "#ff0000")  # off the canvas: ignored
    c.rect(4, 4, 6, 6, (0, 0, 255))
    c.line(0, 9, 9, 9, (0, 255, 0))
    assert c.get(1, 1) == (255, 0, 0, 255)
    assert c.get(5, 5) == (0, 0, 255, 255)
    assert c.get(3, 9) == (0, 255, 0, 255)
    assert c.get(0, 0)[3] == 0  # clear until painted
    c.clear("#000000")
    assert c.get(5, 5) == (0, 0, 0, 255)


def test_canvas_image_and_text():
    c = Canvas(20, 20)
    c.image(Image.new("RGB", (2, 2), (9, 9, 9)), 3, 3)
    assert c.get(4, 4) == (9, 9, 9, 255)
    c.text(0, 0, "hi", "#ffffff")


def test_sketch_scales_up_crisply():
    def paint(c, now):
        assert (c.width, c.height) == (5, 3)
        c.pixel(0, 0, "#ffffff")

    img = Sketch(paint, scale=4).image(20, 12, 0.0)
    assert img.size == (20, 12)
    assert img.getpixel((3, 3)) == (255, 255, 255, 255)
    assert img.getpixel((4, 0))[3] == 0


def test_sketch_gets_the_time_and_wakes_every():
    seen = []
    app = App(theme=Theme(), clock=lambda: 7.5)
    app.add_tab(Slide(Sketch(lambda c, now: seen.append(now), every=0.25)))
    app.frame()
    assert seen == [7.5]
    assert app.wake_in == pytest.approx(0.25)


def test_a_failing_sketch_draws_nothing_and_logs_once(caplog):
    def bad(c, now):
        raise ValueError("boom")

    s = Sketch(bad)
    for _ in range(3):
        assert s.image(4, 4, 0.0).getpixel((0, 0))[3] == 0
    assert (
        sum("boom" in rec.getMessage() or rec.exc_info is not None for rec in caplog.records) == 1
    )


def test_sketch_as_background_and_card():
    paint = lambda c, now: c.clear((0, 120, 0))  # noqa: E731
    app = App(theme=Theme(background=Sketch(paint)))
    app.add_tab(Tab("a", [PictureWidget(Sketch(lambda c, now: c.clear((200, 0, 0))))]))
    img = frame_of(app)
    assert img.getpixel((0, 0))[:3] == (0, 120, 0)
    assert img.getpixel((300, 24))[:3] == (200, 0, 0)


def test_display_canvas():
    ui = Display(theme=Theme())
    with ui.tab("art"):
        w = ui.canvas(lambda c, now: None, scale=2, every=0.5, size=100)
    assert isinstance(w.picture, Sketch) and w.picture.scale == 2 and w.size == 100
    with pytest.raises(ValueError):
        Sketch(lambda c, now: None, scale=0)
