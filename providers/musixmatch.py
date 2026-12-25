"""Musixmatch provider.

Primary path uses the official Web Service with a user-supplied API key
(``MUSIXMATCH_API_KEY`` env var or the factory ``api_keys`` mapping). Without a
key it falls back to the reverse-engineered ``macro.subtitles.get`` endpoint,
which depends on a valid usertoken and may not be reachable; any failure raises
ProviderError so the fallback chain continues.
"""

from __future__ import annotations

import os
from typing import Any

from lyrics.model import Track
from providers._client import HttpClient, as_dict
from providers.base import Provider, SearchResult
from utils.errors import ProviderError
from utils.log import LogManager

_SEARCH_URL = "https://api.musixmatch.com/ws/1.1/track.search"
_SUBTITLE_URL = "https://api.musixmatch.com/ws/1.1/subtitle.get"
_MACRO_URL = "https://apicdn.musixmatch.com/ws/1.1/macro.subtitles.get"


class MusixmatchProvider(Provider):
    """Lyrics source backed by Musixmatch."""

    name = "musixmatch"

    def __init__(
        self,
        log: LogManager,
        timeout_seconds: float = 8.0,
        client: HttpClient | None = None,
        api_key: str | None = None,
    ) -> None:
        self._log = log.child("musixmatch")
        self._client = client if client is not None else HttpClient(self._log)
        self.timeout_seconds = timeout_seconds
        self._api_key = api_key or os.environ.get("MUSIXMATCH_API_KEY")

    def search(self, track: Track, timeout_seconds: float | None = None) -> list[SearchResult]:
        timeout = timeout_seconds or self.timeout_seconds
        if self._api_key:
            data = self._client.get_json(
                _SEARCH_URL,
                params={
                    "apikey": self._api_key,
                    "q_track": track.title,
                    "q_artist": track.artist,
                    "f_has_lyrics": "1",
                    "s_track_rating": "desc",
                    "page_size": "5",
                    "format": "json",
                },
                timeout=timeout,
            )
            return self._parse_track_list(data)
        data = self._client.get_json(
            _MACRO_URL,
            params={
                "format": "json",
                "q_track": track.title,
                "q_artist": track.artist,
                "f_subtitle_length": "100",
                "subtitle_format": "lrc",
                "usertoken": "",
            },
            timeout=timeout,
        )
        return self._parse_macro(data)

    def download(self, result: SearchResult, timeout_seconds: float | None = None) -> bytes:
        timeout = timeout_seconds or self.timeout_seconds
        if self._api_key:
            data = self._client.get_json(
                _SUBTITLE_URL,
                params={
                    "apikey": self._api_key,
                    "commontrack_id": result.id,
                    "subtitle_format": "lrc",
                    "format": "json",
                },
                timeout=timeout,
            )
            subtitle = as_dict(data.get("message")).get("body") or {}
            body = as_dict(subtitle.get("subtitle")).get("subtitle_body")
            if not body:
                raise ProviderError("musixmatch returned no subtitle body")
            return str(body).encode("utf-8")
        data = self._client.get_json(
            _MACRO_URL,
            params={
                "format": "json",
                "q_track": result.title,
                "q_artist": result.artist,
                "subtitle_format": "lrc",
                "usertoken": "",
            },
            timeout=timeout,
        )
        return self._extract_macro_body(data)

    # -- internals ---------------------------------------------------------------

    @staticmethod
    def _parse_track_list(data: dict[str, Any]) -> list[SearchResult]:
        message = as_dict(data.get("message"))
        header = as_dict(message.get("header"))
        status = header.get("status_code")
        if status not in (200, None):
            raise ProviderError(f"musixmatch API error: {status}")
        tracks = as_dict(message.get("body")).get("track_list") or []
        results: list[SearchResult] = []
        for entry in tracks:
            track = as_dict(entry).get("track") or {}
            track_id = str(track.get("commontrack_id") or "")
            if not track_id:
                continue
            results.append(
                SearchResult(
                    provider="musixmatch",
                    id=track_id,
                    title=str(track.get("track_name") or ""),
                    artist=str(track.get("artist_name") or ""),
                    duration_ms=int(track.get("track_length") or 0) * 1000,
                )
            )
        return results

    @staticmethod
    def _parse_macro(data: dict[str, Any]) -> list[SearchResult]:
        track = MusixmatchProvider._macro_track(data)
        track_id = str(track.get("commontrack_id") or "")
        if not track_id:
            return []
        return [
            SearchResult(
                provider="musixmatch",
                id=track_id,
                title=str(track.get("track_name") or ""),
                artist=str(track.get("artist_name") or ""),
            )
        ]

    @staticmethod
    def _macro_track(data: dict[str, Any]) -> dict[str, Any]:
        """Unwrap ``macro_calls.matcher.track.get`` from a macro response."""
        body = as_dict(as_dict(data.get("message")).get("body"))
        macro_calls = as_dict(body.get("macro_calls"))
        matcher = as_dict(macro_calls.get("matcher.track.get"))
        return as_dict(as_dict(as_dict(matcher.get("message")).get("body")).get("track"))

    @staticmethod
    def _macro_subtitles(data: dict[str, Any]) -> list[Any]:
        """Unwrap ``macro_calls.track.subtitles.get`` from a macro response."""
        body = as_dict(as_dict(data.get("message")).get("body"))
        macro_calls = as_dict(body.get("macro_calls"))
        subtitles_call = as_dict(macro_calls.get("track.subtitles.get"))
        return (
            as_dict(as_dict(subtitles_call.get("message")).get("body")).get("subtitle_list") or []
        )

    @staticmethod
    def _extract_macro_body(data: dict[str, Any]) -> bytes:
        subtitles = MusixmatchProvider._macro_subtitles(data)
        if not subtitles:
            raise ProviderError("musixmatch macro returned no subtitles")
        subtitle_body = as_dict(as_dict(subtitles[0]).get("subtitle")).get("subtitle_body")
        if not subtitle_body:
            raise ProviderError("musixmatch macro returned no subtitle body")
        return str(subtitle_body).encode("utf-8")
