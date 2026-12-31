"""Read colors from the Kitty theme produced by Wallust."""

import os
import re
from dataclasses import replace
from pathlib import Path

from config.paths import config_home
from theme.model import Theme
from utils.errors import ConfigError


def palette_path() -> Path:
    override = os.environ.get("ISAI_PALETTE") or os.environ.get("MUSIC_AESTHETIC_PALETTE")
    if override:
        return Path(override).expanduser()
    config = config_home()
    classic = config / "kitty/kitty-themes/01-Wallust.conf"
    kooldots = config / "hypr/UserConfigs/kitty-themes/01-Wallust.conf"
    if kooldots.is_file() and (
        not classic.is_file() or (config / "hypr/lua/user_overrides.lua").is_file()
    ):
        return kooldots
    return classic


def apply_wallust(theme: Theme, accent: str | None) -> Theme:
    path = palette_path()
    try:
        data = path.read_text()
    except (OSError, UnicodeError) as exc:
        raise ConfigError(f"Cannot read Wallust palette {path}") from exc
    colors = dict(re.findall(r"(?m)^[ \t]*(\w+)[ \t]+(#[0-9a-fA-F]{6})\b", data))
    if not {"background", "foreground"} <= colors.keys():
        raise ConfigError(f"Missing foreground or background in {path}")
    fg, bg = colors["foreground"], colors["background"]
    highlight = accent or colors.get("color14", colors.get("color6", fg))
    palette = replace(
        theme.palette,
        background=bg,
        text=fg,
        accent=highlight,
        glow=highlight,
        progress_fg=highlight,
        progress_bg=colors.get("color4", theme.palette.progress_bg),
        highlight_bg=bg,
        dim=colors.get("color7", fg),
        border=colors.get("color8", fg),
    )
    return replace(theme, palette=palette, fixed_colors=True)
