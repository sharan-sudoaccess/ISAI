"""Read local timestamped lyrics and independently timed alternate versions."""

from dataclasses import replace
from pathlib import Path

from config.languages import LANGUAGES
from config.paths import user_dir
from lyrics.model import Lyrics, Track
from lyrics.pipeline import LyricsPipeline


def track_path(track: Track, preference: str = "original") -> Path:
    filename = f"{track.artist} - {track.title}".replace("/", "_").replace("\0", "_")
    if preference != "original":
        filename += "." + LANGUAGES[preference].tag
    root = user_dir("XDG_DATA_HOME", ".local/share")
    current = root / "isai/lyrics" / (filename + ".lrc")
    previous = root / "music-aesthetic/lyrics" / current.name
    return previous if not current.exists() and previous.is_file() else current


def load_local(path: Path) -> Lyrics:
    pipeline = LyricsPipeline()
    original = pipeline.run(path.read_bytes(), "local")
    variants = []
    for name in ("romanized", "translation"):
        try:
            sidecar = path.with_suffix(f".{name}.lrc")
            variants.append(pipeline.run(sidecar.read_bytes(), name))
        except (OSError, ValueError):
            continue
    return replace(original, variants=tuple(variants))
