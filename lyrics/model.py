"""Domain models for music metadata and lyrics.

All models are frozen dataclasses: immutable value objects handed between
threads without locking.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class Track:
    """A music track as reported by the player."""

    track_id: str
    title: str
    artist: str
    album: str = ""
    duration_ms: int = 0
    art_url: str | None = None


@dataclass(frozen=True, slots=True)
class PlaybackState:
    """Current playback state of the player."""

    playing: bool
    position_ms: int
    status: str = "Playing"
    track_id: str | None = None


@dataclass(frozen=True, slots=True)
class LyricLine:
    """A single lyric line at an absolute timestamp."""

    time_ms: int
    text: str
    index: int = 0
    # (absolute milliseconds, exclusive text end) for each enhanced LRC span.
    spans: tuple[tuple[int, int], ...] = ()

    def highlighted(self, position_ms: int) -> int | None:
        if not self.spans:
            return None
        return next((end for start, end in reversed(self.spans) if start <= position_ms), 0)


@dataclass(frozen=True, slots=True)
class Lyrics:
    """A validated, normalized collection of lyric lines."""

    lines: tuple[LyricLine, ...]
    source_provider: str
    synced: bool = True
    language: str = "unknown"
    duration_ms: int = 0
    meta: dict[str, str] = field(default_factory=dict)
    cached_at: int | None = None
    variants: tuple[Lyrics, ...] = ()

    def line_at(self, position_ms: int) -> int:
        """Index of the active line at ``position_ms`` (O(log n)).

        Delegates to the SyncEngine; imported lazily to avoid a circular
        import between ``model`` and ``sync``.
        """
        from lyrics.sync import SyncEngine

        engine = SyncEngine([line.time_ms for line in self.lines])
        return engine.find_index(position_ms)

    def to_dict(self) -> dict[str, Any]:
        """Serialize to a plain dict (cache/storage)."""
        return {
            "lines": [
                {
                    "time_ms": line.time_ms,
                    "text": line.text,
                    "index": line.index,
                    "spans": list(line.spans),
                }
                for line in self.lines
            ],
            "source_provider": self.source_provider,
            "synced": self.synced,
            "language": self.language,
            "duration_ms": self.duration_ms,
            "meta": dict(self.meta),
            "cached_at": self.cached_at,
            "variants": [variant.to_dict() for variant in self.variants],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Lyrics:
        """Rebuild a Lyrics object from :meth:`to_dict` output."""
        lines = tuple(
            LyricLine(
                time_ms=int(line["time_ms"]),
                text=str(line["text"]),
                index=int(line.get("index", 0)),
                spans=tuple((int(t), int(n)) for t, n in line.get("spans", ())),
            )
            for line in data.get("lines", ())
        )
        return cls(
            lines=lines,
            source_provider=str(data.get("source_provider", "")),
            synced=bool(data.get("synced", True)),
            language=str(data.get("language", "unknown")),
            duration_ms=int(data.get("duration_ms", 0)),
            meta=dict(data.get("meta", {})),
            cached_at=data.get("cached_at"),
            variants=tuple(cls.from_dict(v) for v in data.get("variants", ())),
        )
