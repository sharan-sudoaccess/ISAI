"""Built-in themes.

Each entry maps a name to palette/behavior config. New themes are added here
(one dict) or as YAML in ``~/.config/music-aesthetic/themes/``, then registered in
``ThemeFactory``.
"""

from __future__ import annotations

from theme.model import AnimConfig, Palette, ProgressBarStyle, Theme

_THEME_PALETTES: dict[str, dict[str, str]] = {
    "spotify": {
        "accent": "#1DB954",
        "background": "#121212",
        "text": "#FFFFFF",
        "dim": "#6a6a6a",
        "highlight_bg": "#1f1f1f",
        "progress_fg": "#1DB954",
        "progress_bg": "#3a3d42",
        "glow": "#1DB954",
        "error": "#F15E5E",
        "border": "#2a2a2a",
    },
    "apple-music": {
        "accent": "#FA2D48",
        "background": "#16161d",
        "text": "#FFFFFF",
        "dim": "#8e8e98",
        "highlight_bg": "#24242e",
        "progress_fg": "#FA2D48",
        "progress_bg": "#3a3a44",
        "glow": "#FA2D48",
        "error": "#FF453A",
        "border": "#2a2a33",
    },
    "catppuccin": {
        "accent": "#89b4fa",
        "background": "#1e1e2e",
        "text": "#cdd6f4",
        "dim": "#6c7086",
        "highlight_bg": "#313244",
        "progress_fg": "#a6e3a1",
        "progress_bg": "#45475a",
        "glow": "#89b4fa",
        "error": "#f38ba8",
        "border": "#45475a",
    },
    "tokyo-night": {
        "accent": "#7aa2f7",
        "background": "#1a1b26",
        "text": "#c0caf5",
        "dim": "#565f89",
        "highlight_bg": "#24283b",
        "progress_fg": "#7dcfff",
        "progress_bg": "#414868",
        "glow": "#7aa2f7",
        "error": "#f7768e",
        "border": "#414868",
    },
    "gruvbox": {
        "accent": "#b8bb26",
        "background": "#282828",
        "text": "#ebdbb2",
        "dim": "#928374",
        "highlight_bg": "#3c3836",
        "progress_fg": "#fabd2f",
        "progress_bg": "#504945",
        "glow": "#b8bb26",
        "error": "#fb4934",
        "border": "#504945",
    },
    "nord": {
        "accent": "#88c0d0",
        "background": "#2e3440",
        "text": "#eceff4",
        "dim": "#616e88",
        "highlight_bg": "#3b4252",
        "progress_fg": "#8fbcbb",
        "progress_bg": "#434c5e",
        "glow": "#88c0d0",
        "error": "#bf616a",
        "border": "#434c5e",
    },
    "dracula": {
        "accent": "#bd93f9",
        "background": "#282a36",
        "text": "#f8f8f2",
        "dim": "#6272a4",
        "highlight_bg": "#343746",
        "progress_fg": "#50fa7b",
        "progress_bg": "#44475a",
        "glow": "#bd93f9",
        "error": "#ff5555",
        "border": "#44475a",
    },
    "minimal": {
        "accent": "#00e5ff",
        "background": "#000000",
        "text": "#ffffff",
        "dim": "#555555",
        "highlight_bg": "#111111",
        "progress_fg": "#00e5ff",
        "progress_bg": "#222222",
        "glow": "#00e5ff",
        "error": "#ff5555",
        "border": "#1a1a1a",
    },
}

_ANIMATIONS: dict[str, dict[str, object]] = {
    "spotify": {"fade_ms": 350, "glow_ms": 500, "pulse_ms": 1200, "easing": "ease_out"},
    "apple-music": {"fade_ms": 450, "slide_ms": 320, "glow_ms": 650, "easing": "ease_in_out"},
    "catppuccin": {"fade_ms": 400, "glow_ms": 600, "pulse_ms": 1400, "easing": "ease_in_out"},
    "tokyo-night": {"fade_ms": 380, "glow_ms": 550, "slide_ms": 280, "easing": "ease_in"},
    "gruvbox": {"fade_ms": 420, "pulse_ms": 1300, "glow_ms": 700, "easing": "ease_out"},
    "nord": {"fade_ms": 460, "slide_ms": 340, "glow_ms": 640, "easing": "ease_in_out"},
    "dracula": {"fade_ms": 400, "glow_ms": 620, "pulse_ms": 1500, "easing": "ease_in_out"},
    "minimal": {"fade_ms": 300, "slide_ms": 250, "glow_ms": 450, "easing": "ease_in_out"},
}

_PROGRESS_BARS: dict[str, dict[str, str]] = {
    "spotify": {
        "fill_char": "━",
        "empty_char": "─",
        "progress_fg": "#1DB954",
        "progress_bg": "#3a3d42",
    },
    "apple-music": {
        "fill_char": "━",
        "empty_char": "·",
        "progress_fg": "#FA2D48",
        "progress_bg": "#3a3a44",
    },
    "catppuccin": {
        "fill_char": "━",
        "empty_char": "─",
        "progress_fg": "#a6e3a1",
        "progress_bg": "#45475a",
    },
    "tokyo-night": {
        "fill_char": "━",
        "empty_char": "·",
        "progress_fg": "#7dcfff",
        "progress_bg": "#414868",
    },
    "gruvbox": {
        "fill_char": "━",
        "empty_char": "─",
        "progress_fg": "#fabd2f",
        "progress_bg": "#504945",
    },
    "nord": {
        "fill_char": "━",
        "empty_char": "─",
        "progress_fg": "#8fbcbb",
        "progress_bg": "#434c5e",
    },
    "dracula": {
        "fill_char": "━",
        "empty_char": "─",
        "progress_fg": "#50fa7b",
        "progress_bg": "#44475a",
    },
    "minimal": {
        "fill_char": "━",
        "empty_char": "-",
        "progress_fg": "#00e5ff",
        "progress_bg": "#222222",
    },
}


def _int_value(data: dict[str, object], key: str, default: int) -> int:
    """Read an int from an untyped dict, falling back to ``default``."""
    value = data.get(key, default)
    return value if isinstance(value, int) else default


def _build(name: str) -> Theme:
    palette_data = _THEME_PALETTES[name]
    anim_data = dict(_ANIMATIONS[name])
    anim = AnimConfig(
        speed=1.0,
        fade_ms=_int_value(anim_data, "fade_ms", 400),
        slide_ms=_int_value(anim_data, "slide_ms", 300),
        glow_ms=_int_value(anim_data, "glow_ms", 600),
        pulse_ms=_int_value(anim_data, "pulse_ms", 1200),
        easing=str(anim_data.get("easing", "ease_in_out")),
    )
    bar_data = _PROGRESS_BARS[name]
    bar = ProgressBarStyle(
        fill_char=bar_data["fill_char"],
        empty_char=bar_data["empty_char"],
        fg=bar_data["progress_fg"],
        bg=bar_data["progress_bg"],
        width=0,
    )
    palette = Palette(**palette_data)
    return Theme(name=name, palette=palette, anim=anim, progress_bar=bar)


THEMES: dict[str, Theme] = {name: _build(name) for name in _THEME_PALETTES}
