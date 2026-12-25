"""CacheWrapper: typed cache facade for lyrics and artwork.

Hides the raw ``CacheRepository`` behind semantic operations. Lyrics are
serialized via ``Lyrics.to_dict``; artwork is stored as PNG bytes.
"""

from __future__ import annotations

import io
import json

from PIL import Image

from cache.keys import KeyBuilder
from cache.repository import CacheRepository
from config.access import AccessPolicy
from config.settings import CacheConfig
from lyrics.model import Lyrics, Track
from utils.log import LogManager


class CacheWrapper:
    """High-level cache for lyrics and album art."""

    def __init__(
        self,
        repo: CacheRepository,
        keys: KeyBuilder,
        config: CacheConfig,
        log: LogManager,
        policy: AccessPolicy | None = None,
    ) -> None:
        self._policy = policy
        self._repo = repo
        self._keys = keys
        self._config = config
        self._log = log.child("cache")

    @property
    def enabled(self) -> bool:
        return self._policy.current.cache if self._policy else self._config.enabled

    def get_lyrics(self, track: Track) -> Lyrics | None:
        """Return cached lyrics for ``track`` or None on miss/disabled."""
        if not self.enabled:
            return None
        key = self._keys.lyrics(track.track_id, str(track.duration_ms))
        try:
            raw = self._repo.get(key)
        except Exception as exc:
            self._log.warning("lyrics cache read failed", error=str(exc))
            return None
        if raw is None:
            return None
        try:
            data = json.loads(raw.decode("utf-8"))
            return Lyrics.from_dict(data)
        except (ValueError, KeyError, TypeError, AttributeError) as exc:
            self._log.warning("lyrics cache entry corrupt", key=key, error=str(exc))
            return None

    def put_lyrics(self, track: Track, lyrics: Lyrics) -> None:
        """Cache lyrics for ``track`` under a wildcard provider key."""
        if not self.enabled:
            return
        key = self._keys.lyrics(track.track_id, str(track.duration_ms))
        payload = json.dumps(lyrics.to_dict(), ensure_ascii=False).encode("utf-8")
        try:
            self._repo.put(key, payload)
        except Exception as exc:
            self._log.warning("lyrics cache write failed", key=key, error=str(exc))

    def get_artwork(self, url: str) -> Image.Image | None:
        """Return cached artwork for ``url`` or None on miss."""
        if not self.enabled or not url:
            return None
        key = self._keys.artwork(url)
        try:
            raw = self._repo.get(key)
        except Exception as exc:
            self._log.warning("artwork cache read failed", error=str(exc))
            return None
        if raw is None:
            return None
        try:
            return Image.open(io.BytesIO(raw))
        except Exception as exc:
            self._log.warning("artwork cache entry corrupt", key=key, error=str(exc))
            return None

    def put_artwork(self, url: str, image: Image.Image) -> None:
        """Cache artwork for ``url`` as PNG bytes."""
        if not self.enabled or not url:
            return
        key = self._keys.artwork(url)
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        try:
            self._repo.put(key, buffer.getvalue())
        except Exception as exc:
            self._log.warning("artwork cache write failed", key=key, error=str(exc))
