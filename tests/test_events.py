"""Tests for the event bus."""

from utils.events import EventBus, EventType


def test_publish_delivers_payload() -> None:
    bus = EventBus()
    received = []
    bus.subscribe(EventType.TRACK_CHANGED, lambda event: received.append(event.payload))
    bus.publish(EventType.TRACK_CHANGED, {"id": "abc"})
    assert received == [{"id": "abc"}]


def test_publish_isolated_by_type() -> None:
    bus = EventBus()
    track_events = []
    theme_events = []
    bus.subscribe(EventType.TRACK_CHANGED, lambda e: track_events.append(e))
    bus.subscribe(EventType.THEME_CHANGED, lambda e: theme_events.append(e))
    bus.publish(EventType.THEME_CHANGED, "dracula")
    assert track_events == []
    assert len(theme_events) == 1


def test_unsubscribe_stops_delivery() -> None:
    bus = EventBus()
    received = []
    sub_id = bus.subscribe(EventType.SEEKED, lambda e: received.append(e.payload))
    bus.publish(EventType.SEEKED, 1)
    bus.unsubscribe(sub_id)
    bus.publish(EventType.SEEKED, 2)
    assert received == [1]


def test_event_carries_timestamp() -> None:
    bus = EventBus(now=lambda: 1234)
    events = []
    bus.subscribe(EventType.LYRICS_LOADED, lambda e: events.append(e))
    bus.publish(EventType.LYRICS_LOADED, None)
    assert events[0].at_ms == 1234


def test_clear_removes_everything() -> None:
    bus = EventBus()
    received = []
    bus.subscribe(EventType.FRAME_READY, lambda e: received.append(e))
    bus.clear()
    bus.publish(EventType.FRAME_READY, None)
    assert received == []
