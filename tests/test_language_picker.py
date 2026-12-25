"""Language selection should require no repeated stepping through the registry."""

import threading
from pathlib import Path

import pytest

from config.languages import LANGUAGES
from config.loader import ConfigLoader
from renderer.input import InputDecoder
from renderer.language_picker import LanguagePicker
from renderer.menu import Menu
from services.render import RenderService
from tests.test_screen import _make_screen
from tests.test_services import _make_render_service
from theme.factory import ThemeFactory


def _send(service: RenderService, monkeypatch: pytest.MonkeyPatch, keys: str) -> None:
    monkeypatch.setattr(service, "_read_keys", lambda: keys)
    stop = threading.Event()
    service._handle_input(stop)
    assert not stop.is_set()


@pytest.mark.parametrize("key", LANGUAGES)
def test_every_preset_can_be_chosen_by_name_or_code(key: str) -> None:
    for query in (LANGUAGES[key].tag, LANGUAGES[key].name):
        picker = LanguagePicker("original")
        for letter in query:
            assert picker.handle(letter) is None
        assert picker.handle("\r") == key


@pytest.mark.parametrize(
    ("query", "choice"),
    [
        ("தமிழ்", "tamil"),
        ("FA", "persian"),
        ("فارسی", "persian"),
        ("한국어", "korean"),
        ("zh_TW", "traditional"),
        ("हिंदी", "hindi"),
        ("español", "spanish"),
        ("Farsi", "persian"),
    ],
)
def test_quick_pick_saves_only_preference(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, query: str, choice: str
) -> None:
    service = _make_render_service()
    prefs = tmp_path / "prefs.yaml"
    prefs.write_text("app: {lyric_scale: 1.2}\nlanguage: {weight: regular}\n")
    service._preferences = prefs
    _send(service, monkeypatch, "/" + query + "\r")
    assert service._menu is None
    assert service._language.preference == choice
    loaded = ConfigLoader(Path("config"), None, prefs).load()
    assert loaded.language.preference == choice
    assert loaded.language.weight == "regular" and loaded.app.lyric_scale == 1.2
    assert "theme" not in prefs.read_text()


def test_picker_keeps_changes_in_settings_until_saved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = _make_render_service()
    service._preferences = tmp_path / "prefs.yaml"
    _send(service, monkeypatch, "s\x1b[B\x1b[B\x1b[C/tamil\r")
    draft = service._menu
    assert draft and draft.scale == 1.1 and draft.language.preference == "tamil"
    assert service._language.preference == "original" and not service._preferences.exists()
    _send(service, monkeypatch, " fa")
    service._edit_menu("\x1b")
    assert draft.picker is None and draft.language.preference == "tamil"
    _send(service, monkeypatch, "\r")
    assert service._language.preference == "tamil" and service._scale == 1.1
    assert service._preferences.exists()


def test_no_results_cancel_clear_and_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = _make_render_service()
    prefs = tmp_path / "bad.yaml"
    prefs.write_text("language: invalid")
    service._preferences = prefs
    _send(service, monkeypatch, "/zzq\r")
    draft = service._menu
    assert draft and draft.picker and draft.picker.focused is None
    _send(service, monkeypatch, "\x15taz\x7f\r")
    assert draft.picker.focused == "tamil" and draft.error
    assert service._language.preference == "original"
    service._edit_menu("\x1b")
    assert service._menu is None and prefs.read_text() == "language: invalid"


@pytest.mark.parametrize(("width", "height"), [(22, 8), (28, 12), (42, 18), (62, 28), (110, 34)])
def test_every_choice_visible_and_clickable(width: int, height: int) -> None:
    menu = Menu(ThemeFactory().default(), None, 1, True, 0, 1)
    picker = LanguagePicker("original")
    menu.picker = picker
    seen = set()
    for _ in LANGUAGES:
        frame = menu.frame(width, height, False)
        name = picker.focused
        assert name and "pick:" + name in frame.clicks.values()
        assert all(0 <= x < width and 0 <= y < height for x, y in frame.clicks)
        if height >= 16:
            assert any(label.text == LANGUAGES[name].sample for label in frame.labels.values())
        seen.add(name)
        picker.handle("down")
    assert seen == set(LANGUAGES) and picker.focused == "original"


def test_navigation_keys_and_wheel() -> None:
    decoder = InputDecoder()
    assert decoder.feed("\x1bO", 0, arrows=True) == []
    assert decoder.feed("B\x1b[H\x1b[F\x1b[5~\x1b[6~", 0.01, arrows=True) == [
        "down",
        "home",
        "end",
        "pageup",
        "pagedown",
    ]
    assert decoder.feed("\x1b[<64;2;3M\x1b[<65;2;3M", 1, arrows=True) == ["up", "down"]
    picker = LanguagePicker("original")
    picker.window(54, 15)
    picker.handle("right")
    assert picker.index == 14
    picker.handle("right")
    assert picker.index == 14
    picker.handle("left")
    assert picker.index == 0
    picker.handle("end")
    assert picker.focused == "vietnamese"
    picker.handle("home")
    assert picker.focused == "original"
    picker.window(28, 7)
    picker.handle("pagedown")
    assert picker.index == 7


def test_settings_mouse_and_restore(monkeypatch: pytest.MonkeyPatch) -> None:
    screen, out = _make_screen(monkeypatch)
    screen.enter()
    screen.set_mouse(True)
    screen.set_mouse(True)
    screen.set_mouse(False)
    screen.exit()
    assert out.getvalue().count("?1006h") == out.getvalue().count("?1006l") == 1
    service = _make_render_service()
    _send(service, monkeypatch, "s")

    def click(action: str) -> None:
        service._clicks = service._build_frame(0).clicks
        x, y = next(pos for pos, key in service._clicks.items() if key == action)
        _send(service, monkeypatch, f"\x1b[<0;{x + 1};{y + 1}M")

    click("/")
    click("pick:persian")
    click("\r")
    assert service._language.preference == "persian" and service._menu is None
