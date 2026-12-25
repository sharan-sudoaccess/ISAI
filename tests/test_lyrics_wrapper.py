"""Tests for the LyricsWrapper fallback chain and cache."""

from pathlib import Path

import pytest

from cache.json_cache import JsonCache
from cache.keys import KeyBuilder
from config.settings import CacheConfig
from lyrics.model import Track
from lyrics.pipeline import LyricsPipeline
from providers.base import SearchResult
from providers.factory import ProviderFactory
from utils.errors import NoLyricsError
from utils.log import LogManager
from wrappers.cache import CacheWrapper
from wrappers.lyrics import LyricsWrapper

TRACK = Track(track_id="artist-song", title="Song", artist="Artist", duration_ms=10000)
LRC_BYTES = b"[00:01.00]line one\n[00:03.00]line two\n"


def _log() -> LogManager:
    return LogManager(Path("/tmp/ma_test_logs"), console=False)


def _build(tmp_path: Path, provider_names: list[str]) -> LyricsWrapper:
    repo = JsonCache(tmp_path, ttl_days=30)
    cache = CacheWrapper(repo, KeyBuilder(), CacheConfig(enabled=True), _log())
    factory = ProviderFactory(_log(), order=provider_names, timeout_seconds=0.5)
    return LyricsWrapper(factory, LyricsPipeline(), cache, _log())


def _stub_provider(
    monkeypatch: pytest.MonkeyPatch,
    provider_name: str,
    *,
    succeed: bool = True,
    download_error: Exception | None = None,
) -> None:
    """Replace a provider's search/download with deterministic behaviour."""
    import importlib

    module = importlib.import_module(f"providers.{provider_name}")
    provider_cls = getattr(
        module, {"lrclib": "LRCLIBProvider", "kugou": "KugouProvider"}[provider_name]
    )

    result = SearchResult(provider=provider_name, id="1", title="Song", artist="Artist")

    if succeed:
        monkeypatch.setattr(
            provider_cls, "search", lambda self, track, timeout_seconds=None: [result]
        )
    else:
        monkeypatch.setattr(provider_cls, "search", lambda self, track, timeout_seconds=None: [])

    def download(
        self: object, search_result: SearchResult, timeout_seconds: float | None = None
    ) -> bytes:
        if download_error is not None:
            raise download_error
        return LRC_BYTES

    monkeypatch.setattr(provider_cls, "download", download)


def test_fallback_to_second_provider_when_first_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _stub_provider(monkeypatch, "lrclib", succeed=False)
    _stub_provider(monkeypatch, "kugou", succeed=True)
    wrapper = _build(tmp_path, ["lrclib", "kugou"])
    lyrics = wrapper.fetch_lyrics(TRACK)
    assert lyrics.source_provider == "kugou"
    assert lyrics.lines[0].text == "line one"


def test_no_lyrics_raises_when_all_fail(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _stub_provider(monkeypatch, "lrclib", succeed=False)
    _stub_provider(monkeypatch, "kugou", succeed=False)
    wrapper = _build(tmp_path, ["lrclib", "kugou"])
    with pytest.raises(NoLyricsError):
        wrapper.fetch_lyrics(TRACK)


def test_provider_download_error_continues_chain(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from utils.errors import ProviderError

    _stub_provider(monkeypatch, "lrclib", succeed=True, download_error=ProviderError("boom"))
    _stub_provider(monkeypatch, "kugou", succeed=True)
    wrapper = _build(tmp_path, ["lrclib", "kugou"])
    lyrics = wrapper.fetch_lyrics(TRACK)
    assert lyrics.source_provider == "kugou"


def test_cache_short_circuits_providers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    wrapper = _build(tmp_path, ["lrclib"])
    wrapper._cache.put_lyrics(
        TRACK,
        LyricsPipeline().run(b"[00:01.00]cached line\n", "lrclib"),
    )

    import providers.lrclib as lrclib_module

    called: list[bool] = []

    def fail_if_called(
        self: object, track: object, timeout_seconds: float | None = None
    ) -> list[SearchResult]:
        called.append(True)
        raise AssertionError("provider must not be called on cache hit")

    monkeypatch.setattr(lrclib_module.LRCLIBProvider, "search", fail_if_called)
    lyrics = wrapper.fetch_lyrics(TRACK)
    assert called == []
    assert lyrics.lines[0].text == "cached line"


def test_async_fetch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _stub_provider(monkeypatch, "lrclib", succeed=True)
    wrapper = _build(tmp_path, ["lrclib"])
    future = wrapper.fetch_lyrics_async(TRACK)
    lyrics = future.result(timeout=5)
    assert lyrics.lines[0].text == "line one"
    wrapper.close()


def test_rank_and_retry(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from providers.lrclib import LRCLIBProvider

    matches = [
        SearchResult("lrclib", key, "Song", "Artist", duration, {"synced": synced})
        for key, duration, synced in [
            ("plain", 10000, "false"),
            ("bad", 10000, "true"),
            ("good", 11000, "true"),
        ]
    ]
    calls: list[str] = []

    def download(self: object, result: SearchResult) -> bytes:
        calls.append(result.id)
        return LRC_BYTES if result.id == "good" else b"untimed"

    monkeypatch.setattr(LRCLIBProvider, "search", lambda self, track: matches)
    monkeypatch.setattr(LRCLIBProvider, "download", download)
    assert _build(tmp_path, ["lrclib"]).fetch_lyrics(TRACK).synced
    assert calls == ["bad", "good"]
