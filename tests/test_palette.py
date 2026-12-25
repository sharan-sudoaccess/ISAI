"""Palette editing, persistence, imports and previews use only disposable paths."""

from dataclasses import replace
from pathlib import Path
from queue import Queue
from unittest.mock import Mock

import pytest

from config.languages import LANGUAGES
from config.loader import ConfigLoader
from config.settings import LanguageConfig, VisualConfig
from main import main
from renderer.frame import ImagePlacement
from renderer.palette import PaletteEditor
from renderer.widget import widget_frame
from tests.test_accessibility import _text
from tests.test_language_picker import _send
from tests.test_services import _make_render_service
from theme.factory import ThemeFactory
from theme.files import write_theme
from utils.errors import ConfigError
from utils.log import LogManager
from wrappers.theme import ThemeWrapper


@pytest.fixture
def themes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ThemeWrapper:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("MUSIC_AESTHETIC_PALETTE", str(tmp_path / "wallust"))
    monkeypatch.setattr("main.ASSETS_DIR", tmp_path)
    monkeypatch.setattr("main.CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr("main.USER_CONFIG", tmp_path / "config.yaml")
    return ThemeWrapper(
        ThemeFactory(), tmp_path / "themes", LogManager(tmp_path / "logs", enabled=False)
    )


@pytest.mark.parametrize("name", ThemeFactory().names())
def test_portable_roundtrip(name: str, themes: ThemeWrapper, tmp_path: Path) -> None:
    theme = themes.load(name)
    out = tmp_path / "snapshot.yaml"
    write_theme(theme, out)
    themes.import_file(out, "copy")
    assert themes.load("copy") == replace(theme, name="copy", fixed_colors=True)
    assert str(tmp_path) not in out.read_text()
    assert themes.load("copy", "#ABCDEF").palette.accent == "#ABCDEF"


def test_bundled_lagoon(themes: ThemeWrapper) -> None:
    assert main(["--import-theme", "examples/lagoon.yaml"]) == 0
    theme = themes.load("lagoon")
    assert theme.fixed_colors and theme.palette.accent == "#82F1D4"
    assert theme.anim.pulse_ms == 1800


def test_theme_cli(
    tmp_path: Path, themes: ThemeWrapper, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "export.yaml"
    assert main(["--theme", "dracula", "--export-theme", str(out)]) == 0
    assert main(["--theme", "nord", "--export-theme", str(out)]) == 1
    assert main(["--import-theme", str(out), "--as", "dusk"]) == 0
    assert themes.load("dusk").palette == themes.load("dracula").palette
    assert main(["--list-themes"]) == 0
    assert "dusk" in capsys.readouterr().out.splitlines()
    for name in ("dusk", "nord", "wallust", "../oops", "", "a" * 41):
        assert main(["--import-theme", str(out), "--as", name]) == 1
    assert not (tmp_path / "oops.yaml").exists()
    assert not (tmp_path / "preferences.yaml").exists()
    assert not (tmp_path / "cache").exists()
    with pytest.raises(SystemExit):
        main(["--private", "--import-theme", str(out)])
    with pytest.raises(SystemExit):
        main(["--check", "--export-theme", str(tmp_path / "new.yaml")])


@pytest.mark.parametrize(
    "text",
    [
        "",
        "[]",
        "version: true\naccent: '#443311'",
        "palette: {accent: BAD}",
        "accent: '#ababab'\nunknown: false",
        "anim: {speed: .nan}",
        "anim: {pulse_ms: false}",
        "anim: {glow_ms: -100}",
        "anim: {easing: fast}",
        "anim: {speed: 0}",
        "bar: {fill_char: '界'}",
        "bar: {empty_char: '\\n'}",
        "palette: {extra: 1}",
        "palette: [1,2,3]",
        "accent: '#112233'\n#" + "x" * 33000,
    ],
    ids=lambda text: text[:32],
)
def test_invalid_theme_cannot_install(text: str, themes: ThemeWrapper, tmp_path: Path) -> None:
    path = tmp_path / "bad.yaml"
    path.write_text(text)
    with pytest.raises(ConfigError):
        themes.import_file(path, "bad")
    assert not (tmp_path / "themes").exists()


def test_wallust_snapshot_has_no_external_dependency(themes: ThemeWrapper, tmp_path: Path) -> None:
    path = tmp_path / "wallust"
    path.write_text("foreground #FFFFFF\nbackground #28304D\ncolor14 #FDA677\n")
    out = tmp_path / "evening.yaml"
    assert main(["--theme", "wallust", "--export-theme", str(out)]) == 0
    path.unlink()
    assert main(["--import-theme", str(out)]) == 0
    assert themes.load("evening").palette.accent == "#FDA677"


def test_editor_apply_cancel_and_reload(
    themes: ThemeWrapper, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = _make_render_service()
    service._theme_wrapper = themes
    prefs = tmp_path / "preferences.yaml"
    prefs.write_text("privacy: {offline: true}\n")
    service._preferences = prefs
    service._commands = Queue()
    service._language = LanguageConfig(preference="tamil")
    old = service._theme
    _send(service, monkeypatch, "eeaabbcc")
    frame = service._build_frame(0)
    assert any(
        label.color == "#AABBCC" and label.text == LANGUAGES["tamil"].sample
        for label in frame.labels.values()
    )
    assert service._theme == old
    _send(service, monkeypatch, "\rq")
    assert service._theme == old and not (tmp_path / "themes").exists()
    _send(service, monkeypatch, "e#ffcaca\rncoral\r\r")
    assert service._commands.empty()
    assert service._theme.palette.accent == "#FFCACA"
    assert themes.load("coral") == service._theme
    assert "language" not in prefs.read_text()
    loader = ConfigLoader(Path("config"), None, prefs)
    assert loader.load().privacy.offline and loader.load().theme.name == "coral"
    service._reload_config = loader.load
    _send(service, monkeypatch, "tr")
    assert service._theme == themes.load("coral")
    assert themes.load(old.name) == old


def test_session_editor_and_nested_drafts(
    themes: ThemeWrapper, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = _make_render_service()
    service._theme_wrapper = themes
    _send(service, monkeypatch, "sel\r")
    assert service._menu and service._menu.copy and service._menu.editor is None
    _send(service, monkeypatch, "q")
    assert "spotify-mix" not in themes.names()
    _send(service, monkeypatch, "sel\r\r")
    assert service._theme == themes.load("spotify-mix")
    assert themes.suggest_name("spotify") == "spotify-mix-2"
    assert not (tmp_path / "themes").exists()


def test_rollback_and_collision(
    themes: ThemeWrapper, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = _make_render_service()
    service._theme_wrapper = themes
    service._preferences = tmp_path / "prefs.yaml"
    mock = Mock(side_effect=OSError("full"))
    monkeypatch.setattr("services.render.save_preferences", mock)
    _send(service, monkeypatch, "ennord\r\r")
    assert service._menu and service._menu.editor and "taken" in service._menu.editor.error
    mock.assert_not_called()
    _send(service, monkeypatch, "nwater\r\r")
    mock.assert_called_once()
    assert service._menu.editor.error
    assert service._theme.name == "spotify" and "water" not in themes.names()


@pytest.mark.parametrize(
    "width,height", [(20, 6), (25, 10), (28, 16), (42, 19), (62, 28), (120, 40)]
)
def test_every_role_visible(width: int, height: int) -> None:
    editor = PaletteEditor(ThemeFactory().default(), "mix")
    for _ in range(10):
        frame = editor.frame(width, height, LanguageConfig(), True, False)
        assert getattr(editor.palette, editor.role).upper() in _text(frame)
        assert {"left", "right", "e"} <= set(frame.clicks.values())
        assert all(0 <= x < width and 0 <= y < height for x, y in frame.clicks)
        editor.handle("down")


@pytest.mark.parametrize("width", [44, 62, 80, 120])
def test_palette_shortcut_does_not_cover_title(width: int, monkeypatch: pytest.MonkeyPatch) -> None:
    service = _make_render_service()
    service._layout.resize(width, 28)
    _send(service, monkeypatch, "s")
    frame = service._build_frame(0)
    assert "SETTINGS    e  Palette" in _text(frame)
    service._clicks = frame.clicks
    x, y = next(pos for pos, key in frame.clicks.items() if key == "e")
    _send(service, monkeypatch, f"\x1b[<0;{x + 1};{y + 1}M")
    assert service._menu and service._menu.editor


def test_reset_warning_and_mouse() -> None:
    old = ThemeFactory().default()
    editor = PaletteEditor(old, "mix")
    editor.handle("color:1")
    editor.handle("swatch:3")
    assert editor.palette.background != old.palette.background
    editor.handle("r")
    assert editor.palette == old.palette
    for key in "ke1212\r":
        editor.handle(key)
    assert editor.error
    for key in "12\r":
        editor.handle(key)
    assert "Low contrast" in _text(editor.frame(62, 28, LanguageConfig(), True, False))
    editor.handle("R")
    assert editor.palette == old.palette


def test_widget_keeps_palette_under_art_and_contrast() -> None:
    theme = PaletteEditor(ThemeFactory().default(), "mix").result()
    for contrast, expected in (("normal", theme.palette.accent), ("high", "#FFEA66")):
        frame = widget_frame(
            62,
            28,
            theme,
            "Title",
            "Artist",
            ["தமிழ்"],
            0,
            False,
            123,
            3000,
            "",
            b"cover",
            ImagePlacement(b"bg", 0, 0, 62, 28),
            accent="#000001",
            visuals=VisualConfig(contrast=contrast),
        )
        assert frame.artwork_placement and frame.background_placement is None
        assert any(label.color.upper() == expected for label in frame.labels.values())
