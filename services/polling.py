"""PollingService (T1): polls the player and publishes playback events."""

from __future__ import annotations

import queue
import threading
import time

from lyrics.model import PlaybackState, Track
from utils.errors import PlayerError, PlayerUnavailableError
from utils.events import EventBus, EventType
from utils.log import LogManager
from wrappers.base import SpotifySource

_SEEK_THRESHOLD_MS = 650


class PollingService:
    """Poll the MPRIS player and translate changes into events."""

    def __init__(
        self,
        source: SpotifySource,
        bus: EventBus,
        log: LogManager,
        interval_ms: int = 250,
        commands: queue.Queue[str] | None = None,
    ) -> None:
        self._commands = commands
        self._source = source
        self._bus = bus
        self._log = log.child("poll")
        self._interval_ms = interval_ms
        self._last_track: Track | None = None
        self._last_playing: bool | None = None
        self._last_position_ms: int | None = None
        self._sample_at = 0.0
        self._available = False

    def run(self, stop: threading.Event) -> None:
        """Poll until ``stop`` is set."""
        while not stop.is_set():
            try:
                self._poll()
            except (PlayerUnavailableError, PlayerError) as exc:
                if self._available:
                    self._log.warning("player error", error=str(exc))
                self.set_unavailable()
            if self._commands is None:
                stop.wait(self._interval_ms / 1000.0)
                continue
            try:
                command = self._commands.get(timeout=self._interval_ms / 1000.0)
                self._source.control(command)
            except queue.Empty:
                pass
            except (PlayerError, PlayerUnavailableError) as exc:
                self._log.warning("control failed", error=str(exc))

    def _poll(self) -> None:
        track = self._source.get_track()
        playback = self._source.get_playback()
        self.accept(track, playback)

    def accept(self, track: Track, playback: PlaybackState, *, seeked: bool = False) -> None:
        now = time.monotonic()
        elapsed = round((now - self._sample_at) * 1000) if self._last_playing else 0
        self._sample_at = now
        self._set_available()

        previous, self._last_track = self._last_track, track
        if previous is None or track.track_id != previous.track_id:
            self._last_playing = None
            self._last_position_ms = None
            self._bus.publish(EventType.TRACK_CHANGED, track)
            self._bus.publish(
                EventType.PLAYBACK_STARTED if playback.playing else EventType.PLAYBACK_PAUSED,
                playback,
            )
            self._last_playing = playback.playing
            self._last_position_ms = playback.position_ms
            return

        # Some players publish artwork and duration after the title. Keep
        # the current lyric selection and playback clock on these updates.
        if track != previous:
            self._bus.publish(EventType.METADATA_UPDATED, track)

        if self._last_playing is not None and playback.playing != self._last_playing:
            self._bus.publish(
                EventType.PLAYBACK_STARTED if playback.playing else EventType.PLAYBACK_PAUSED,
                playback,
            )
        self._last_playing = playback.playing

        if self._last_position_ms is not None:
            predicted = self._last_position_ms + elapsed
            if seeked or abs(playback.position_ms - predicted) > _SEEK_THRESHOLD_MS:
                self._bus.publish(EventType.SEEKED, playback)
            else:
                self._bus.publish(EventType.POSITION, playback)
        self._last_position_ms = playback.position_ms

    def _set_available(self) -> None:
        if not self._available:
            self._available = True
            self._bus.publish(EventType.PLAYER_AVAILABLE)

    def set_unavailable(self) -> None:
        if self._available:
            self._available = False
            self._last_track = None
            self._last_playing = None
            self._last_position_ms = None
            self._bus.publish(EventType.PLAYER_UNAVAILABLE)
