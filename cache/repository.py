"""Key/value cache repository interface and cache-key derivation."""

from __future__ import annotations

import hashlib
from abc import ABC, abstractmethod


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


class KeyBuilder:
    """Derive stable, filesystem-safe cache keys."""

    def lyrics(self, track_id: str, provider: str) -> str:
        """Cache key for a track + provider pair."""
        key = f"{track_id}:{provider}".casefold().encode()
        return "lyrics_" + hashlib.sha256(key).hexdigest()

    def artwork(self, url: str) -> str:
        """Cache key derived from the artwork URL hash."""
        digest = hashlib.sha1(url.encode("utf-8")).hexdigest()[:12]
        return f"art:{digest}"
