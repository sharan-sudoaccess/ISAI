from renderer.input import InputDecoder
from renderer.widget import widget_frame
from theme.factory import ThemeFactory


def test_split_reports_and_escape() -> None:
    decoder = InputDecoder()
    assert decoder.feed("\x1b[<0;", 1) == []
    assert decoder.feed("7;4M\x1b[<0;7;4m", 1.02) == [(6, 3)]
    assert decoder.feed("\x1b[A\x1b[<2;10;2M", 2) == []
    assert decoder.feed("\x1b", 3) == []
    assert decoder.feed("", 3.1) == ["\x1b"]


def test_click_regions_follow_rendered_widgets() -> None:
    for width in (28, 62, 112):
        frame = widget_frame(
            width,
            28,
            ThemeFactory().default(),
            "Track",
            "Artist",
            ["line"],
            0,
            True,
            0,
            100001,
            "",
            None,
            None,
        )
        targets = [key for (x, y), key in frame.clicks.items() if y == 26]
        assert set(targets) == set("p nvsq?" if width == 112 else "p nvsq")
        times = [int(key[5:]) for (x, y), key in frame.clicks.items() if y == 24]
        assert times[0] == 0 and times[-1] == 100000
        assert times == sorted(times)
        assert any(key == " " and y == 1 for (x, y), key in frame.clicks.items())
