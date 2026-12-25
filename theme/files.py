"""Read partial user overrides and exchange complete portable theme snapshots."""

import math
import re
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any

import yaml

from animations.easing import Easing
from theme.model import Theme
from utils.errors import ConfigError
from utils.text import char_width

_LIMIT = 32768


def valid_name(name: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,39}", name)) and name not in {
        "defaults",
        "wallust",
    }


def with_accent(theme: Theme, accent: str | None) -> Theme:
    if not accent:
        return theme
    return replace(
        theme, palette=replace(theme.palette, accent=accent, progress_fg=accent, glow=accent)
    )


def _section(data: dict[str, Any], key: str, defaults: dict[str, Any]) -> dict[str, Any]:
    values = data.get(key, {})
    if not isinstance(values, dict) or values.keys() - defaults.keys():
        raise ConfigError(f"Invalid theme section or unknown field in {key}")
    return {**defaults, **values}


def read_theme(path: Path, base: Theme) -> Theme:
    """Validate all values before they reach the terminal or animation engine."""
    if not path.is_file():
        raise ConfigError("Choose a regular theme file")
    try:
        with path.open("rb") as handle:
            raw = handle.read(_LIMIT + 1)
        if len(raw) > _LIMIT:
            raise ConfigError("Theme exceeds 32 KiB")
        data = yaml.safe_load(raw.decode("utf-8"))
    except (OSError, ValueError, yaml.YAMLError, RecursionError, OverflowError) as exc:
        raise ConfigError(f"Cannot read theme {path.name}") from exc
    if (
        not isinstance(data, dict)
        or not data
        or data.keys() - {"version", "palette", "anim", "accent", "bar"}
    ):
        raise ConfigError("Expected theme fields palette, accent, anim or bar")
    if "version" in data and (type(data["version"]) is not int or data["version"] != 1):
        raise ConfigError("Unsupported theme version")
    if not any(data.get(k) for k in ("palette", "anim", "accent", "bar")):
        raise ConfigError("Empty theme")
    palette = _section(data, "palette", asdict(base.palette))
    for key, value in {**palette, "accent_override": data.get("accent", palette["accent"])}.items():
        if not isinstance(value, str) or not re.fullmatch("#[0-9a-fA-F]{6}", value):
            raise ConfigError(f"Invalid {key} color, use a quoted #RRGGBB")
    anim = _section(data, "anim", asdict(base.anim))
    for key, value in anim.items():
        if key == "speed":
            if type(value) not in (int, float) or not 0 < value <= 100 or not math.isfinite(value):
                raise ConfigError("Invalid animation speed")
        elif key == "easing":
            if not isinstance(value, str) or value not in {e.value for e in Easing}:
                raise ConfigError("Invalid easing")
        elif type(value) is not int or not 0 <= value <= 60000:
            raise ConfigError(f"Invalid animation duration {key}")
    bar = _section(data, "bar", asdict(base.progress_bar))
    for key in ("fill_char", "empty_char"):
        char = bar[key]
        if (
            not isinstance(char, str)
            or len(char) != 1
            or not char.isprintable()
            or char_width(char) != 1
        ):
            raise ConfigError(f"Invalid bar character {key}")
    if type(bar["width"]) is not int or not 0 <= bar["width"] <= 1000:
        raise ConfigError("Invalid bar width")
    for key in ("fg", "bg"):
        if not isinstance(bar[key], str) or not re.fullmatch("#[0-9a-fA-F]{6}", bar[key]):
            raise ConfigError(f"Invalid bar color {key}")
    resolved = replace(
        base,
        palette=replace(base.palette, **palette),
        anim=replace(base.anim, **anim),
        progress_bar=replace(base.progress_bar, **bar),
        fixed_colors="version" in data,
    )
    return with_accent(resolved, data.get("accent"))


def write_theme(theme: Theme, path: Path) -> None:
    """Export visual data only, without replacing an existing file."""
    data = {
        "version": 1,
        "palette": asdict(theme.palette),
        "anim": asdict(theme.anim),
        "bar": asdict(theme.progress_bar),
    }
    payload = yaml.safe_dump(data, sort_keys=False, allow_unicode=True)
    try:
        with path.open("x", encoding="utf-8") as handle:
            handle.write(payload)
    except FileExistsError as exc:
        raise ConfigError("File already exists") from exc
