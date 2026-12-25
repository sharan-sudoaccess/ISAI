"""LyricsService (T2): downloads lyrics on track change (own thread)."""

from __future__ import annotations

import queue
import threading

from lyrics.matches import MatchRequest
from lyrics.model import Track
from utils.errors import NoLyricsError
from utils.events import Event, EventBus, EventType
from utils.log import LogManager
from wrappers.lyrics import LyricsWrapper


class LyricsService:
    """Consume track-change events and publish loaded lyrics."""

    def __init__(self, wrapper: LyricsWrapper, bus: EventBus, log: LogManager) -> None:
        self._wrapper = wrapper
        self._bus = bus
        self._log = log.child("lyrics")
        self._queue: queue.Queue[tuple[Track, str | None, MatchRequest | None]] = queue.Queue()
        self._preference: str | None = None
        self._track: Track | None = None
        bus.subscribe(EventType.MATCH_REQUEST, self._on_request)
        bus.subscribe(EventType.LANGUAGE_CHANGED, self._on_language_changed)
        bus.subscribe(EventType.TRACK_CHANGED, self._on_track_changed)

    def run(self, stop: threading.Event) -> None:
        """Fetch lyrics for queued tracks until ``stop`` is set."""
        while not stop.is_set():
            try:
                track, language, request = self._queue.get(timeout=0.25)
                while True:
                    try:
                        track, language, request = self._queue.get_nowait()
                    except queue.Empty:
                        break
            except queue.Empty:
                continue
            if request:
                self._match(request, stop)
                continue
            self._log.info("fetching lyrics")
            try:
                if language is not None:
                    self._wrapper.set_language(language)
                lyrics = self._wrapper.fetch_lyrics(
                    track, lambda: stop.is_set() or not self._queue.empty()
                )
                if not self._queue.empty():
                    continue
                self._bus.publish(EventType.LYRICS_LOADED, (track, lyrics))
            except NoLyricsError:
                if not self._queue.empty():
                    continue
                self._log.info("no lyrics available")
                self._bus.publish(EventType.LYRICS_FAILED, track)
            except Exception as exc:
                self._log.exception("lyrics fetch crashed", exc)
                self._bus.publish(EventType.LYRICS_FAILED, track)

    def _on_request(self, event: Event) -> None:
        request: MatchRequest = event.payload
        if self._track and request.track.track_id == self._track.track_id:
            self._queue.put((request.track, self._preference, request))

    def _match(self, request: MatchRequest, stop: threading.Event) -> None:
        def cancelled() -> bool:
            return request.cancelled.is_set() or stop.is_set() or not self._queue.empty()

        try:
            if request.selection:
                lyrics = self._wrapper.select_match(request.track, request.selection, cancelled)
                if not cancelled():
                    self._bus.publish(EventType.MATCH_UPDATE, (request, lyrics))
                return
            for result in self._wrapper.matches(request.track, cancelled):
                if cancelled():
                    return
                self._bus.publish(EventType.MATCH_UPDATE, (request, result))
        except Exception as exc:
            self._log.warning("alternate lyrics unavailable", error=str(exc))
        if not cancelled():
            self._bus.publish(EventType.MATCH_UPDATE, (request, None))

    def _on_track_changed(self, event: Event) -> None:
        """Queue a track for fetching (runs on the publisher's thread)."""
        self._track = event.payload
        self._queue.put((event.payload, self._preference, None))

    def _on_language_changed(self, event: Event) -> None:
        self._preference, track = event.payload
        if track:
            self._queue.put((track, self._preference, None))
