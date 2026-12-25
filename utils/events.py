"""Event bus for decoupled inter-thread communication.

The bus is the single coordination point between the four runtime threads.
Subscribers run synchronously on the publisher's thread, so handlers must be
cheap. Heavy work (downloads, rendering) is queued in the owning service
thread instead of running inline.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from enum import Enum
from typing import Any

SubscriberId = int
Handler = Callable[["Event"], None]


class EventType(Enum):
    """All event kinds published on the bus."""

    TRACK_CHANGED = "track_changed"
    METADATA_UPDATED = "metadata_updated"
    PLAYBACK_STARTED = "playback_started"
    PLAYBACK_PAUSED = "playback_paused"
    PLAYBACK_RESUMED = "playback_resumed"
    POSITION = "position"
    SEEKED = "seeked"
    LYRICS_LOADED = "lyrics_loaded"
    MATCH_REQUEST = "match_request"
    MATCH_UPDATE = "match_update"
    LYRICS_FAILED = "lyrics_failed"
    ARTWORK_READY = "artwork_ready"
    PLAYER_AVAILABLE = "player_available"
    PLAYER_UNAVAILABLE = "player_unavailable"
    FRAME_READY = "frame_ready"
    LANGUAGE_CHANGED = "language_changed"
    MOTION_CHANGED = "motion_changed"
    THEME_CHANGED = "theme_changed"
    WINDOW_RESIZED = "window_resized"


@dataclass(frozen=True, slots=True)
class Event:
    """An immutable event delivered to subscribers."""

    type: EventType
    payload: Any
    at_ms: int


class EventBus:
    """Thread-safe publish/subscribe bus."""

    def __init__(self, now: Callable[[], int] = lambda: int(time.monotonic() * 1000)) -> None:
        self._lock = threading.RLock()
        self._subscribers: dict[EventType, dict[SubscriberId, Handler]] = {
            event_type: {} for event_type in EventType
        }
        self._next_id: int = 0
        self._now = now

    def subscribe(self, type_: EventType, handler: Handler) -> SubscriberId:
        """Register ``handler`` for ``type_`` and return a subscription id."""
        with self._lock:
            self._next_id += 1
            sub_id = self._next_id
            self._subscribers[type_][sub_id] = handler
            return sub_id

    def unsubscribe(self, sub_id: SubscriberId) -> None:
        """Remove a subscription by id from every event type."""
        with self._lock:
            for handlers in self._subscribers.values():
                handlers.pop(sub_id, None)

    def publish(self, type_: EventType, payload: Any = None) -> None:
        """Deliver an event to all subscribers of ``type_`` synchronously."""
        event = Event(type=type_, payload=payload, at_ms=self._now())
        with self._lock:
            handlers = list(self._subscribers[type_].values())
        for handler in handlers:
            handler(event)

    def clear(self) -> None:
        """Remove all subscriptions."""
        with self._lock:
            for handlers in self._subscribers.values():
                handlers.clear()
