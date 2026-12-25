"""Time measurement and frame pacing helpers."""

from __future__ import annotations

import time
from collections.abc import Callable


class Stopwatch:
    """Measure elapsed wall-clock time in milliseconds."""

    __slots__ = ("_start", "_now")

    def __init__(self, now: Callable[[], float] = time.perf_counter) -> None:
        self._now = now
        self._start = now()

    def reset(self) -> float:
        """Reset and return the elapsed milliseconds since construction."""
        previous = self._start
        self._start = self._now()
        return (self._start - previous) * 1000.0

    def elapsed_ms(self) -> float:
        """Milliseconds since construction (or last reset)."""
        return (self._now() - self._start) * 1000.0


class FramePacer:
    """Pace a render loop to a target frame rate without busy-waiting."""

    __slots__ = ("_frame_ns", "_next_deadline", "_now")

    def __init__(self, fps: int, now: Callable[[], float] = time.perf_counter_ns) -> None:
        if fps <= 0:
            raise ValueError(f"fps must be positive, got {fps}")
        self._frame_ns = int(1_000_000_000 / fps)
        self._now = now
        self._next_deadline = now()

    def tick(self) -> None:
        """Sleep until the next frame slot begins, then advance the schedule."""
        self._next_deadline += self._frame_ns
        sleep_ns = self._next_deadline - self._now()
        if sleep_ns > 0:
            time.sleep(sleep_ns / 1_000_000_000)
        else:
            self._next_deadline = self._now()


class FpsMeter:
    """Sliding-window frames-per-second counter."""

    __slots__ = ("_window_ms", "_frames", "_window_start", "_now")

    def __init__(self, window_ms: int = 1000, now: Callable[[], float] = time.perf_counter) -> None:
        self._window_ms = window_ms
        self._now = now
        self._frames = 0
        self._window_start = now()

    def tick(self) -> float | None:
        """Record one frame; return the fps every window boundary, else None."""
        self._frames += 1
        elapsed = (self._now() - self._window_start) * 1000.0
        if elapsed < self._window_ms:
            return None
        fps = self._frames * 1000.0 / elapsed
        self._frames = 0
        self._window_start = self._now()
        return fps


class PlaybackClock:
    """Extrapolated playback clock.

    Between playerctl polls (250 ms) the clock advances using a monotonic
    timer, so the rendered position stays smooth and sync stays within ~20 ms.
    Pause freezes the position; seek/resume rebases it.
    """

    __slots__ = ("_now", "_playing", "_base_ms", "_t0")

    def __init__(self, now: Callable[[], float] = time.perf_counter) -> None:
        self._now = now
        self._playing = False
        self._base_ms = 0.0
        self._t0 = now()

    def update(self, playing: bool, position_ms: int) -> None:
        """Rebase the clock from a polled playback sample."""
        self._playing = playing
        self._base_ms = float(position_ms)
        self._t0 = self._now()

    def position_ms(self) -> int:
        """Current extrapolated position in milliseconds."""
        if not self._playing:
            return int(self._base_ms)
        return int(self._base_ms + (self._now() - self._t0) * 1000.0)

    def playing(self) -> bool:
        return self._playing

    def reset(self, position_ms: int = 0) -> None:
        """Reset the clock (track change)."""
        self.update(False, position_ms)
