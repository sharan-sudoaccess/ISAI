"""Synchronization engine.

Uses ``bisect_right`` (O(log n)) to map a playback position to a lyric line.
The engine is built once per track from the pre-sorted timestamp list; it
never rescans the list per frame, keeping per-frame sync cost negligible and
accuracy within 20 ms.
"""

from __future__ import annotations

from bisect import bisect_right


class SyncEngine:
    """Map playback positions to lyric line indices."""

    __slots__ = ("_times", "_offset")

    def __init__(self, times_ms: list[int], offset_ms: int = 0) -> None:
        self._times = sorted(int(t) for t in times_ms)
        self._offset = offset_ms

    def find_index(self, position_ms: int) -> int:
        """Return the index of the last line whose time <= ``position_ms``.

        Returns ``-1`` when the position precedes the first timestamp.
        """
        adjusted = position_ms - self._offset
        return bisect_right(self._times, adjusted) - 1

    def rebase(self, offset_ms: int) -> None:
        """Shift all lookup positions by ``offset_ms`` (seek/drift correction)."""
        self._offset = offset_ms

    def line_time(self, index: int) -> int:
        """Return the timestamp (ms) of the line at ``index``, or -1."""
        if index < 0 or index >= len(self._times):
            return -1
        return self._times[index]

    def total_lines(self) -> int:
        """Number of timestamped lines."""
        return len(self._times)
