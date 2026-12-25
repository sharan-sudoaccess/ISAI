"""YAML configuration loader with defaults merging and validation."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

import yaml

from config.settings import Settings, validate_settings
from utils.errors import ConfigError

_safe_load: Callable[..., Any] | None

try:
    from yaml import safe_load as _safe_load
except ImportError:  # pragma: no cover
    _safe_load = None


class ConfigLoader:
    """Load, merge, and validate configuration from YAML files."""

    def __init__(
        self,
        repo_config_dir: Path,
        user_config: Path | None = None,
        preferences: Path | None = None,
    ) -> None:
        self._repo_config_dir = Path(repo_config_dir)
        self._user_config = user_config
        self._preferences = preferences

    def load(self) -> Settings:
        """Load defaults, overlay the user file (if any), and validate."""
        defaults = self._read(self._repo_config_dir / "defaults.yaml")
        data = dict(defaults)
        for path in (self._user_config, self._preferences):
            if path is None or not path.exists():
                continue
            user = self._read(path)
            for name, section in user.items():
                if name == "app" and isinstance(section, dict) and "tamil_scale" in section:
                    section.setdefault("lyric_scale", section.pop("tamil_scale"))
                if isinstance(section, dict) and name in data:
                    data[name].update(section)
                else:
                    data[name] = section
        settings = Settings.from_dict(data)
        validate_settings(settings)
        return settings

    def reload(self) -> Settings:
        """Re-read configuration (same paths) and return fresh Settings."""
        return self.load()

    @staticmethod
    def _read(path: Path) -> dict[str, Any]:
        loader = _safe_load
        if loader is None:
            raise ConfigError("PyYAML is required but not installed (pip install PyYAML)")
        try:
            with path.open("r", encoding="utf-8") as handle:
                data = loader(handle)
                if data is None:
                    data = {}
        except (OSError, UnicodeError) as exc:
            raise ConfigError(f"cannot read config file {path}: {exc}") from exc
        except yaml.YAMLError as exc:
            raise ConfigError(f"invalid YAML in {path}: {exc}") from exc
        if not isinstance(data, dict):
            raise ConfigError(f"config file {path} must contain a mapping")
        return data


def save_language_preference(path: Path, name: str, favorites: tuple[str, ...]) -> None:
    """Quick selection must not persist unrelated session overrides."""
    data = ConfigLoader._read(path) if path.exists() else {}
    section = data.setdefault("language", {})
    if not isinstance(section, dict):
        raise ConfigError("Invalid language preferences")
    section["preference"] = name
    section["favorites"] = list(favorites)
    save_preferences(path, data)


def save_preferences(path: Path, data: dict[str, Any]) -> None:
    """Atomically save only menu options, leaving the hand-edited config intact."""
    if path.exists():
        saved = ConfigLoader._read(path)
        for section, changes in data.items():
            existing = saved.setdefault(section, {})
            if not isinstance(existing, dict) or not isinstance(changes, dict):
                raise ConfigError(f"Invalid {section} preferences")
            existing.update(changes)
        data = saved
    validate_settings(Settings.from_dict(data))
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        try:
            yaml.safe_dump(data, handle)
            handle.flush()
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)
