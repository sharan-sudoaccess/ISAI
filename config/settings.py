"""Typed configuration dataclasses parsed from YAML.

Immutable and frozen so config can be shared across threads safely.
"""

from __future__ import annotations

import math
import re
from dataclasses import asdict, dataclass, fields
from typing import Any

from config.languages import LANGUAGES
from utils.errors import ConfigError

VISUAL_OPTIONS = {
    "view": ("auto", "fullscreen", "minimal", "compact", "lyrics"),
    "spectrum": ("bars", "mirror", "dots", "wave"),
    "motion": ("cinematic", "subtle", "off"),
    "contrast": ("normal", "high"),
    "background": ("auto", "aurora", "tides", "solid"),
}


@dataclass(frozen=True, slots=True)
class VisualConfig:
    view: str = "auto"
    spectrum: str = "bars"
    motion: str = "cinematic"
    contrast: str = "normal"
    background: str = "auto"


LANGUAGE_OPTIONS = {
    "preference": tuple(LANGUAGES),
    "engine": ("auto", "pango", "legacy", "text"),
    "font": ("sans", "serif", "system"),
    "weight": ("regular", "semibold", "bold"),
    "spacing": ("compact", "normal", "relaxed"),
    "wrap": ("smart", "fit"),
    "version": ("original", "romanized", "translation"),
    "direction": ("auto", "ltr", "rtl"),
}


@dataclass(frozen=True, slots=True)
class AppConfig:
    """Application-wide runtime settings."""

    fps: int = 60
    animation_speed: float = 1.0
    transparency: float = 0.25
    visualizer: bool = True
    lyric_delay_ms: int = 0
    player: str = "auto"
    lyric_scale: float = 1.0
    karaoke: bool = True
    ui_language: str = "en"

    @property
    def tamil_scale(self) -> float:
        """Compatibility with the previous Tamil-only size option."""
        return self.lyric_scale


@dataclass(frozen=True, slots=True)
class ThemeConfig:
    """Theme selection settings."""

    name: str = "spotify"
    accent: str | None = None
    favorites: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ProviderConfig:
    """Lyrics provider order and transport settings."""

    order: tuple[str, ...] = ("lrclib", "kugou", "netease", "qq", "musixmatch")
    timeout_seconds: float = 8.0


@dataclass(frozen=True, slots=True)
class LanguageConfig:
    """Language preference for lyrics selection."""

    preference: str = "original"
    engine: str = "auto"
    font: str = "sans"
    weight: str = "bold"
    spacing: str = "normal"
    wrap: str = "smart"
    version: str = "original"
    direction: str = "auto"
    favorites: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class PrivacyConfig:
    offline: bool = False
    remote_artwork: bool = True


@dataclass(frozen=True, slots=True)
class CacheConfig:
    """Cache behaviour settings."""

    enabled: bool = True
    ttl_days: int = 30


@dataclass(frozen=True, slots=True)
class ArtworkConfig:
    """Album art rendering settings."""

    show: bool = True
    blur_radius: float = 40.0
    gradient: bool = True
    size: int = 384
    adaptive: bool = True


@dataclass(frozen=True, slots=True)
class Settings:
    """Root configuration object."""

    app: AppConfig = AppConfig()
    theme: ThemeConfig = ThemeConfig()
    providers: ProviderConfig = ProviderConfig()
    language: LanguageConfig = LanguageConfig()
    privacy: PrivacyConfig = PrivacyConfig()
    cache: CacheConfig = CacheConfig()
    artwork: ArtworkConfig = ArtworkConfig()
    visuals: VisualConfig = VisualConfig()

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Settings:
        """Build a Settings from a nested dict, merging per-section."""
        defaults = cls()
        sections = {f.name: getattr(defaults, f.name) for f in fields(cls)}
        for name, section in data.items():
            if name not in sections:
                raise ConfigError(f"unknown config section: {name!r}")
            if not isinstance(section, dict):
                raise ConfigError(f"config section {name!r} must be a mapping")
            current = asdict(sections[name])
            if name == "app" and "tamil_scale" in section:
                section = dict(section)
                section.setdefault("lyric_scale", section.pop("tamil_scale"))
            for key, value in section.items():
                if key not in current:
                    raise ConfigError(f"unknown setting {name}.{key}")
                # YAML 1.1 reads unquoted off as False.
                if name == "visuals" and key == "motion" and value is False:
                    value = "off"
                default = current[key]
                if isinstance(default, tuple):
                    if not isinstance(value, (list, tuple)) or not all(
                        isinstance(v, str) for v in value
                    ):
                        raise ConfigError(f"{name}.{key} must be a list of names")
                    value = tuple(value)
                elif isinstance(default, float):
                    if type(value) not in (int, float) or not math.isfinite(value):
                        raise ConfigError(f"{name}.{key} must be a finite number")
                elif default is not None and type(value) is not type(default):
                    raise ConfigError(f"invalid type for {name}.{key}")
                current[key] = value
            sections[name] = sections[name].__class__(**current)
        return cls(**sections)

    def to_dict(self) -> dict[str, Any]:
        """Serialize to a nested dict (useful for validation output)."""
        return asdict(self)


def player_name(value: str) -> str:
    """Accept one MPRIS player or instance, never playerctl lists or wildcards."""
    if (
        not re.fullmatch(r"[A-Za-z_-][A-Za-z0-9_-]*(?:\.[A-Za-z_-][A-Za-z0-9_-]*)*", value)
        or value.startswith("org.mpris.MediaPlayer2.")
        or len(value) > 232
    ):
        raise ValueError("use one player name from playerctl -l, or auto")
    return value


def validate_settings(settings: Settings) -> None:
    """Validate semantic constraints; raise ConfigError on violation."""
    from providers.factory import available_names

    try:
        player_name(settings.app.player)
    except ValueError as exc:
        raise ConfigError(f"app.player: {exc}") from exc
    unknown = set(settings.providers.order) - available_names()
    if unknown:
        raise ConfigError(f"unknown provider(s): {sorted(unknown)}")
    pinned = settings.theme.favorites
    if len(set(pinned)) != len(pinned) or any(
        not name.strip() or not name.isprintable() or "/" in name for name in pinned
    ):
        raise ConfigError("theme.favorites must be distinct theme names")
    accent = settings.theme.accent
    if accent is not None and (
        not isinstance(accent, str) or not re.fullmatch("#[0-9a-fA-F]{6}", accent)
    ):
        raise ConfigError("theme.accent must be #RRGGBB")
    if not 1 <= settings.artwork.size <= 2048 or settings.artwork.blur_radius < 0:
        raise ConfigError("invalid artwork size or blur radius")
    from config.interface import INTERFACES

    if settings.app.ui_language not in INTERFACES:
        raise ConfigError("app.ui_language must be one of " + ", ".join(INTERFACES))
    if not 10 <= settings.app.fps <= 240:
        raise ConfigError(f"app.fps out of range (10..240): {settings.app.fps}")
    if not -10000 <= settings.app.lyric_delay_ms <= 10000:
        raise ConfigError("app.lyric_delay_ms must be in [-10000,10000]")
    if not 0.7 <= settings.app.lyric_scale <= 1.4:
        raise ConfigError("app.lyric_scale must be in [0.7,1.4]")
    if settings.app.animation_speed <= 0:
        raise ConfigError(f"app.animation_speed must be positive: {settings.app.animation_speed}")
    if not 0.0 <= settings.app.transparency <= 1.0:
        raise ConfigError(f"app.transparency must be in [0,1]: {settings.app.transparency}")
    if settings.providers.timeout_seconds <= 0:
        raise ConfigError(
            f"providers.timeout_seconds must be positive: {settings.providers.timeout_seconds}"
        )
    if len(set(settings.providers.order)) != len(settings.providers.order):
        raise ConfigError("providers.order must contain distinct names")
    favorites = settings.language.favorites
    if len(set(favorites)) != len(favorites) or any(
        name not in LANGUAGES or name == "original" for name in favorites
    ):
        raise ConfigError("language.favorites must contain distinct language presets")
    for key, choices in VISUAL_OPTIONS.items():
        if getattr(settings.visuals, key) not in choices:
            raise ConfigError(f"visuals.{key} must be one of {choices}")
    for key, values in LANGUAGE_OPTIONS.items():
        if getattr(settings.language, key) not in values:
            raise ConfigError(f"language.{key} must be one of {values}")
    if settings.cache.ttl_days <= 0:
        raise ConfigError(f"cache.ttl_days must be positive: {settings.cache.ttl_days}")
