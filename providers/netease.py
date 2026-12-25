"""Netease Cloud Music provider.

Uses the public web API (``/api/search/get/web`` and ``/api/song/lyric``).
The lyric endpoint requires only a session cookie and Referer; uncollected or
VIP-only songs return no lyric text, which raises ProviderError so the
fallback chain continues.
"""

from __future__ import annotations

from lyrics.model import Track
from providers._client import HttpClient, as_dict
from providers.base import Provider, SearchResult
from utils.errors import ProviderError
from utils.log import LogManager

_SEARCH_URL = "https://music.163.com/api/search/get/web"
_LYRIC_URL = "https://music.163.com/api/song/lyric"


class NeteaseProvider(Provider):
    """Lyrics source backed by Netease Cloud Music."""

    name = "netease"

    def __init__(
        self, log: LogManager, timeout_seconds: float = 8.0, client: HttpClient | None = None
    ) -> None:
        self._log = log.child("netease")
        self._client = (
            client
            if client is not None
            else HttpClient(
                self._log,
                referer="https://music.163.com",
                extra_headers={"Cookie": "os=pc; appver=2.0.2"},
            )
        )
        self.timeout_seconds = timeout_seconds

    def search(self, track: Track, timeout_seconds: float | None = None) -> list[SearchResult]:
        query = f"{track.title} {track.artist}".strip()
        params = {"s": query, "type": "1", "limit": "5", "offset": "0"}
        data = self._client.get_json(
            _SEARCH_URL, params=params, timeout=timeout_seconds or self.timeout_seconds
        )
        songs = as_dict(data.get("result")).get("songs")
        if not isinstance(songs, list):
            return []
        results: list[SearchResult] = []
        for song in songs:
            if not isinstance(song, dict):
                continue
            song_id = str(song.get("id", ""))
            if not song_id:
                continue
            artists = song.get("artists") or []
            artist = artists[0].get("name", "") if artists and isinstance(artists[0], dict) else ""
            results.append(
                SearchResult(
                    provider=self.name,
                    id=song_id,
                    title=str(song.get("name") or ""),
                    artist=str(artist),
                    duration_ms=int(song.get("duration", 0)),
                )
            )
        return results

    def download(self, result: SearchResult, timeout_seconds: float | None = None) -> bytes:
        params = {"id": result.id, "lv": "-1", "kv": "-1", "tv": "-1"}
        data = self._client.get_json(
            _LYRIC_URL, params=params, timeout=timeout_seconds or self.timeout_seconds
        )
        lyric = as_dict(data.get("lrc")).get("lyric")
        if not lyric:
            raise ProviderError("netease returned no lyric text")
        return str(lyric).encode("utf-8")
