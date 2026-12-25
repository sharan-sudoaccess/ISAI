"""Combine built-ins, Wallust, local YAML and in-memory theme drafts."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from theme.factory import ThemeFactory
from theme.files import read_theme, valid_name, with_accent, write_theme
from theme.model import Theme
from theme.wallust import apply_wallust, palette_path
from utils.errors import ConfigError
from utils.log import LogManager


class ThemeWrapper:
    """Theme source combining built-ins and user-defined overrides."""

    def __init__(self, factory: ThemeFactory, user_dir: Path, log: LogManager) -> None:
        self._factory = factory
        self._user_dir = Path(user_dir)
        self._log = log.child("theme")
        self._session: dict[str, Theme] = {}

    def names(self) -> list[str]:
        names = set(self._factory.names()) | self._session.keys()
        if palette_path().is_file():
            names.add("wallust")
        if self._user_dir.is_dir():
            names.update(
                path.stem
                for path in self._user_dir.glob("*.yaml")
                if path.stem != "defaults" and path.stem.isprintable() and path.is_file()
            )
        return sorted(names)

    def load(self, name: str, accent: str | None = None) -> Theme:
        if not isinstance(name, str) or name not in self.names():
            raise ConfigError(f"unknown theme {name!r}")
        return self._resolve(name, accent)

    def catalog(self) -> tuple[dict[str, Theme], int]:
        """Read the directory once per gallery visit, ignoring invalid entries."""
        entries = {}
        skipped = 0
        for name in self.names():
            try:
                entries[name] = self._resolve(name, None)
            except (ConfigError, ValueError):
                skipped += 1
        return entries, skipped

    def _resolve(self, name: str, accent: str | None) -> Theme:
        if name in self._session:
            return with_accent(self._session[name], accent)
        theme = self._factory.create(name if name in self._factory.names() else "spotify")
        theme = replace(theme, name=name)
        if name == "wallust":
            theme = apply_wallust(theme, None)
        user_path = self._user_dir / f"{name}.yaml"
        if user_path.is_file():
            theme = read_theme(user_path, theme)
        return with_accent(theme, accent)

    def default(self, accent: str | None = None) -> Theme:
        return self.load("spotify", accent)

    def suggest_name(self, source: str) -> str:
        names = self.names()
        base = source[:30] if valid_name(source[:30]) else "custom"
        name = f"{base}-mix"
        number = 2
        while name in names:
            name = f"{base}-mix-{number}"
            number += 1
        return name

    def check_name(self, name: str) -> None:
        if not valid_name(name):
            raise ConfigError("Choose a simple name (1–40 letters, digits, - or _)")
        if name in self.names():
            raise ConfigError("Name taken, choose another")

    def save_copy(self, theme: Theme, *, session: bool = False) -> Path | None:
        self.check_name(theme.name)
        if session:
            self._session[theme.name] = theme
            return None
        self._user_dir.mkdir(parents=True, exist_ok=True)
        path = self._user_dir / f"{theme.name}.yaml"
        write_theme(theme, path)
        return path

    def import_file(self, path: Path, name: str) -> None:
        self.check_name(name)
        theme = read_theme(path, replace(self._factory.default(), name=name))
        self.save_copy(theme)
