"""Offline gallery navigation, shaped columns, saved choices and clock-driven backgrounds."""

import io
from dataclasses import replace
from pathlib import Path
from queue import Queue
from unittest.mock import Mock

import pytest
from PIL import Image

from config.languages import LANGUAGES
from config.loader import ConfigLoader
from config.settings import LanguageConfig, Settings, VisualConfig
from main import _parse_args, _with_visuals
from renderer.frame import Frame, ImagePlacement, Style
from renderer.gallery import Gallery
from renderer.widget import widget_frame
from tests.test_accessibility import _text
from tests.test_language_picker import _send
from tests.test_screen import _make_screen
from tests.test_services import _make_render_service
from theme.ambience import SIZE
from theme.backgrounds import PROCEDURAL, background_png
from theme.factory import ThemeFactory
from utils.errors import ConfigError
from utils.log import LogManager
from wrappers.theme import ThemeWrapper


@pytest.fixture
def themes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ThemeWrapper:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("MUSIC_AESTHETIC_PALETTE", str(tmp_path / "colors"))
    return ThemeWrapper(
        ThemeFactory(), tmp_path / "themes", LogManager(tmp_path / "logs", enabled=False)
    )


def test_gallery_draft_and_reload(
    themes: ThemeWrapper, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = _make_render_service()
    service._theme_wrapper = themes
    prefs = tmp_path / "prefs.yaml"
    prefs.write_text("privacy: {offline: true}\nvisuals: {motion: subtle}\n")
    service._preferences = prefs
    loader = ConfigLoader(Path("config"), None, prefs)
    service._reload_config = loader.load
    service._commands = Queue()
    original = service._theme
    _send(service, monkeypatch, "g*lbnp ?")
    assert service._shortcuts and service._commands.empty()
    _send(service, monkeypatch, "?q")
    assert service._theme == original and not service._theme_favorites
    assert service._visuals.background == "auto" and "theme" not in prefs.read_text()
    _send(service, monkeypatch, "g*l*b")
    assert service._menu and service._menu.gallery
    name = service._menu.gallery.selected.name
    assert name != original.name and service._theme == original
    _send(service, monkeypatch, "\r")
    assert service._theme.name == name
    saved = loader.load()
    assert saved.theme.favorites == (original.name, name)
    assert saved.visuals.background == "aurora" and saved.visuals.motion == "subtle"
    assert saved.privacy.offline and "language" not in prefs.read_text()
    _send(service, monkeypatch, "Btr")
    assert service._theme.name == name and service._visuals.background == "aurora"
    _send(service, monkeypatch, "gf")
    assert service._menu.gallery.names == (original.name, name)


def test_nested_gallery_cancel_and_session_copy(
    themes: ThemeWrapper, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = _make_render_service()
    service._theme_wrapper = themes
    _send(service, monkeypatch, "s l*b\r")
    assert service._menu and service._menu.gallery is None
    assert service._menu.favorites and not service._theme_favorites
    _send(service, monkeypatch, "q")
    assert service._theme.name == "spotify" and service._visuals.background == "auto"
    _send(service, monkeypatch, "sel\rg*bb\r\r")
    assert service._theme.name == "spotify-mix" and service._theme.fixed_colors
    assert service._theme_favorites == ("spotify-mix",)
    assert service._visuals.background == "tides"
    assert not (tmp_path / "themes").exists()


def test_malformed_and_missing_themes(themes: ThemeWrapper, tmp_path: Path) -> None:
    folder = tmp_path / "themes"
    folder.mkdir()
    (folder / "broken.yaml").write_text("palette: {text: bad}")
    gallery = Gallery(themes, themes.default(), ("gone", "dracula"), "auto")
    assert gallery.skipped == 1 and "broken" not in gallery.names
    assert gallery.names[0] == "dracula"
    gallery.handle("f")
    assert gallery.selected.name == "dracula" and gallery.filtered
    gallery.handle("*")
    assert gallery.names == gallery.all and gallery.favorites == ("gone",)
    gallery.handle("f")
    assert gallery.error and not gallery.filtered


def test_catalog_scans_once_and_respects_current_accent(
    themes: ThemeWrapper, monkeypatch: pytest.MonkeyPatch
) -> None:
    current = themes.load("spotify", "#FFAA99")
    listing = Mock(wraps=themes.names)
    monkeypatch.setattr(themes, "names", listing)
    gallery = Gallery(themes, current, ("nord", "spotify"), "auto")
    gallery.handle("f")
    gallery.frame(62, 28, LanguageConfig(), VisualConfig(), True)
    assert gallery.selected.palette.accent == "#FFAA99"
    gallery.handle("down")
    assert gallery.selected.name == "nord"
    listing.assert_called_once()


def test_failed_save_retains_gallery(
    themes: ThemeWrapper, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    service = _make_render_service()
    service._theme_wrapper = themes
    service._preferences = tmp_path / "prefs.yaml"
    monkeypatch.setattr("services.render.save_preferences", Mock(side_effect=OSError()))
    _send(service, monkeypatch, "gl*b\r")
    assert service._menu and service._menu.gallery and service._menu.gallery.error
    assert service._theme.name == "spotify" and not service._theme_favorites
    assert service._visuals.background == "auto"


@pytest.mark.parametrize(
    "width,height", [(20, 6), (25, 10), (31, 14), (44, 17), (52, 21), (62, 28), (92, 31), (124, 45)]
)
def test_gallery_resizes_and_all_cards_are_reachable(
    themes: ThemeWrapper, width: int, height: int
) -> None:
    gallery = Gallery(themes, themes.default(), (), "auto")
    seen = set()
    for _ in gallery.all:
        frame = gallery.frame(
            width, height, LanguageConfig(preference="tamil"), VisualConfig(), True, cell=(10, 21)
        )
        assert f"card:{gallery.index}" in frame.clicks.values()
        assert f"star:{gallery.index}" in frame.clicks.values()
        assert all(0 <= x < width and 0 <= y < height for x, y in frame.clicks)
        for y, label in [*frame.labels.items(), *frame.extra_labels]:
            assert 0 <= y <= height - label.rows
            assert 0 <= label.left <= width - label.width
        if width >= 52 and height >= 21:
            assert frame.extra_labels
        seen.add(gallery.selected.name)
        gallery.handle("right")
    assert seen == set(gallery.names)
    gallery.handle("end")
    assert gallery.index == len(gallery.names) - 1
    gallery.handle("home")
    assert gallery.index == 0
    gallery.handle("pagedown")
    assert gallery.index == min(len(gallery.names) - 1, gallery.page)


def test_gallery_clicks(themes: ThemeWrapper, monkeypatch: pytest.MonkeyPatch) -> None:
    service = _make_render_service()
    service._theme_wrapper = themes
    service._layout.resize(62, 28)
    _send(service, monkeypatch, "s")
    for action in ("g", "card:2", "star:2", "f", "b"):
        service._clicks = service._build_frame(0).clicks
        x, y = next(pos for pos, key in service._clicks.items() if key == action)
        _send(service, monkeypatch, f"\x1b[<0;{x + 1};{y + 1}M")
    assert service._menu and service._menu.gallery
    gallery = service._menu.gallery
    assert gallery.names == gallery.favorites == (gallery.selected.name,)
    assert gallery.background == "aurora"


@pytest.mark.parametrize("preset", ["tamil", "arabic", "bengali", "thai", "japanese"])
def test_independent_side_by_side_samples(preset: str, themes: ThemeWrapper) -> None:
    gallery = Gallery(themes, themes.default(), (), "auto")
    frame = gallery.frame(
        62, 28, LanguageConfig(preference=preset), VisualConfig(), True, cell=(10, 21)
    )
    strips = [*frame.labels.items(), *frame.extra_labels]
    for offset in (0, 30):
        caption = "".join(
            label.text
            for y, label in sorted(strips, key=lambda item: item[0])
            if y < 11 and label.left == 3 + offset
        )
        assert caption.replace(" ", "") == LANGUAGES[preset].sample.replace(" ", "")


def test_extra_strip_cleanup(monkeypatch: pytest.MonkeyPatch) -> None:
    screen, out = _make_screen(monkeypatch)
    monkeypatch.setattr("renderer.screen.render_label", lambda label, cell: label.text.encode())
    frame = Frame(40, 10)
    for x in (0, 20):
        frame.label(3, "வணக்கம்", Style(fg="#FFFFFF"), x, x + 19, shaped=True)
    screen.repaint(frame)
    assert len(screen._sent_labels) == 2
    assert out.getvalue().count("a=T") == 2
    frame.clear()
    assert not frame.extra_labels
    screen.repaint(frame)
    assert not screen._sent_labels and "a=d" in out.getvalue()


@pytest.mark.parametrize("style", PROCEDURAL)
def test_generated_background_loops_and_freezes(style: str) -> None:
    palette = ThemeFactory().default().palette
    start = background_png(palette, style, 0, "cinematic")
    with Image.open(io.BytesIO(start)) as image:
        assert image.size == SIZE
        image.verify()
    assert start != background_png(palette, style, 4000, "cinematic")
    assert start == background_png(palette, style, 14400, "cinematic")
    for motion in ("off", "subtle"):
        assert background_png(palette, style, 8000, motion) == start


def test_background_without_cover_and_restrictions(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("KITTY_WINDOW_ID", "1")
    service = _make_render_service()
    service._theme = replace(service._theme, fixed_colors=True)
    assert not service._bg_png
    _send(service, monkeypatch, "B")
    service._clock.update(False, 1200)
    still = service._bg_placement()
    assert still and still == service._bg_placement()
    service._clock.update(False, 4200)
    assert service._bg_placement() != still
    _send(service, monkeypatch, "c")
    assert not service._bg_placement()
    _send(service, monkeypatch, "cB")
    assert service._bg_placement()
    _send(service, monkeypatch, "B")
    assert not service._bg_placement()
    _send(service, monkeypatch, "BB")
    service._no_artwork = True
    assert not service._bg_placement()
    service._no_artwork = False
    monkeypatch.delenv("KITTY_WINDOW_ID")
    monkeypatch.setenv("TERM", "xterm")
    assert not service._bg_placement()


def test_fixed_widget_can_choose_generated_background() -> None:
    theme = replace(ThemeFactory().default(), fixed_colors=True)
    layer = ImagePlacement(b"test", 0, 0, 62, 28)
    for mode in ("auto", "solid", "tides", "aurora"):
        frame = widget_frame(
            62,
            28,
            theme,
            "Song",
            "Artist",
            ["வணக்கம்"],
            0,
            True,
            4300,
            13000,
            "",
            None,
            layer,
            visuals=VisualConfig(background=mode),
        )
        assert bool(frame.background_placement) == (mode in PROCEDURAL)


def test_gallery_high_contrast_and_text_fallback(themes: ThemeWrapper) -> None:
    gallery = Gallery(themes, themes.default(), (), "tides")
    frame = gallery.frame(
        62, 28, LanguageConfig(), VisualConfig(contrast="high"), True, cell=(10, 21)
    )
    assert not frame.background_placement and "High contrast" in _text(frame)
    frame = gallery.frame(62, 28, LanguageConfig(engine="text"), VisualConfig(), True)
    assert not frame.labels and not frame.extra_labels and "Disabled" in _text(frame)


def test_cli_config_and_validation(tmp_path: Path) -> None:
    args = _parse_args(["--background", "tides"])
    assert _with_visuals(Settings(), args).visuals.background == "tides"
    prefs = tmp_path / "prefs.yaml"
    for values in ("[nord, nord]", "[../oops]", "['']"):
        prefs.write_text(f"theme: {{favorites: {values}}}\n")
        with pytest.raises(ConfigError):
            ConfigLoader(Path("config"), None, prefs).load()
