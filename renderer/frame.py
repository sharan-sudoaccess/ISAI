"""Frame and cell models plus the frame buffer.

A Frame is a dense, immutable-ish grid of Cells. ``None`` cells are used by
the diffing Screen to mean "unchanged from the previous frame", which lets the
screen emit only what changed.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from wcwidth import iter_graphemes

from config.languages import needs_shaping
from config.settings import LanguageConfig
from lyrics.model import LyricLine
from utils.text import char_width, display_width, truncate


@dataclass(frozen=True, slots=True)
class Style:
    """Text styling: colors are hex strings like ``#1DB954`` or None."""

    fg: str | None = None
    bg: str | None = None
    bold: bool = False
    dim: bool = False
    italic: bool = False
    glow: bool = False
    transparent_bg: bool = False


@dataclass(frozen=True, slots=True)
class Cell:
    """A single terminal cell: one display character plus style."""

    char: str
    style: Style = Style()


@dataclass(frozen=True, slots=True)
class ImagePlacement:
    """Placement of a PNG image on the frame (album artwork)."""

    png: bytes
    x: int
    y: int
    width_cells: int
    height_cells: int
    z: int = 0  # -1 = behind text, 0 = on top


@dataclass(frozen=True, slots=True)
class Label:
    text: str
    left: int
    width: int
    rows: int
    center: bool
    color: str
    bold: bool
    highlight: int | None
    pending: str
    scale: float
    language: LanguageConfig = LanguageConfig()
    source_start: int = 0
    transition: tuple[int, float] | None = None


def slide_offset(distance: float, cell: tuple[int, int] | None) -> tuple[int, int]:
    """Split a vertical shift into whole rows and a Kitty pixel offset."""
    if not cell or not cell[1]:
        return round(distance), 0
    return divmod(round(distance * cell[1]), cell[1])


class Frame:
    """A rectangular grid of cells to be displayed."""

    __slots__ = (
        "language",
        "width",
        "height",
        "labels",
        "extra_labels",
        "offsets",
        "clicks",
        "cells",
        "artwork_placement",
        "background_placement",
    )

    def __init__(
        self, width: int, height: int, language: LanguageConfig = LanguageConfig()
    ) -> None:
        self.language = language
        self.labels: dict[int, Label] = {}
        self.extra_labels: list[tuple[int, Label]] = []
        self.offsets: dict[int, int] = {}
        self.clicks: dict[tuple[int, int], str] = {}
        self.width = width
        self.height = height
        self.cells: list[list[Cell | None]] = [[None] * width for _ in range(height)]
        self.artwork_placement: ImagePlacement | None = None
        self.background_placement: ImagePlacement | None = None

    def put(self, x: int, y: int, char: str, style: Style) -> None:
        """Set one cell at (x, y). Out-of-bounds writes are ignored."""
        if not (0 <= x < self.width and 0 <= y < self.height):
            return
        self.cells[y][x] = Cell(char=char, style=style)

    def put_text(self, x: int, y: int, text: str, style: Style) -> None:
        """Write ``text`` at (x, y), advancing by display width per char."""
        cursor = x
        for char in iter_graphemes(text):
            width = char_width(char)
            if not width:
                continue
            if cursor + width > self.width:
                break
            self.put(cursor, y, char, style)
            if width > 1:
                for extra in range(1, width):
                    self.put(cursor + extra, y, "", style)
            cursor += width

    def put_ui(
        self, x: int, y: int, text: str, style: Style, width: int, *, center: bool = False
    ) -> None:
        """Shape interface text independently of the song language and direction."""
        width = min(width, self.width - x)
        if width <= 0 or x < 0 or not 0 <= y < self.height:
            return
        if style.bg:
            self.put_text(x, y, " " * width, style)
        self.label(y, text, style, x, x + width, center=center, language=LanguageConfig())

    def label(
        self,
        y: int,
        text: str,
        style: Style,
        left: int,
        right: int,
        *,
        center: bool = True,
        rows: int = 1,
        highlight: int | None = None,
        pending: str = "#dddddd",
        scale: float = 1.0,
        shaped: bool = False,
        source_start: int = 0,
        language: LanguageConfig | None = None,
    ) -> None:
        """Keep the full string for shaping and a grapheme-safe text fallback."""
        if not 0 <= y < self.height or right <= left:
            return
        width = right - left
        language = language or self.language
        if language.engine != "text" and (shaped or needs_shaping(text)):
            label = Label(
                text,
                left,
                width,
                min(rows, self.height - y),
                center,
                style.fg or "#ffffff",
                style.bold,
                highlight,
                pending,
                scale,
                language,
                source_start,
            )
            # A gallery row can hold multiple independent shaped captions.
            if y in self.labels and (
                self.labels[y].left + self.labels[y].width <= left or right <= self.labels[y].left
            ):
                self.extra_labels.append((y, label))
            else:
                self.labels[y] = label
        visible = truncate(text, width)
        x = left + (width - display_width(visible)) // 2 if center else left
        self.put_text(x, y, visible, style)
        if highlight is not None and highlight < len(visible):
            self.put_text(
                x + display_width(visible[:highlight]),
                y,
                visible[highlight:],
                replace(style, fg=pending),
            )

    def fade_word(self, line: LyricLine, position: int) -> None:
        """Blend the newest timed span without changing layout or logical offsets."""
        for i in range(len(line.spans) - 1, -1, -1):
            stamp, end = line.spans[i]
            if stamp > position:
                continue
            elapsed = position - stamp
            if elapsed >= 160:
                return
            start = line.spans[i - 1][1] if i else 0
            break
        else:
            return

        def fade(label: Label) -> Label:
            if not label.highlight or label.source_start >= end:
                return label
            local = max(0, start - label.source_start)
            if local < label.highlight:
                return replace(label, transition=(local, (elapsed // 20 + 1) / 9))
            return label

        for y, label in self.labels.items():
            self.labels[y] = fade(label)
        for j, (y, label) in enumerate(self.extra_labels):
            self.extra_labels[j] = (y, fade(label))

    def fill(self, style: Style) -> None:
        """Fill the whole frame with ``style`` blank cells."""
        self.offsets.clear()
        self.labels.clear()
        self.extra_labels.clear()
        blank = Cell(" ", style)
        for y in range(self.height):
            self.cells[y] = [blank] * self.width

    def clear(self) -> None:
        """Reset every cell to None (unchanged)."""
        self.offsets.clear()
        self.labels.clear()
        self.extra_labels.clear()
        for y in range(self.height):
            self.cells[y] = [None] * self.width


@dataclass(frozen=True, slots=True)
class WrappedLyric:
    # Original code-point indices keep enhanced LRC timing independent of layout.
    parts: tuple[tuple[int, str], ...]
    scale: float
    language: LanguageConfig | None = None
    line_rows: int = 2

    @property
    def rows(self) -> int:
        return self.line_rows * len(self.parts)

    def draw(
        self,
        frame: Frame,
        top: int,
        left: int,
        right: int,
        style: Style,
        highlight: int | None,
        pending: str,
    ) -> None:
        for i, (start, part) in enumerate(self.parts):
            lit = None if highlight is None else min(len(part), max(0, highlight - start))
            frame.label(
                top + self.line_rows * i,
                part,
                style,
                left,
                right,
                rows=self.line_rows,
                highlight=lit,
                pending=pending,
                scale=self.scale,
                shaped=True,
                language=self.language,
                source_start=start,
            )
