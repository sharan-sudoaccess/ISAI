"""Tests for the Screen: diffing, image transmit-once, and transparent fill."""

import base64
from io import StringIO
from pathlib import Path

import pytest

from renderer.frame import Frame, ImagePlacement, Style
from renderer.layout import Layout
from renderer.renderer import Renderer
from renderer.screen import Screen
from theme.factory import ThemeFactory
from utils.log import LogManager
from wrappers.kitty import KittyWrapper


def _log() -> LogManager:
    return LogManager(Path("/tmp/ma_test_logs"), console=False)


class _FixedSizeScreen(Screen):
    """Screen whose size() is deterministic, no terminal needed."""

    def size(self) -> tuple[int, int]:
        return 40, 10


def _make_screen(monkeypatch: pytest.MonkeyPatch) -> tuple[_FixedSizeScreen, StringIO]:
    monkeypatch.setenv("KITTY_WINDOW_ID", "1")
    out = StringIO()
    kitty = KittyWrapper(out=out, cell_px=(12, 24))
    screen = _FixedSizeScreen(kitty, _log())
    return screen, out


def _frame(
    background: ImagePlacement | None = None, artwork: ImagePlacement | None = None
) -> Frame:
    frame = Frame(40, 10)
    frame.fill(Style(fg="#ffffff", bg="#121212"))
    frame.background_placement = background
    frame.artwork_placement = artwork
    return frame


def test_background_image_sent_once(monkeypatch: pytest.MonkeyPatch) -> None:
    screen, out = _make_screen(monkeypatch)
    bg = ImagePlacement(png=b"BACKDROP", x=0, y=0, width_cells=40, height_cells=10)

    screen.repaint(_frame(background=bg))
    screen.repaint(_frame(background=bg))

    assert out.getvalue().count("a=T") == 1
    assert out.getvalue().count(base64.b64encode(b"BACKDROP").decode("ascii")) == 1


def test_graphics_escape_uses_apc_protocol() -> None:
    kitty = KittyWrapper(out=StringIO(), cell_px=(12, 24))
    emitted = kitty.image_png(b"BACKDROP", x=3, y=6, width_cells=40, height_cells=10, z=-1)
    csi = "\x1b["
    apc = "\x1b_"
    st = "\x1b\\"

    assert emitted.startswith(f"{csi}7;4H")  # cursor move first
    assert f"{apc}Gf=100,a=T,t=d,c=40,r=10,C=1,q=2,z=-1,m=0;" in emitted
    assert emitted.endswith(st)
    assert f"{apc}_G" not in emitted  # no double-underscore prefix
    assert f"{csi}G" not in emitted  # never a CSI-prefixed graphics command

    cleared = kitty.clear_images()
    assert cleared == f"{apc}Ga=d{st}"


def test_background_replaced_when_changed(monkeypatch: pytest.MonkeyPatch) -> None:
    screen, out = _make_screen(monkeypatch)
    first = ImagePlacement(png=b"ONE", x=0, y=0, width_cells=40, height_cells=10)
    second = ImagePlacement(png=b"TWO", x=0, y=0, width_cells=40, height_cells=10)

    screen.repaint(_frame(background=first))
    screen.repaint(_frame(background=second))

    assert out.getvalue().count("a=T") == 2
    assert out.getvalue().count("a=d") == 1  # stale bg deleted before new transmit


def test_box_retained_with_new_background(monkeypatch: pytest.MonkeyPatch) -> None:
    screen, out = _make_screen(monkeypatch)
    bg = ImagePlacement(png=b"BG", x=0, y=0, width_cells=40, height_cells=10)
    box = ImagePlacement(png=b"BOX", x=30, y=1, width_cells=8, height_cells=8)

    screen.repaint(_frame(background=bg, artwork=box))
    box_png = base64.b64encode(b"BOX").decode("ascii")
    assert out.getvalue().count(box_png) == 1

    out.seek(0)
    out.truncate()
    new_bg = ImagePlacement(png=b"BG2", x=0, y=0, width_cells=40, height_cells=10)
    screen.repaint(_frame(background=new_bg, artwork=box))

    value = out.getvalue()
    new_bg_png = base64.b64encode(b"BG2").decode("ascii")
    assert value.count("a=T") == 1
    assert value.count("a=d") == 1 and "d=I,i=8999" in value
    assert value.index("a=d") < value.index(new_bg_png)  # clear precedes new render
    assert base64.b64encode(b"BG").decode("ascii") not in value  # old bg not re-sent
    assert box_png not in value


def test_clear_images_when_background_removed(monkeypatch: pytest.MonkeyPatch) -> None:
    screen, out = _make_screen(monkeypatch)
    bg = ImagePlacement(png=b"BACKDROP", x=0, y=0, width_cells=40, height_cells=10)

    screen.repaint(_frame(background=bg))
    screen.repaint(_frame(background=None))

    assert "a=d" in out.getvalue()


def test_diff_skips_unchanged_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    screen, out = _make_screen(monkeypatch)
    frame = _frame()
    frame.put(1, 1, "A", Style(fg="#ffffff"))

    screen.repaint(frame)
    first = len(out.getvalue())
    screen.repaint(frame)

    assert len(out.getvalue()) == first


def test_renderer_uses_transparent_fill_with_backdrop() -> None:
    theme = ThemeFactory().create("spotify")
    renderer = Renderer(Layout(40, 10), theme, _log())
    bg = ImagePlacement(png=b"X", x=0, y=0, width_cells=40, height_cells=10)
    frame = renderer.render(
        current=None,
        previous=(),
        following=(),
        progress=0.5,
        anim_values={},
        background_placement=bg,
        status_line="status",
    )
    top = frame.cells[0][0]
    assert top is not None
    assert top.style.transparent_bg
    bottom = frame.cells[9][0]
    assert bottom is not None
    assert bottom.style.transparent_bg


def test_renderer_solid_fill_without_backdrop() -> None:
    theme = ThemeFactory().create("spotify")
    renderer = Renderer(Layout(40, 10), theme, _log())
    frame = renderer.render(
        current=None,
        previous=(),
        following=(),
        progress=0.5,
        anim_values={},
        background_placement=None,
        status_line="status",
    )
    cell = frame.cells[0][0]
    assert cell is not None
    assert not cell.style.transparent_bg
    assert cell.style.bg == theme.palette.background


def test_chunked_png_and_transparent_foreground() -> None:
    kitty = KittyWrapper(StringIO())
    sequence = kitty.image_png(b"x" * 8000, 0, 0, 10, 5)
    assert sequence.count("a=T") == 1
    assert "Gq=2,m=1;" in sequence and "Gq=2,m=0;" in sequence
    assert "38;2;255;0;0" in kitty.sgr(Style(fg="#ff0000", transparent_bg=True))


def test_graphemes_and_control_characters() -> None:
    frame = Frame(4, 1)
    frame.fill(Style())
    frame.put_text(0, 0, "日e\u0301\x1b!", Style())
    assert "".join(c.char for c in frame.cells[0] if c) == "日e\u0301!"


def test_lyrics_in_time_order() -> None:
    from lyrics.model import LyricLine

    renderer = Renderer(Layout(30, 20), ThemeFactory().default(), _log())
    a, b, c = (LyricLine(i, str(i)) for i in range(3))
    frame = renderer.render(c, (a, b), (), 0.5, {})
    rows = ["".join(cell.char for cell in row if cell).strip() for row in frame.cells]
    assert rows[7:10] == ["0", "1", "2"]


def test_initial_layout_and_resize(monkeypatch: pytest.MonkeyPatch) -> None:
    screen, _ = _make_screen(monkeypatch)
    assert screen.handle_resize()
    screen.repaint(_frame())
    assert not screen.handle_resize()
    monkeypatch.setattr(screen, "size", lambda: (90, 30))
    assert screen.handle_resize()
