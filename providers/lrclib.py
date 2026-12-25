"""LRCLIB provider.

Public API at ``https://lrclib.net/api``. Returns searchable, usually
synced, LRC lyrics. This is the top-priority provider.
"""

from __future__ import annotations

from lyrics.model import Track
from providers._client import HttpClient
from providers.base import Provider, SearchResult
from utils.errors import ProviderError
from utils.log import LogManager

_SEARCH_URL = "https://lrclib.net/api/search"
_GET_URL = "https://lrclib.net/api/get/{id}"


class LRCLIBProvider(Provider):
    """Lyrics source backed by the LRCLIB public API."""

    name = "lrclib"

    def __init__(
        self, log: LogManager, timeout_seconds: float = 8.0, client: HttpClient | None = None
    ) -> None:
        self._log = log.child("lrclib")
        self._client = client if client is not None else HttpClient(self._log)
        self.timeout_seconds = timeout_seconds

    def search(self, track: Track, timeout_seconds: float | None = None) -> list[SearchResult]:
        params: dict[str, object] = {
            "track_name": track.title,
            "artist_name": track.artist,
        }
        if track.duration_ms:
            params["duration"] = str(round(track.duration_ms / 1000))
        data = self._client.get_json_any(
            _SEARCH_URL, params=params, timeout=timeout_seconds or self.timeout_seconds
        )
        items = (
            data.get("data")
            if isinstance(data, dict) and isinstance(data.get("data"), list)
            else None
        )
        if items is None and isinstance(data, list):
            items = data
        if not isinstance(items, list):
            raise ProviderError("lrclib search returned no data list")
        results: list[SearchResult] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            track_id = str(item.get("id", ""))
            if not track_id:
                continue
            duration = item.get("duration", 0)
            try:
                duration_ms = int(float(duration) * 1000)
            except (TypeError, ValueError):
                duration_ms = 0
            inline = item.get("syncedLyrics")
            results.append(
                SearchResult(
                    provider=self.name,
                    id=track_id,
                    title=str(item.get("trackName") or item.get("name") or ""),
                    artist=str(item.get("artistName") or ""),
                    duration_ms=duration_ms,
                    extra={
                        "lrc": inline if isinstance(inline, str) else "",
                        "instrumental": str(bool(item.get("instrumental", False))).lower(),
                        "synced": str(bool(item.get("syncedLyrics", False))).lower(),
                    },
                )
            )
        return results

    def download(self, result: SearchResult, timeout_seconds: float | None = None) -> bytes:
        if result.extra.get("lrc"):
            return result.extra["lrc"].encode()
        data = self._client.get_json(
            _GET_URL.format(id=result.id), timeout=timeout_seconds or self.timeout_seconds
        )
        lrc = data.get("syncedLyrics")
        if not lrc:
            raise ProviderError("lrclib hit has no lyric text")
        return str(lrc).encode("utf-8")
