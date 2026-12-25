"""Follow absolute XDG locations and keep the standard Linux defaults."""

import os
from pathlib import Path


def user_dir(variable: str, default: str) -> Path:
    path = Path(os.environ.get(variable, ""))
    return path if path.is_absolute() else Path.home() / default


def config_home() -> Path:
    return user_dir("XDG_CONFIG_HOME", ".config")


def app_dir(root: Path) -> Path:
    """Keep a previous Music Aesthetic profile in place unless ISAI has its own."""
    current = root / "isai"
    previous = root / "music-aesthetic"
    return previous if not current.exists() and previous.is_dir() else current
