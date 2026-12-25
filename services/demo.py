"""Silent, offline playback simulation for previewing the interface."""

import queue
import threading
from bisect import bisect_right
from pathlib import Path

from lyrics.model import LyricLine, Lyrics, PlaybackState, Track
from utils.events import EventBus, EventType
from utils.timing import PlaybackClock

CAPTIONS = (
    "Welcome to Music Aesthetic",
    "This is a silent preview",
    "The active line follows the clock",
    "Press space to pause or resume",
    "Use p and n to move between lines",
    "Press t to explore the themes",
    "Resize the window to try a smaller view",
    "Press q to close the preview",
)


def preview(
    bus: EventBus,
    commands: queue.Queue[str],
    stop: threading.Event,
    *,
    lyrics: Lyrics | None = None,
    start_index: int = 0,
) -> None:
    if lyrics is None:
        lines = tuple(LyricLine(i * 4000, text, i) for i, text in enumerate(CAPTIONS))
        lyrics = Lyrics(lines, "preview")
    times = [line.time_ms for line in lyrics.lines]
    duration = max([times[-1], *(stamp for stamp, _ in lyrics.lines[-1].spans)]) + 4000
    track = Track(
        "preview",
        lyrics.meta.get("ti", "After Hours"),
        lyrics.meta.get("ar", "Music Aesthetic"),
        album="Offline preview",
        duration_ms=duration,
        art_url=Path(__file__).with_name("after-hours.png").resolve().as_uri(),
    )
    bus.publish(EventType.PLAYER_AVAILABLE)
    bus.publish(EventType.TRACK_CHANGED, track)
    bus.publish(EventType.LYRICS_LOADED, (track, lyrics))
    clock = PlaybackClock()
    clock.update(True, times[start_index] if 0 < start_index < len(times) else 0)
    while not stop.is_set():
        bus.publish(EventType.POSITION, PlaybackState(clock.playing(), clock.position_ms()))
        try:
            command = commands.get(timeout=0.1)
        except queue.Empty:
            if clock.position_ms() >= duration:
                clock.update(True, 0)
                bus.publish(EventType.SEEKED, PlaybackState(True, 0))
            continue
        if command.startswith("seek:"):
            clock.update(clock.playing(), min(duration - 1, max(0, int(command[5:]))))
        elif command == "play-pause":
            clock.update(not clock.playing(), clock.position_ms())
        else:
            step = 1 if command == "next" else -1
            index = bisect_right(times, clock.position_ms()) - 1
            clock.update(clock.playing(), times[(index + step) % len(times)])
        if command != "play-pause":
            bus.publish(EventType.SEEKED, PlaybackState(clock.playing(), clock.position_ms()))
