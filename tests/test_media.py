import io

import pytest
from PIL import Image

from mycue import App, MessageWidget, Picture, Tab, Theme
from mycue import render as r
from mycue.media import fitted


def gif(colours, ms=100):
    frames = [Image.new("RGB", (4, 2), c) for c in colours]
    buf = io.BytesIO()
    frames[0].save(buf, "GIF", save_all=True, append_images=frames[1:], duration=ms, loop=0)
    return buf.getvalue()


def test_still_picture_is_not_animated():
    p = Picture(Image.new("RGB", (4, 2), "red"))
    assert not p.animated
    assert p.at(5.0) == (0, None)


def test_gif_frames_follow_time_and_loop():
    p = Picture(gif(["red", "green", "blue"], ms=100))
    assert p.animated and len(p.frames) == 3
    assert p.at(0.05)[0] == 0
    assert p.at(0.15)[0] == 1
    assert p.at(0.25)[0] == 2
    assert p.at(0.35)[0] == 0  # loops
    assert p.at(0.15)[1] == pytest.approx(0.05)


@pytest.mark.parametrize(
    "fit,size",
    [("cover", (10, 10)), ("contain", (10, 10)), ("stretch", (10, 10)), ("tile", (10, 10)),
     ("none", (10, 10))],
)  # fmt: skip
def test_fitted_is_the_box_size(fit, size):
    src = Image.new("RGBA", (4, 2), (255, 0, 0, 255))
    assert fitted(src, *size, fit, True).size == size


def test_fit_modes_cover_and_contain():
    src = Image.new("RGBA", (4, 2), (255, 0, 0, 255))
    cover = fitted(src, 10, 10, "cover", False)
    contain = fitted(src, 10, 10, "contain", False)
    none = fitted(src, 10, 10, "none", False)
    assert cover.getpixel((0, 0))[3] == 255  # filled to the corners
    assert contain.getpixel((0, 0))[3] == 0  # letterboxed
    assert contain.getpixel((5, 5))[3] == 255
    assert none.getpixel((5, 5))[3] == 255 and none.getpixel((0, 5))[3] == 0


def test_unknown_fit_is_refused():
    with pytest.raises(ValueError):
        Picture(Image.new("RGB", (1, 1)), fit="zoom")
    with pytest.raises(ValueError):
        Theme(image_fit="zoom")


def test_background_draws_behind_the_tab_and_asks_to_wake(tmp_path):
    path = tmp_path / "bg.gif"
    path.write_bytes(gif([(200, 0, 0), (0, 200, 0)]))
    app = App(theme=Theme(background=str(path)), clock=lambda: 0.05)
    app.add_tab(Tab("a", [MessageWidget(lambda: "hi")]))
    img = Image.frombytes("RGBA", (640, 48), app.frame())
    assert img.getpixel((0, 0))[:3] == (200, 0, 0)
    assert app.wake_in == pytest.approx(1 / 15)  # the frame changes in 50 ms, capped at 15 fps


def test_still_background_and_no_background_do_not_wake():
    app = App(theme=Theme(background=Image.new("RGB", (8, 8), "blue")))
    app.add_tab(Tab("a", [MessageWidget(lambda: "hi")]))
    app.frame()
    assert app.wake_in is None
    plain = App(theme=Theme())
    plain.add_tab(Tab("a", [MessageWidget(lambda: "hi")]))
    plain.frame()
    assert plain.wake_in is None


def test_tab_background_replaces_the_apps():
    app = App(theme=Theme())
    app.add_tab(Tab("a", [], theme={"background": Image.new("RGB", (8, 8), (0, 0, 220))}))
    img = Image.frombytes("RGBA", (640, 48), app.frame())
    assert img.getpixel((0, 47))[:3] == (0, 0, 220)


def test_wake_takes_the_earliest():
    with r.using(Theme(frame_rate=100)):
        r.take_wake()
        r.wake(0.5)
        r.wake(0.2)
        assert r.take_wake() == pytest.approx(0.2)
        assert r.take_wake() is None


def frame_of(app):
    return Image.frombytes("RGBA", (640, 48), app.frame())


def test_picture_card_fills_its_card_with_rounded_corners():
    from mycue import PictureWidget

    app = App(theme=Theme())
    pic = Picture(Image.new("RGB", (8, 8), (0, 200, 0)))
    app.add_tab(Tab("a", [PictureWidget(pic)]))
    img = frame_of(app)
    t = app.theme
    left = t.title_width
    assert img.getpixel((left + 20, 24))[:3] == (0, 200, 0)
    assert img.getpixel((left, t.top))[:3] == (0, 0, 0)  # the corner is rounded off


def test_picture_without_card_reaches_the_corner():
    from mycue import PictureWidget

    app = App(theme=Theme())
    pic = Picture(Image.new("RGB", (8, 8), (0, 200, 0)))
    app.add_tab(Tab("a", [PictureWidget(pic, card=False)]))
    t = app.theme
    assert frame_of(app).getpixel((t.title_width, t.top))[:3] == (0, 200, 0)


def test_slide_is_the_whole_screen_and_animates():
    from mycue import Slide

    app = App(theme=Theme(), clock=lambda: 0.0)
    app.add_tab(Slide(Picture(gif([(0, 0, 200), (200, 0, 0)]))))
    img = frame_of(app)
    assert img.getpixel((0, 0))[:3] == (0, 0, 200)
    assert img.getpixel((639, 47))[:3] == (0, 0, 200)
    assert app.wake_in is not None
    assert app.current.tap(100) is None


def test_display_picture_and_slide():
    from mycue import Display, PictureWidget, Slide

    ui = Display(theme=Theme())
    with pytest.raises(RuntimeError):
        ui.picture(Image.new("RGB", (2, 2)))
    with ui.tab("a"):
        w = ui.picture(Image.new("RGB", (2, 2)), size=60, fit="contain")
    s = ui.slide(Image.new("RGB", (2, 2)), "art", home=True)
    assert isinstance(w, PictureWidget) and w.size == 60
    assert isinstance(s, Slide) and s.home_after == ui.app.theme.home_after
    assert ui.app.pages[-1] is s


def test_picture_paths_expand_the_home_folder(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    Image.new("RGB", (2, 2)).save(tmp_path / "x.png")
    assert Picture("~/x.png").size == (2, 2)
