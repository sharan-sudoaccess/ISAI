"""Tests for lyrics providers using a stub HTTP client."""

from pathlib import Path

import pytest

from lyrics.model import Track
from lyrics.pipeline import LyricsPipeline
from providers._client import HttpClient
from providers.kugou import KugouProvider
from providers.lrclib import LRCLIBProvider
from providers.musixmatch import MusixmatchProvider
from providers.netease import NeteaseProvider
from providers.qq import QQProvider
from utils.errors import ProviderError
from utils.log import LogManager

TRACK = Track(track_id="s", title="Example Track", artist="Example Artist", duration_ms=233000)

LRC = b"[00:01.00]Sample text\n[00:04.00]Second line\n"


def _log() -> LogManager:
    return LogManager(Path("/tmp/ma_test_logs"), console=False)


class FakeClient(HttpClient):
    """HttpClient stub returning canned responses by URL fragment."""

    def __init__(self, responses: dict[str, object]) -> None:
        self.responses = responses
        self.calls: list[str] = []

    def get_json(
        self, url: str, params: dict[str, object] | None = None, timeout: float | None = None
    ) -> dict[str, object]:
        self.calls.append(url)
        for fragment, payload in self.responses.items():
            if fragment in url:
                if isinstance(payload, Exception):
                    raise payload
                if isinstance(payload, dict):
                    return payload
                raise ProviderError(f"stub for {url} is not a mapping")
        raise ProviderError(f"no stub for {url}")

    def get_json_any(
        self, url: str, params: dict[str, object] | None = None, timeout: float | None = None
    ) -> object:
        return self.get_json(url, params=params, timeout=timeout)

    def get_text(
        self, url: str, params: dict[str, object] | None = None, timeout: float | None = None
    ) -> str:
        return ""


def test_lrclib_search_and_download() -> None:
    client = FakeClient(
        {
            "api/search": {
                "data": [
                    {
                        "id": 12345,
                        "trackName": "Example Track",
                        "artistName": "Example Artist",
                        "duration": 233.6,
                        "instrumental": False,
                        "syncedLyrics": True,
                    }
                ]
            },
            "api/get/12345": {"syncedLyrics": LRC.decode()},
        }
    )
    provider = LRCLIBProvider(_log(), client=client)
    results = provider.search(TRACK)
    assert len(results) == 1
    assert results[0].id == "12345"
    assert results[0].extra["synced"] == "true"
    raw = provider.download(results[0])
    lyrics = LyricsPipeline().run(raw, "lrclib")
    assert lyrics.lines[0].text == "Sample text"


def test_lrclib_empty_search() -> None:
    client = FakeClient({"api/search": {"data": []}})
    provider = LRCLIBProvider(_log(), client=client)
    assert provider.search(TRACK) == []


def test_lrclib_missing_lyric_raises() -> None:
    client = FakeClient(
        {
            "api/search": {"data": [{"id": "1", "trackName": "x", "artistName": "y"}]},
            "api/get/1": {"plainLyrics": None},
        }
    )
    provider = LRCLIBProvider(_log(), client=client)
    with pytest.raises(ProviderError):
        provider.download(provider.search(TRACK)[0])


def test_kugou_flow() -> None:
    client = FakeClient(
        {
            "lyrics.kugou.com/search": {
                "candidates": [
                    {
                        "id": "k1",
                        "song": "Example Track",
                        "singer": "Example Artist",
                        "accesskey": "abc",
                    }
                ]
            },
            "lyrics.kugou.com/download": {"content": "abc%5B00%3A01.00%5Dok%20line%0A"},
        }
    )
    provider = KugouProvider(_log(), client=client)
    results = provider.search(TRACK)
    assert results[0].id == "k1"
    raw = provider.download(results[0])
    assert b"ok line" in raw


def test_netease_flow() -> None:
    client = FakeClient(
        {
            "api/search/get/web": {
                "result": {
                    "songs": [
                        {
                            "id": 42,
                            "name": "Example Track",
                            "artists": [{"name": "Example Artist"}],
                            "duration": 233000,
                        }
                    ]
                }
            },
            "api/song/lyric": {"lrc": {"lyric": LRC.decode()}},
        }
    )
    provider = NeteaseProvider(_log(), client=client)
    results = provider.search(TRACK)
    assert results[0].id == "42"
    raw = provider.download(results[0])
    assert b"Second line" in raw


def test_netease_no_lyric_raises() -> None:
    client = FakeClient(
        {
            "api/search/get/web": {"result": {"songs": [{"id": 1}]}},
            "api/song/lyric": {"lrc": {"lyric": None}},
        }
    )
    provider = NeteaseProvider(_log(), client=client)
    with pytest.raises(ProviderError):
        provider.download(provider.search(TRACK)[0])


def test_netease_string_result_does_not_crash() -> None:
    client = FakeClient({"api/search/get/web": {"result": "blocked"}})
    provider = NeteaseProvider(_log(), client=client)
    assert provider.search(TRACK) == []


def test_qq_string_data_does_not_crash() -> None:
    client = FakeClient({"client_search_cp": {"data": "blocked"}})
    provider = QQProvider(_log(), client=client)
    assert provider.search(TRACK) == []


def test_musixmatch_string_message_does_not_crash() -> None:
    client = FakeClient({"macro.subtitles.get": {"message": "blocked"}})
    provider = MusixmatchProvider(_log(), client=client)
    assert provider.search(TRACK) == []


def test_qq_flow() -> None:
    client = FakeClient(
        {
            "client_search_cp": {
                "data": {
                    "song": {
                        "list": [
                            {
                                "songmid": "mid1",
                                "songname": "Example Track",
                                "singer": [{"name": "Example Artist"}],
                                "interval": 233,
                            }
                        ]
                    }
                }
            },
            "fcg_query_lyric_new.fcg": {"lyric": LRC.decode()},
        }
    )
    provider = QQProvider(_log(), client=client)
    results = provider.search(TRACK)
    assert results[0].id == "mid1"
    raw = provider.download(results[0])
    assert b"Sample text" in raw


def test_musixmatch_with_key_flow() -> None:
    client = FakeClient(
        {
            "track.search": {
                "message": {
                    "header": {"status_code": 200},
                    "body": {
                        "track_list": [
                            {
                                "track": {
                                    "commontrack_id": 99,
                                    "track_name": "Example Track",
                                    "artist_name": "Example Artist",
                                    "track_length": 233,
                                }
                            }
                        ]
                    },
                }
            },
            "subtitle.get": {"message": {"body": {"subtitle": {"subtitle_body": LRC.decode()}}}},
        }
    )
    provider = MusixmatchProvider(_log(), client=client, api_key="testkey")
    results = provider.search(TRACK)
    assert results[0].id == "99"
    raw = provider.download(results[0])
    assert b"Second line" in raw


def test_musixmatch_transport_error_propagates() -> None:
    client = FakeClient({"track.search": ProviderError("network down")})
    provider = MusixmatchProvider(_log(), client=client, api_key="testkey")
    with pytest.raises(ProviderError):
        provider.search(TRACK)
