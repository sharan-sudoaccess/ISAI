"""Adapter port interfaces (the "ports" of the hexagon).

Domain code depends on these interfaces only; concrete adapters live in the
``wrappers/`` and ``providers/`` packages. Implementing one of these ports is
all that is required to support a new player, image source, cache backend, or
lyrics source.
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from PIL import Image

from lyrics.model import PlaybackState, Track


class SpotifySource(ABC):
    """Port for a music player that exposes MPRIS metadata."""

    @abstractmethod
    def get_track(self) -> Track:
        """Return the currently loaded track."""

    @abstractmethod
    def get_playback(self) -> PlaybackState:
        """Return the current playback state and position."""

    @abstractmethod
    def control(self, command: str) -> None:
        """Send a transport or absolute seek command."""

    @abstractmethod
    def player_available(self) -> bool:
        """Return True when a player can be reached."""

    @abstractmethod
    def close(self) -> None:
        """Release any resources held by the adapter."""


class ImageSource(ABC):
    """Port for image fetching and manipulation (album art)."""

    @abstractmethod
    def fetch(self, url: str, timeout: float = 5.0) -> Image.Image | None:
        """Download ``url`` and return a decoded image, or None."""

    @abstractmethod
    def resize(self, image: Image.Image, size: int) -> Image.Image:
        """Return ``image`` resized to fit a ``size`` x ``size`` box."""

    @abstractmethod
    def blur(self, image: Image.Image, radius: float) -> Image.Image:
        """Return a gaussian-blurred copy of ``image``."""

    @abstractmethod
    def gradient_overlay(
        self, image: Image.Image, colors: list[tuple[int, int, int]], alpha: float = 0.35
    ) -> Image.Image:
        """Return ``image`` with a vertical gradient overlay."""

    @abstractmethod
    def encode_png(self, image: Image.Image) -> bytes:
        """Encode ``image`` to PNG bytes."""


class CacheRepository(ABC):
    """Port for a key/value byte cache (JSON now, SQLite later)."""

    @abstractmethod
    def get(self, key: str) -> bytes | None:
        """Return the cached value for ``key`` or None on miss/expiry."""

    @abstractmethod
    def put(self, key: str, value: bytes) -> None:
        """Store ``value`` under ``key``."""

    @abstractmethod
    def delete(self, key: str) -> None:
        """Remove ``key`` if present."""

    @abstractmethod
    def has(self, key: str) -> bool:
        """Return True when ``key`` exists and is not expired."""

    @abstractmethod
    def flush(self) -> None:
        """Remove all entries."""


class LyricsProvider(ABC):
    """Port for a synchronized-lyrics source."""

    @abstractmethod
    def search(self, track: Track, timeout_seconds: float | None = None) -> list[object]:
        """Return search hits for ``track``; empty list when nothing matches."""

    @abstractmethod
    def download(self, result: object, timeout_seconds: float | None = None) -> bytes:
        """Return raw bytes for a search hit (LRC text or JSON payload)."""

    @abstractmethod
    def parse(self, data: bytes) -> object:
        """Parse raw bytes into a ``Lyrics`` object."""

    @abstractmethod
    def validate(self, lyrics: object) -> bool:
        """Return True when ``lyrics`` is usable for synchronized playback."""
