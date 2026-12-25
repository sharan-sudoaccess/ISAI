"""Parsing helpers for playerctl / MPRIS output."""

from __future__ import annotations

from lyrics.model import PlaybackState, Track

_STATUS_MAP = {
    "playing": True,
    "paused": False,
    "stopped": False,
}

_SEPARATOR = "\t"


def player_args(player: str) -> list[str]:
    """Keep playerctl selection identical for metadata, timing and controls."""
    return [] if player == "auto" else ["--player", player]


def parse_position(text: str) -> int:
    """Parse a ``playerctl position`` float (seconds) into milliseconds."""
    try:
        return int(round(float(text.strip()) * 1000))
    except ValueError as exc:
        raise ValueError(f"invalid playerctl position: {text!r}") from exc


def parse_status(text: str) -> str:
    """Normalize a playerctl status string ("Playing"/"Paused"/"Stopped")."""
    return text.strip().strip('"').strip()


def make_track_id(title: str, artist: str) -> str:
    """Stable identifier for a track, lowercased and whitespace-collapsed."""
    raw = f"{artist} - {title}".lower().strip()
    return " ".join(raw.split())


def parse_metadata_line(line: str, separator: str = _SEPARATOR) -> dict[str, str]:
    """Split one ``playerctl metadata --format`` line into labelled fields."""
    fields = line.split(separator)
    keys = ("title", "artist", "album", "duration_ms", "art_url")
    return {key: (field.strip() if field else "") for key, field in zip(keys, fields, strict=False)}


def build_track(fields: dict[str, str]) -> Track:
    """Assemble a ``Track`` from parsed metadata fields."""
    title = fields.get("title", "")
    artist = fields.get("artist", "")
    duration_ms = 0
    try:
        duration_ms = int(float(fields.get("duration_ms", "0")) * 1000)
    except (ValueError, OverflowError):
        duration_ms = 0
    art_url = fields.get("art_url") or None
    return Track(
        track_id=make_track_id(title, artist),
        title=title,
        artist=artist,
        album=fields.get("album", ""),
        duration_ms=duration_ms,
        art_url=art_url,
    )


def build_playback(status: str, position_ms: int, track_id: str | None) -> PlaybackState:
    """Assemble a ``PlaybackState`` from parsed playerctl values."""
    return PlaybackState(
        playing=_STATUS_MAP.get(status.strip().lower(), False),
        position_ms=position_ms,
        status=status,
        track_id=track_id,
    )
