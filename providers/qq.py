"""QQ Music provider (c.y.qq.com flow).

Reverse-engineered public endpoints: ``client_search_cp`` for search and
``fcg_query_lyric_new.fcg`` (``nobase64=1``) for LRC lyric text. Requires the
y.qq.com Referer.
"""

from __future__ import annotations

from lyrics.model import Track
from providers._client import HttpClient, as_dict
from providers.base import Provider, SearchResult
from utils.errors import ProviderError
from utils.log import LogManager

_SEARCH_URL = "https://c.y.qq.com/soso/fcgi-bin/client_search_cp"
_LYRIC_URL = "https://c.y.qq.com/lyric/fcgi-bin/fcg_query_lyric_new.fcg"


class QQProvider(Provider):
    """Lyrics source backed by QQ Music."""

    name = "qq"

    def __init__(
        self, log: LogManager, timeout_seconds: float = 8.0, client: HttpClient | None = None
    ) -> None:
        self._log = log.child("qq")
        self._client = (
            client if client is not None else HttpClient(self._log, referer="https://y.qq.com/")
        )
        self.timeout_seconds = timeout_seconds

    def search(self, track: Track, timeout_seconds: float | None = None) -> list[SearchResult]:
        query = f"{track.title} {track.artist}".strip()
        params = {"p": "1", "n": "5", "w": query, "format": "json"}
        data = self._client.get_json(
            _SEARCH_URL, params=params, timeout=timeout_seconds or self.timeout_seconds
        )
        songs = as_dict(as_dict(data.get("data")).get("song")).get("list")
        if not isinstance(songs, list):
            return []
        results: list[SearchResult] = []
        for song in songs:
            if not isinstance(song, dict):
                continue
            song_mid = str(song.get("songmid") or "")
            if not song_mid:
                continue
            singers = song.get("singer") or []
            artist = singers[0].get("name", "") if singers and isinstance(singers[0], dict) else ""
            interval = song.get("interval", 0)
            try:
                duration_ms = int(float(interval) * 1000)
            except (TypeError, ValueError):
                duration_ms = 0
            results.append(
                SearchResult(
                    provider=self.name,
                    id=song_mid,
                    title=str(song.get("songname") or ""),
                    artist=str(artist),
                    duration_ms=duration_ms,
                )
            )
        return results

    def download(self, result: SearchResult, timeout_seconds: float | None = None) -> bytes:
        params = {"songmid": result.id, "format": "json", "nobase64": "1"}
        data = self._client.get_json(
            _LYRIC_URL, params=params, timeout=timeout_seconds or self.timeout_seconds
        )
        lyric = data.get("lyric")
        if not lyric:
            raise ProviderError("qq returned no lyric text")
        return str(lyric).encode("utf-8")
