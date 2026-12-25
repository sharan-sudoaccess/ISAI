"""Offline checks for readable layouts and keyboard access in small terminals."""

from pathlib import Path
from queue import Queue

import pytest
from wcwidth import iter_graphemes

from config.loader import ConfigLoader
from config.settings import LanguageConfig, Settings, VisualConfig
from lyrics.model import LyricLine
from main import _parse_args, _with_visuals
from renderer.frame import Frame, ImagePlacement, Style
from renderer.language_picker import LanguagePicker
from renderer.menu import Menu
from renderer.typography import available, render_label, supported, wrap_active
from renderer.widget import widget_frame
from tests.test_artwork import _theme
from tests.test_language_picker import _send
from tests.test_services import _make_render_service


def _text(frame: Frame) -> str:
    return "\n".join("".join(c.char if c else " " for c in row) for row in frame.cells)


def test_tabs_keyboard_and_mouse_keep_a_single_draft(monkeypatch: pytest.MonkeyPatch) -> None:
    service = _make_render_service()
    _send(service, monkeypatch, "sjjl\t")
    menu = service._menu
    assert menu and menu.scale == 1.1 and menu.selection == 6
    _send(service, monkeypatch, "\x1b[Z")
    assert menu.section == 0
    _send(service, monkeypatch, "\x1b[5~")
    assert menu.selection == 20
    _send(service, monkeypatch, "\x1b[6~")
    assert menu.selection == 0
    _send(service, monkeypatch, "3")
    assert menu.section == 2
    service._clicks = service._build_frame(0).clicks
    x, y = next(pos for pos, key in service._clicks.items() if key == "2")
    _send(service, monkeypatch, f"\x1b[<0;{x + 1};{y + 1}M")
    assert menu.selection == 6 and menu.scale == 1.1
    _send(service, monkeypatch, "q")
    assert service._scale == 1.0


@pytest.mark.parametrize("width,height", [(20, 6), (25, 10), (28, 16), (31, 17), (58, 27)])
def test_every_selected_setting_has_visible_value(width: int, height: int) -> None:
    menu = Menu(_theme(), None, 1, True, 0, 1)
    for index, value in enumerate(menu._values()):
        menu.selection = index
        frame = menu.frame(width, height, True)
        assert value in _text(frame)
        for key in ("h", "l"):
            assert f"setting:{index}:{key}" in frame.clicks.values()
        assert all(0 <= x < width and 0 <= y < height for x, y in frame.clicks)


def test_backtab_wraps_language_results() -> None:
    picker = LanguagePicker("original")
    picker.handle("backtab")
    assert picker.focused == picker.results[-1]
    picker.handle("\t")
    assert picker.focused == "original"


def test_help_is_modal_and_preserves_draft(monkeypatch: pytest.MonkeyPatch) -> None:
    service = _make_render_service()
    service._commands = Queue()
    service._layout.resize(32, 9)
    _send(service, monkeypatch, "s3j?")
    draft = service._menu
    assert draft and "SHORTCUTS" in _text(service._build_frame(0))
    _send(service, monkeypatch, " np\x1b[F")
    assert "Choose language" in _text(service._build_frame(0))
    assert service._commands.empty()
    _send(service, monkeypatch, "?")
    assert service._shortcuts is None and service._menu is draft and draft.selection == 15
    _send(service, monkeypatch, "q? q")
    assert service._commands.empty() and service._menu is None and service._shortcuts is None


def test_contrast_preview_save_and_restore(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    service = _make_render_service()
    prefs = tmp_path / "preferences.yaml"
    service._preferences = prefs
    theme = service._theme
    service._bg_png = b"cover"
    _send(service, monkeypatch, "s3jjjl")
    assert service._menu and service._menu.visuals.contrast == "high"
    assert service._display == theme
    _send(service, monkeypatch, "q")
    assert not prefs.exists() and service._bg_placement()
    _send(service, monkeypatch, "s3jjjl\r")
    assert service._display.high_contrast and service._display.palette.background == "#000000"
    assert not service._bg_placement()
    _send(service, monkeypatch, "c")
    assert service._display == theme and service._bg_placement()
    assert ConfigLoader(Path("config"), None, prefs).load().visuals.contrast == "high"
    args = _parse_args(["--contrast", "high"])
    assert _with_visuals(Settings(), args).visuals.contrast == "high"


def test_high_contrast_ignores_dynamic_colors_but_keeps_cover() -> None:
    frame = widget_frame(
        65,
        27,
        _theme(),
        "Title",
        "Artist",
        ["தமிழ்"],
        0,
        False,
        0,
        30000,
        "",
        b"cover",
        ImagePlacement(b"bg", 0, 0, 65, 27),
        accent="#000001",
        visuals=VisualConfig(contrast="high"),
    )
    assert frame.artwork_placement and not frame.background_placement
    assert all(c and c.style.bg == "#000000" for row in frame.cells for c in row)
    assert any(label.color.lower() == "#ffea66" for label in frame.labels.values())


@pytest.mark.parametrize(
    "name,text",
    [
        ("tamil", "தமிழ்எழுத்துகள்வணக்கம்எழுத்துகள்"),
        ("arabic", "صباحالخيرصباحالخيرصباحالخير"),
        ("bengali", "শুভসকালশুভসকালশুভসকাল"),
        ("thai", "สวัสดีตอนเช้าสวัสดีตอนเช้า"),
        ("hindi", "स्वागतहैसुप्रभातसुप्रभातसुप्रभात"),
        ("japanese", "こんにちは世界こんにちは世界"),
        ("persian", "سلامدنیاخوشآمدیدسلامدنیا"),
        ("urdu", "خوشآمدیدخوشآمدیدخوشآمدید"),
    ],
)
@pytest.mark.parametrize("height", [3, 7])
def test_no_space_wrapping_and_highlight_boundaries(name: str, text: str, height: int) -> None:
    if not available() or not supported(name):
        pytest.skip("Needs Pango and language fonts")
    opts = LanguageConfig(preference=name)
    block = wrap_active(text, 14, (10, 21), 1, height, opts)
    assert block and 2 <= len(block.parts) <= 3 and block.rows <= height
    assert "".join(part for _, part in block.parts) == text
    boundaries = [0]
    for cluster in iter_graphemes(text):
        boundaries.append(boundaries[-1] + len(cluster))
    frame = Frame(14, height, opts)
    block.draw(frame, 0, 0, 14, Style(fg="#ffffff", bold=True), block.parts[1][0], "#aaaaaa")
    assert len(frame.labels) == len(block.parts)
    for row, label in frame.labels.items():
        assert label.source_start in boundaries
        assert label.highlight == (len(label.text) if row == 0 else 0)
        assert row + label.rows <= height
        if name in ("persian", "urdu", "arabic"):
            assert label.language.direction == "rtl"
        assert render_label(label, (10, 21))


@pytest.mark.parametrize("height", [1, 2, 3, 4, 6, 8, 10])
def test_small_standard_view_never_loses_incoming_line(height: int) -> None:
    service = _make_render_service()
    service._layout.resize(21, height)
    current = LyricLine(1000, "வணக்கம்")
    for slide in (0.0, 0.5, 1.0):
        frame = service._renderer.render(
            current, (LyricLine(0, "First"),), (), 0.1, {"slide": slide}, cell=(10, 21)
        )
        assert any(label.text == current.text for label in frame.labels.values())


def test_two_line_terminal_fallback_uses_both_rows() -> None:
    opts = LanguageConfig(engine="text")
    block = wrap_active("中文世界", 4, None, 1, 2, opts)
    assert block and block.rows == 2 and block.parts == ((0, "中文"), (2, "世界"))
