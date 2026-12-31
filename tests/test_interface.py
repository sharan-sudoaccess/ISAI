"""Exercise both interface languages without a real terminal or player."""

import sys
from pathlib import Path
from string import Formatter
from typing import Any

import pytest

import main
from config.interface import Interface
from config.languages import LANGUAGES
from config.loader import ConfigLoader, save_preferences
from config.settings import Settings, validate_settings
from config.tamil_ui import TAMIL
from renderer.language_picker import LanguagePicker
from renderer.menu import _NAMES, _SECTIONS
from renderer.shortcuts import _KEYS
from renderer.welcome import Welcome
from tests.test_language_picker import _send
from tests.test_services import _make_render_service
from utils.errors import ConfigError


def test_catalog_and_format_fields() -> None:
    for key in (*_NAMES[: _NAMES.index("LRCLIB")], *_SECTIONS, *(label for _, label in _KEYS)):
        assert key in TAMIL
    for source, translation in TAMIL.items():
        assert translation
        assert Interface("ta")(source) == translation
        assert Interface()(source) == source

        def fields(text: str) -> set[tuple[str, str]]:
            return {(name, spec or "") for _, name, spec, _ in Formatter().parse(text) if name}

        assert fields(source) == fields(translation)
    assert Interface("ta")("unknown") == "unknown"


@pytest.mark.parametrize("name", LANGUAGES)
def test_search_in_tamil(name: str) -> None:
    picker = LanguagePicker("original")
    for ch in TAMIL[LANGUAGES[name].name]:
        picker.handle(ch)
    assert picker.handle("\r") == name


def test_locale_suggestion_is_independent(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LC_ALL", "ta_IN.UTF-8")
    settings = Settings()
    draft = Welcome.from_settings(settings, fresh=True)
    assert draft.ui.code == "ta" and draft.language == settings.language
    assert Welcome.from_settings(settings, fresh=False).ui.code == "en"
    assert Welcome.from_settings(settings, fresh=True, ui_language="en").ui.code == "en"
    with pytest.raises(ConfigError, match="ui_language"):
        validate_settings(Settings.from_dict({"app": {"ui_language": "unknown"}}))


def test_setup_picker_mouse_and_merge(tmp_path: Path) -> None:
    path = tmp_path / "preferences.yaml"
    save_preferences(path, {"app": {"fps": 45}, "theme": {"name": "spotify"}})
    draft = Welcome.from_settings(Settings(), fresh=False)
    frame = draft.frame(62, 28, standalone=True)
    draft.handle(next(action for action in frame.clicks.values() if action == "choose:0:right"))
    draft.handle("/")
    draft.handle("t")
    draft.handle("\x1b")
    assert draft.ui.code == "ta" and draft.language.preference == "original"
    for key in "/ta*\r":
        draft.handle(key)
    for key in ("down", "left", "down", "left"):
        draft.handle(key)
    assert draft.handle("\r") == "save"
    save_preferences(path, draft.data())
    settings = ConfigLoader(main.CONFIG_DIR, preferences=path).load()
    assert settings.app.fps == 45 and settings.app.ui_language == "ta"
    assert not settings.app.visualizer and settings.privacy.offline
    assert settings.language.preference == "tamil" and settings.language.favorites == ("tamil",)


@pytest.mark.parametrize(
    ("width", "height"), [(12, 5), (24, 9), (28, 16), (39, 19), (62, 28), (100, 40)]
)
def test_setup_shaped_slots(width: int, height: int) -> None:
    draft = Welcome.from_settings(Settings(), fresh=False, ui_language="ta")
    frame = draft.frame(width, height, standalone=False)
    assert frame.labels
    occupied = set()
    for row, label in [*frame.labels.items(), *frame.extra_labels]:
        assert 0 <= label.left < label.left + label.width <= width
        for y in range(row, row + label.rows):
            for x in range(label.left, label.left + label.width):
                assert (x, y) not in occupied
                occupied.add((x, y))
    assert all(0 <= x < width and 0 <= y < height for x, y in frame.clicks)


def test_switch_cancel_save_and_session_override(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = _make_render_service()
    path = tmp_path / "preferences.yaml"
    service._preferences = path
    _send(service, monkeypatch, "il")
    draft = service._menu
    assert draft and draft.ui.code == "ta"
    assert any(
        label.text == TAMIL["SETTINGS"] for label in draft.frame(62, 26, True).labels.values()
    )
    _send(service, monkeypatch, "q")
    assert service._ui == Interface() and not path.exists()
    _send(service, monkeypatch, "i\x1b[C\r")
    assert service._ui == Interface("ta")
    assert set(ConfigLoader._read(path)) == {"app"}
    service._ui = Interface()
    _send(service, monkeypatch, "s\r")
    saved = ConfigLoader(main.CONFIG_DIR, preferences=path).load()
    assert saved.app.ui_language == "ta" and saved.language == Settings().language


@pytest.fixture
def profile(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(main, "USER_CONFIG", tmp_path / "config.yaml")
    monkeypatch.setattr(main, "ASSETS_DIR", tmp_path)
    monkeypatch.setattr(main, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    return tmp_path / "preferences.yaml"


@pytest.mark.parametrize(
    "flags", [["--demo"], ["--private"], ["--skip-setup"], ["--config", "other.yaml"], []]
)
def test_skip_setup(profile: Path, flags: list[str], monkeypatch: pytest.MonkeyPatch) -> None:
    if not flags:
        save_preferences(profile, {"app": {"ui_language": "ta"}})
    monkeypatch.setattr(main, "run_setup", lambda *a, **k: pytest.fail("unexpected setup"))

    class Stub:
        def __init__(self, *args: Any) -> None:
            pass

        def run(self) -> int:
            return 42

    monkeypatch.setattr(main, "CompositionRoot", Stub)
    assert main.main(flags) == 42


@pytest.mark.parametrize("flags", [[], ["--setup"]])
def test_cancel_starts_no_services(
    profile: Path, flags: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def cancel(screen: Any, draft: Welcome, path: Path, *, standalone: bool) -> bool:
        assert path == profile and standalone == bool(flags)
        assert draft.handle("\x1b") == "cancel"
        return False

    monkeypatch.setattr(main, "run_setup", cancel)
    monkeypatch.setattr(main, "CompositionRoot", lambda *a: pytest.fail("unexpected services"))
    assert main.main(flags) == 0 and not profile.exists() and not main.CACHE_DIR.exists()


def test_first_start_picks_up_saved_settings(
    profile: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def accept(screen: Any, draft: Welcome, path: Path, *, standalone: bool) -> bool:
        assert not standalone and not draft.online and not draft.visualizer
        for key in ("right", "down", "down", "right", "down", "right"):
            draft.handle(key)
        assert not draft.online and not draft.visualizer
        save_preferences(path, draft.data())
        return True

    class Stub:
        def __init__(self, settings: Settings, *args: Any) -> None:
            assert settings.app.ui_language == "ta"
            assert settings.privacy.offline == Settings().privacy.offline
            assert settings.app.visualizer == Settings().app.visualizer

        def run(self) -> int:
            return 42

    monkeypatch.setattr(main, "CompositionRoot", Stub)
    monkeypatch.setattr(main, "run_setup", accept)
    assert main.main(["--offline", "--no-visualizer", "--ui-language", "en"]) == 42
    assert profile.exists()


@pytest.mark.parametrize("flag", ["--private", "--demo", "--check", "--skip-setup", "--waybar"])
def test_incompatible_modes(flag: str) -> None:
    with pytest.raises(SystemExit):
        main._parse_args(["--setup", flag])


@pytest.mark.parametrize("width", [20, 22, 24, 26, 27, 28, 62])
@pytest.mark.parametrize("keys", ["s", "s/", "g", "e", "se", "ee"])
def test_translated_footer_and_click_targets(
    width: int, keys: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tests.test_accessibility import _text

    service = _make_render_service()
    service._ui = Interface("ta")
    service._preferences = tmp_path / "preferences.yaml"
    _send(service, monkeypatch, keys)
    assert service._menu
    frame = service._menu.frame(width, 12, True)
    footer = _text(frame).splitlines()[-1]
    assert "Disabled" not in _text(frame)
    assert "…" not in footer
    assert not any(word in footer for word in ("Save", "Apply", "Set", "Use", "Choose"))
    for action in ("\r", "\x1b"):
        cols = [x for (x, y), key in frame.clicks.items() if y == 11 and key == action]
        assert cols and cols == list(range(min(cols), max(cols) + 1))
        button = "".join(cell.char for x in cols if (cell := frame.cells[11][x]) is not None)
        if action == "\r":
            assert any("\u0b80" <= ch <= "\u0bff" for ch in button)
        else:
            assert button.startswith("Esc")


def test_first_widget_can_close_during_setup(
    profile: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import socket

    from wrappers.widget import listen, toggle

    monkeypatch.setenv("WAYLAND_DISPLAY", profile.parent.name)

    def cancel(*args: Any, listener: socket.socket, **kwargs: Any) -> bool:
        toggle([], open_only=True)
        assert listener.recv(16) == b"ping"
        toggle([])
        assert listener.recv(16) == b"quit"
        return False

    monkeypatch.setattr(main, "run_setup", cancel)
    assert main.main(["--widget"]) == 0
    assert not profile.exists()
    with listen() as original:
        assert main.main(["--widget"]) == 0
        assert original.fileno() >= 0
