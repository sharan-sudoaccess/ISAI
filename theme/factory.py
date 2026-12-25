"""Factory for themes, with accent-color override support."""

from __future__ import annotations

from dataclasses import replace

from theme.model import Theme
from theme.themes import THEMES


class ThemeFactory:
    """Create themes by name; supports accent overrides."""

    def names(self) -> list[str]:
        """All registered theme names."""
        return sorted(THEMES)

    def create(self, name: str, accent: str | None = None) -> Theme:
        """Return the theme ``name`` with an optional accent override."""
        try:
            theme = THEMES[name]
        except KeyError as exc:
            raise ValueError(
                f"unknown theme {name!r}; available: {', '.join(self.names())}"
            ) from exc
        if accent is None:
            return theme
        palette = replace(theme.palette, accent=accent, glow=accent, progress_fg=accent)
        return replace(theme, palette=palette)

    def default(self) -> Theme:
        """Return the default theme (spotify)."""
        return THEMES["spotify"]
