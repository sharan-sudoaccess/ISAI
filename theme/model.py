"""Theme domain model.

Themes are immutable value objects consumed by the renderer and animation
engine. They carry every visual decision: palette, font, animation timing,
and progress-bar styling.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace


@dataclass(frozen=True, slots=True)
class Palette:
    """Color palette for a theme. Colors are hex strings like ``#1DB954``."""

    accent: str
    background: str
    text: str
    dim: str
    highlight_bg: str
    progress_fg: str
    progress_bg: str
    glow: str
    error: str
    border: str


@dataclass(frozen=True, slots=True)
class FontStyle:
    """Font display properties (used for branding and layout hints)."""

    name: str = "monospace"
    size: int = 12
    bold: bool = False
    italic: bool = False


@dataclass(frozen=True, slots=True)
class AnimConfig:
    """Timing parameters for the animation engine, in milliseconds."""

    speed: float = 1.0
    fade_ms: int = 400
    slide_ms: int = 300
    glow_ms: int = 600
    pulse_ms: int = 1200
    easing: str = "ease_in_out"


@dataclass(frozen=True, slots=True)
class ProgressBarStyle:
    """Rendering style for the track progress bar."""

    fill_char: str = "━"
    empty_char: str = "─"
    fg: str = "#1DB954"
    bg: str = "#3a3d42"
    width: int = 0  # 0 = fill the available width


@dataclass(frozen=True, slots=True)
class Theme:
    """A complete visual theme."""

    name: str
    palette: Palette
    font: FontStyle = field(default_factory=FontStyle)
    anim: AnimConfig = field(default_factory=AnimConfig)
    progress_bar: ProgressBarStyle = field(default_factory=ProgressBarStyle)
    blur: bool = True
    transparency: float = 0.25
    fixed_colors: bool = False

    @property
    def high_contrast(self) -> bool:
        return self.palette is _HIGH_CONTRAST


_HIGH_CONTRAST = Palette(
    accent="#FFEA66",
    background="#000000",
    text="#FFFFFF",
    dim="#C4CCDA",
    highlight_bg="#000000",
    progress_fg="#FFEA66",
    progress_bg="#9098AB",
    glow="#FFEA66",
    error="#FF9898",
    border="#FFFFFF",
)


def display_theme(theme: Theme, contrast: str) -> Theme:
    """Keep the selected palette intact while the contrast override is active."""
    return replace(theme, palette=_HIGH_CONTRAST) if contrast == "high" else theme
