"""LyricsWrapper: unified lyrics facade with a provider fallback chain.

Cache-first, then providers in priority order. The first provider that yields
a valid, normalized ``Lyrics`` wins; results are cached. When every provider
fails, ``NoLyricsError`` is raised.
"""

from __future__ import annotations

import concurrent.futures
from collections.abc import Callable, Iterator

from config.access import Access, AccessPolicy
from config.languages import language_bonus
from lyrics.local import load_local, track_path
from lyrics.model import Lyrics, Track
from lyrics.pipeline import LyricsPipeline
from providers.base import Provider, SearchResult
from providers.factory import ProviderFactory
from utils.errors import NoLyricsError, ProviderError
from utils.log import LogManager
from wrappers.cache import CacheWrapper

_DURATION_TOLERANCE_MS = 5_000


class LyricsWrapper:
    """Facade over the configured provider chain."""

    def __init__(
        self,
        factory: ProviderFactory,
        pipeline: LyricsPipeline,
        cache: CacheWrapper,
        log: LogManager,
        language: str = "original",
        local: Lyrics | None = None,
        cache_for: Callable[[str], CacheWrapper] | None = None,
        policy: AccessPolicy | None = None,
    ) -> None:
        self._policy = policy
        self._cache_for = cache_for
        self._local = local
        self._local_track: str | None = None
        self._language = language
        self._factory = factory
        self._pipeline = pipeline
        self._cache = cache
        self._log = log.child("lyrics")
        self._executor = concurrent.futures.ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="lyrics"
        )

    def _lookup(self, cancelled: Callable[[], bool]) -> tuple[Access, Callable[[], bool]]:
        policy = self._policy
        if not policy:
            return Access(order=tuple(self._factory.names())), cancelled
        access = policy.current
        return access, lambda: cancelled() or policy.current.lyric_sources != access.lyric_sources

    def _providers(self, access: Access) -> Iterator[Provider]:
        if self._policy:
            for name in access.providers:
                yield self._factory.create(name)
        else:
            yield from self._factory.chain()

    def set_language(self, language: str) -> None:
        if self._cache_for and self._language != language:
            self._cache = self._cache_for(language)
        self._language = language

    def fetch_lyrics(self, track: Track, cancelled: Callable[[], bool] = lambda: False) -> Lyrics:
        """Fetch lyrics for ``track`` via cache, then the provider chain."""
        if self._local is not None:
            if self._local_track is None:
                self._local_track = track.track_id
            if track.track_id == self._local_track:
                return self._local
        for language in dict.fromkeys((self._language, "original")):
            try:
                return load_local(track_path(track, language))
            except FileNotFoundError:
                continue
            except (OSError, ValueError) as exc:
                self._log.warning("invalid local lyrics", error=type(exc).__name__)
        access, cancelled = self._lookup(cancelled)
        cached = self._cache.get_lyrics(track) if access.cache else None
        if cached is not None:
            self._log.debug("lyrics served from cache")
            return cached

        for provider in self._providers(access):
            if cancelled():
                break
            try:
                results = provider.search(track)
                if not results:
                    self._log.debug("provider: no search hits", provider=provider.name)
                    continue
                candidates = [r for r in results if r.extra.get("instrumental") != "true"]
                for _ in range(min(3, len(candidates))):
                    if cancelled():
                        break
                    result = self._pick_best(candidates, track, self._language)
                    candidates.remove(result)
                    try:
                        raw = provider.download(result)
                        lyrics = self._pipeline.run(raw, provider.name)
                    except (ValueError, ProviderError) as exc:
                        self._log.debug(
                            "unusable candidate", provider=provider.name, error=str(exc)
                        )
                        continue
                    if provider.validate(lyrics) and not cancelled():
                        if access.cache:
                            self._cache.put_lyrics(track, lyrics)
                        return lyrics
            except ProviderError as exc:
                self._log.warning("provider failed", provider=provider.name, error=str(exc))
            except Exception as exc:
                self._log.exception("provider raised unexpected error", exc, provider=provider.name)

        raise NoLyricsError(f"no lyrics found for {track.track_id!r}")

    def matches(self, track: Track, cancelled: Callable[[], bool]) -> Iterator[SearchResult]:
        """Yield ranked matches progressively without replacing active lyrics."""
        access, cancelled = self._lookup(cancelled)
        seen = set()
        for provider in self._providers(access):
            if cancelled():
                return
            try:
                candidates = [
                    r
                    for r in provider.search(track)
                    if r.extra.get("instrumental") != "true" and r.provider == provider.name
                ]
                for _ in range(min(5, len(candidates))):
                    if cancelled():
                        return
                    result = self._pick_best(candidates, track, self._language)
                    candidates.remove(result)
                    key = (provider.name, result.id)
                    if key not in seen:
                        seen.add(key)
                        yield result
            except (ProviderError, ValueError, OSError) as exc:
                self._log.warning("match search failed", provider=provider.name, error=str(exc))

    def select_match(
        self, track: Track, result: SearchResult, cancelled: Callable[[], bool]
    ) -> Lyrics:
        access, cancelled = self._lookup(cancelled)
        if cancelled() or result.provider not in access.providers:
            raise NoLyricsError("Unavailable match")
        provider = self._factory.create(result.provider)
        lyrics = self._pipeline.run(provider.download(result), provider.name)
        if not provider.validate(lyrics) or cancelled():
            raise NoLyricsError("Unusable lyric match")
        if access.cache:
            self._cache.put_lyrics(track, lyrics)
        return lyrics

    def fetch_lyrics_async(self, track: Track) -> concurrent.futures.Future[Lyrics]:
        """Fetch lyrics on the worker thread (non-blocking for callers)."""
        return self._executor.submit(self.fetch_lyrics, track)

    def close(self) -> None:
        """Shut down the worker pool."""
        self._executor.shutdown(wait=False)

    @staticmethod
    def _pick_best(
        results: list[SearchResult], track: Track, language: str = "original"
    ) -> SearchResult:
        """Choose the best match: prefer synced, non-instrumental, duration-matched."""
        if len(results) == 1:
            return results[0]

        def score(result: SearchResult) -> tuple[int, int]:
            points = language_bonus(result.extra.get("lrc", ""), language)
            if track.duration_ms and result.duration_ms:
                diff = abs(result.duration_ms - track.duration_ms)
                if diff <= _DURATION_TOLERANCE_MS:
                    points += 10
                elif diff <= 2 * _DURATION_TOLERANCE_MS:
                    points += 5
            if result.extra.get("synced") == "true":
                points += 16
            if result.extra.get("instrumental") == "true":
                points -= 6
            if result.title.casefold() == track.title.casefold():
                points += 8
            if result.artist.casefold() == track.artist.casefold():
                points += 6
            return points, -abs(result.duration_ms - track.duration_ms)

        return max(results, key=score)
