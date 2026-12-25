"""Kugou provider (lyrics.kugou.com flow).

Reverse-engineered public endpoints: a search step returning candidate ids and
access keys, then a download step returning URL-encoded LRC text.
"""

from __future__ import annotations

import base64
from urllib.parse import unquote

from lyrics.model import Track
from providers._client import HttpClient
from providers.base import Provider, SearchResult
from utils.errors import ProviderError
from utils.log import LogManager

_SEARCH_URL = "https://lyrics.kugou.com/search"
_DOWNLOAD_URL = "https://lyrics.kugou.com/download"


class KugouProvider(Provider):
    """Lyrics source backed by Kugou's web lyric service."""

    name = "kugou"

    def __init__(
        self, log: LogManager, timeout_seconds: float = 8.0, client: HttpClient | None = None
    ) -> None:
        self._log = log.child("kugou")
        self._client = (
            client if client is not None else HttpClient(self._log, referer="https://www.kugou.com")
        )
        self.timeout_seconds = timeout_seconds

    def search(self, track: Track, timeout_seconds: float | None = None) -> list[SearchResult]:
        keyword = f"{track.title} {track.artist}".strip()
        params = {
            "ver": "1",
            "man": "yes",
            "client": "pc",
            "keyword": keyword,
            "hash": "",
            "album_id": "",
            "duration": str(round(track.duration_ms / 1000)) if track.duration_ms else "",
        }
        data = self._client.get_json(
            _SEARCH_URL, params=params, timeout=timeout_seconds or self.timeout_seconds
        )
        candidates = data.get("candidates")
        if not isinstance(candidates, list):
            return []
        results: list[SearchResult] = []
        for item in candidates:
            if not isinstance(item, dict):
                continue
            candidate_id = str(item.get("id", ""))
            if not candidate_id:
                continue
            results.append(
                SearchResult(
                    provider=self.name,
                    id=candidate_id,
                    title=str(item.get("song") or ""),
                    artist=str(item.get("singer") or ""),
                    extra={"accesskey": str(item.get("accesskey") or "")},
                )
            )
        return results

    def download(self, result: SearchResult, timeout_seconds: float | None = None) -> bytes:
        params = {
            "ver": "1",
            "client": "pc",
            "id": result.id,
            "accesskey": result.extra.get("accesskey", ""),
            "fmt": "lrc",
            "charset": "utf8",
        }
        data = self._client.get_json(
            _DOWNLOAD_URL, params=params, timeout=timeout_seconds or self.timeout_seconds
        )
        content = data.get("content")
        if not content:
            raise ProviderError("kugou download returned no lyric content")
        raw = unquote(str(content)).encode("utf-8")
        if b"[" in raw:
            return raw
        try:
            return base64.b64decode(raw, validate=True)
        except ValueError as exc:
            raise ProviderError("invalid Kugou response") from exc
