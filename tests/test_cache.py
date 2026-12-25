"""Tests for the CacheWrapper (lyrics + artwork round-trips)."""

from pathlib import Path

from PIL import Image

from cache.json_cache import JsonCache
from cache.keys import KeyBuilder
from config.settings import CacheConfig
from lyrics.model import Track
from lyrics.pipeline import LyricsPipeline
from utils.log import LogManager
from wrappers.cache import CacheWrapper


def _log() -> LogManager:
    return LogManager(Path("/tmp/ma_test_logs"), console=False)


def _build_wrapper(tmp_path: Path, enabled: bool = True) -> CacheWrapper:
    repo = JsonCache(tmp_path, ttl_days=30)
    return CacheWrapper(repo, KeyBuilder(), CacheConfig(enabled=enabled), _log())


def test_lyrics_roundtrip(tmp_path: Path) -> None:
    wrapper = _build_wrapper(tmp_path)
    track = Track(track_id="artist-song", title="Song", artist="Artist")
    lyrics = LyricsPipeline().run(b"[00:01.00]first\n[00:03.00]second\n", "lrclib")
    assert wrapper.get_lyrics(track) is None
    wrapper.put_lyrics(track, lyrics)
    cached = wrapper.get_lyrics(track)
    assert cached is not None
    assert [line.text for line in cached.lines] == ["first", "second"]
    assert cached.source_provider == "lrclib"


def test_disabled_cache_returns_none(tmp_path: Path) -> None:
    wrapper = _build_wrapper(tmp_path, enabled=False)
    track = Track(track_id="x", title="X", artist="Y")
    wrapper.put_lyrics(track, LyricsPipeline().run(b"[00:01.00]a\n", "lrclib"))
    assert wrapper.get_lyrics(track) is None


def test_artwork_roundtrip(tmp_path: Path) -> None:
    wrapper = _build_wrapper(tmp_path)
    image = Image.new("RGB", (50, 50), (1, 2, 3))
    assert wrapper.get_artwork("https://example.com/a.jpg") is None
    wrapper.put_artwork("https://example.com/a.jpg", image)
    cached = wrapper.get_artwork("https://example.com/a.jpg")
    assert cached is not None
    assert cached.size == (50, 50)


def test_artwork_url_without_enabled_cache(tmp_path: Path) -> None:
    wrapper = _build_wrapper(tmp_path, enabled=False)
    assert wrapper.get_artwork("https://example.com/a.jpg") is None


def test_distinct_unicode_cache_keys() -> None:
    keys = KeyBuilder()
    assert keys.lyrics("一", "a") != keys.lyrics("二", "a")
