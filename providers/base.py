"""Provider strategy interface and search-result model.

Every lyrics source implements ``Provider``. The LyricsWrapper composes them
into a fallback chain; a new provider requires exactly one new subclass.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import ClassVar

from lyrics.model import Lyrics, Track


@dataclass(frozen=True, slots=True)
class SearchResult:
    """A candidate match returned by a provider search."""

    provider: str
    id: str
    title: str
    artist: str
    duration_ms: int = 0
    extra: dict[str, str] = field(default_factory=dict)


class Provider(ABC):
    """Base class for all lyrics providers."""

    name: ClassVar[str]

    @abstractmethod
    def search(self, track: Track, timeout_seconds: float | None = None) -> list[SearchResult]:
        """Return candidate matches for ``track``; empty list when none."""

    @abstractmethod
    def download(self, result: SearchResult, timeout_seconds: float | None = None) -> bytes:
        """Return raw bytes for a search hit (LRC text or JSON payload)."""

    def parse(self, data: bytes) -> Lyrics:
        """Default parsing: decode common encodings, then parse as LRC.

        Providers that return non-LRC payloads override this or (preferably)
        normalize their payload to LRC text inside :meth:`download`.
        """
        from lyrics.lrc import decode as lrc_decode
        from lyrics.pipeline import LyricsPipeline

        text = LyricsPipeline().decode(data)
        return lrc_decode(text)

    def validate(self, lyrics: Lyrics) -> bool:
        """Default validation: at least one non-empty lyric line."""
        if not lyrics.lines:
            return False
        return any(line.text for line in lyrics.lines)
