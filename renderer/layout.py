"""Centered lyric layout math.

Everything here is pure geometry over terminal cell coordinates and display
widths; it knows nothing about how text is rendered.
"""

from __future__ import annotations

from utils.text import display_width
from utils.text import truncate as truncate_text


class Layout:
    """Compute row/column anchors for centered, scrollable lyric blocks."""

    __slots__ = ("_width", "_height")

    def __init__(self, width: int = 80, height: int = 24) -> None:
        self._width = width
        self._height = height

    @property
    def width(self) -> int:
        return self._width

    @property
    def height(self) -> int:
        return self._height

    def resize(self, width: int, height: int) -> None:
        """Update the terminal dimensions."""
        self._width = max(1, width)
        self._height = max(1, height)

    def anchor_row(self, n_previous: int, n_following: int) -> int:
        """Row where the *current* line should start.

        Prefers centering vertically while keeping ``n_previous`` rows above
        and ``n_following`` rows below on screen.
        """
        ideal = max(n_previous, (self._height - 1) // 2)
        max_row = self._height - 1 - n_following
        return max(0, min(ideal, max_row))

    def center_col(self, text: str) -> int:
        """Column where ``text`` starts when horizontally centered."""
        return max(0, (self._width - display_width(text)) // 2)

    def truncate(self, text: str, max_width: int | None = None) -> str:
        """Fit ``text`` to ``max_width`` columns (default: full width)."""
        return truncate_text(text, max_width if max_width is not None else self._width)

    def fits(self, text: str) -> bool:
        """True when ``text`` fits on one line."""
        return display_width(text) <= self._width

    def progress_bar_width(self, fill_ratio: float) -> int:
        """Number of filled cells for a progress ratio in [0, 1]."""
        return int(self._width * max(0.0, min(1.0, fill_ratio)))
