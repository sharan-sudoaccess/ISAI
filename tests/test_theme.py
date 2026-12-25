"""Tests for the ThemeWrapper user-override merging."""

from pathlib import Path

import pytest

from theme.factory import ThemeFactory
from utils.errors import ConfigError
from utils.log import LogManager
from wrappers.theme import ThemeWrapper


def _log() -> LogManager:
    return LogManager(Path("/tmp/ma_test_logs"), console=False)


def test_load_builtin() -> None:
    wrapper = ThemeWrapper(ThemeFactory(), Path("/nonexistent"), _log())
    theme = wrapper.load("dracula")
    assert theme.name == "dracula"
    assert theme.palette.accent == "#bd93f9"


def test_user_override_palette(tmp_path: Path) -> None:
    (tmp_path / "dracula.yaml").write_text(
        "palette:\n  accent: '#00ff00'\n  text: '#ff0000'\n",
        encoding="utf-8",
    )
    wrapper = ThemeWrapper(ThemeFactory(), tmp_path, _log())
    theme = wrapper.load("dracula")
    assert theme.palette.accent == "#00ff00"
    assert theme.palette.text == "#ff0000"
    assert theme.palette.background == "#282a36"  # untouched


def test_user_override_accent_shortcut(tmp_path: Path) -> None:
    (tmp_path / "spotify.yaml").write_text("accent: '#0000ff'\n", encoding="utf-8")
    wrapper = ThemeWrapper(ThemeFactory(), tmp_path, _log())
    theme = wrapper.load("spotify")
    assert theme.palette.accent == "#0000ff"
    assert theme.palette.glow == "#0000ff"
    assert theme.palette.progress_fg == "#0000ff"


def test_names_include_user_files(tmp_path: Path) -> None:
    (tmp_path / "custom.yaml").write_text("palette:\n  accent: '#fff'\n", encoding="utf-8")
    wrapper = ThemeWrapper(ThemeFactory(), tmp_path, _log())
    assert "custom" in wrapper.names()
    assert "nord" in wrapper.names()


def test_invalid_user_theme_raises(tmp_path: Path) -> None:
    (tmp_path / "nord.yaml").write_text("not: [valid: yaml", encoding="utf-8")
    wrapper = ThemeWrapper(ThemeFactory(), tmp_path, _log())
    with pytest.raises(ConfigError):
        wrapper.load("nord")
