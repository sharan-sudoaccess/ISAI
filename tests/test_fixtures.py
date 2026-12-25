"""Provider tests driven by synthetic HTTP fixtures (offline, deterministic).

Each fixture mirrors the real API response shape captured during development;
routing is keyed on URL fragments so the fallback chain logic is exercised
against realistic payloads without network access.
"""

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from lyrics.model import Track
from lyrics.pipeline import LyricsPipeline
from providers._client import HttpClient
from providers.base import Provider, SearchResult
from providers.kugou import KugouProvider
from providers.lrclib import LRCLIBProvider
from providers.musixmatch import MusixmatchProvider
from providers.netease import NeteaseProvider
from providers.qq import QQProvider
from utils.errors import ProviderError
from utils.log import LogManager

_FIXTURES = Path(__file__).parent / "fixtures"

TRACK = Track(track_id="s", title="Example Track", artist="Example Artist", duration_ms=233000)


def _log() -> LogManager:
    return LogManager(Path("/tmp/ma_test_logs"), console=False)


def _load(name: str) -> object:
    return json.loads((_FIXTURES / name).read_text(encoding="utf-8"))


class _FixtureClient(HttpClient):
    """HttpClient stub routing URL fragments to recorded fixtures."""

    def __init__(self, routing: dict[str, str]) -> None:
        self.routing = routing

    def get_json(
        self, url: str, params: dict[str, object] | None = None, timeout: float | None = None
    ) -> dict[str, object]:
        return self._route(url)

    def get_json_any(
        self, url: str, params: dict[str, object] | None = None, timeout: float | None = None
    ) -> object:
        return self._route(url)

    def get_text(
        self, url: str, params: dict[str, object] | None = None, timeout: float | None = None
    ) -> str:
        data = self._route(url)
        return data if isinstance(data, str) else json.dumps(data)

    def _route(self, url: str) -> dict[str, object]:
        for fragment, fixture in self.routing.items():
            if fragment in url:
                payload = _load(fixture)
                if isinstance(payload, dict):
                    return payload
        raise ProviderError(f"no fixture routed for {url}")


@pytest.mark.parametrize(
    ("factory", "routing", "expected_id"),
    [
        (
            lambda client: LRCLIBProvider(_log(), client=client),
            {"api/search": "lrclib_search.json", "api/get": "lrclib_get.json"},
            "9175552",
        ),
        (
            lambda client: NeteaseProvider(_log(), client=client),
            {"api/search/get/web": "netease_search.json", "api/song/lyric": "netease_lyric.json"},
            "4386688",
        ),
        (
            lambda client: QQProvider(_log(), client=client),
            {"client_search_cp": "qq_search.json", "fcg_query_lyric_new": "qq_lyric.json"},
            "001i4TgA3zG0sJ",
        ),
        (
            lambda client: KugouProvider(_log(), client=client),
            {
                "lyrics.kugou.com/search": "kugou_search.json",
                "lyrics.kugou.com/download": "kugou_download.json",
            },
            "1361428590",
        ),
    ],
)
def test_provider_parses_synthetic_fixture(
    factory: Callable[[HttpClient], Provider], routing: dict[str, str], expected_id: str
) -> None:
    client = _FixtureClient(routing)
    instance = factory(client)
    results = instance.search(TRACK)
    assert results, f"{instance.name} parsed no hits"
    assert results[0].id == expected_id
    raw = instance.download(results[0])
    lyrics = LyricsPipeline().run(raw, instance.name)
    assert lyrics.lines[0].text == "Sample text"


def test_lrclib_download_uses_synced_lyrics() -> None:
    client = _FixtureClient({"api/search": "lrclib_search.json", "api/get": "lrclib_get.json"})
    provider = LRCLIBProvider(_log(), client=client)
    raw = provider.download(provider.search(TRACK)[0])
    assert raw.startswith(b"[00:12.40]")
    assert provider.search(TRACK)[0].extra["synced"] == "true"


def test_musixmatch_macro_parse() -> None:
    client = _FixtureClient({"macro.subtitles.get": "musixmatch_macro.json"})
    provider = MusixmatchProvider(_log(), client=client)
    results = provider.search(TRACK)
    assert results and results[0].id == "10297457"
    raw = provider.download(results[0])
    assert b"Sample text" in raw


def test_netease_download_missing_lyric_raises() -> None:
    client = _FixtureClient(
        {"api/search/get/web": "netease_search.json", "api/song/lyric": "netease_lyric_empty.json"}
    )
    provider = NeteaseProvider(_log(), client=client)
    hit = SearchResult(provider="netease", id="4386688", title="x", artist="y")
    with pytest.raises(ProviderError):
        provider.download(hit)
