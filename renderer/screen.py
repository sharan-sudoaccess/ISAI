"""Screen: emits Frames to the terminal with row-level diffing.

Only changed rows are redrawn and the whole repaint is written in a single
``write`` call, which prevents flicker at 60 FPS. Terminal resizes are
detected by checking dimensions each frame.
"""

from __future__ import annotations

import fcntl
import struct
import termios
from threading import RLock
from typing import TYPE_CHECKING

from renderer.frame import Cell, Frame, Style
from renderer.typography import render_label
from utils.log import LogManager

if TYPE_CHECKING:
    from wrappers.kitty import KittyWrapper


class Screen:
    """Full-repaint terminal screen with diff and resize support."""

    def __init__(self, kitty: KittyWrapper, log: LogManager) -> None:
        self._kitty = kitty
        self._log = log
        self._lock = RLock()
        self._previous: list[list[Cell | None]] | None = None
        self.cell_ratio = 2.0
        self._cell_px = kitty._cell_px
        self._sent_labels: dict[int, tuple[bytes, int, int, int, int, int]] = {}
        self._mouse = False
        self._previous_size: tuple[int, int] | None = None
        self._sent_background: tuple[bytes, int, int, int, int] | None = None
        self._sent_box: tuple[bytes, int, int, int, int] | None = None

    # -- lifecycle ------------------------------------------------------------

    def enter(self, mouse: bool = False) -> None:
        """Enter alternate screen and hide the cursor."""
        self._kitty.enter_alt_screen()
        self._kitty.hide_cursor()
        self.set_mouse(mouse)

    def set_mouse(self, enabled: bool) -> None:
        """Keep standard-view text selectable outside of settings."""
        if enabled != self._mouse:
            self._kitty.mouse(enabled)
            self._mouse = enabled

    def exit(self) -> None:
        """Restore the main screen and show the cursor."""
        self.set_mouse(False)
        self._kitty.show_cursor()
        self._kitty.exit_alt_screen()
        self._kitty.flush()

    # -- size ------------------------------------------------------------------

    @property
    def graphic_cell(self) -> tuple[int, int] | None:
        """Return the real cell dimensions only when we can render shaped strips."""
        return self._cell_px if self._kitty.supports_graphics() else None

    def size(self) -> tuple[int, int]:
        """Return terminal size as (columns, rows)."""
        try:
            payload = struct.pack("HHHH", 0, 0, 0, 0)
            data = fcntl.ioctl(self._kitty._out.fileno(), termios.TIOCGWINSZ, payload)
            rows, cols, pixel_width, pixel_height = struct.unpack("HHHH", data)
            if rows and cols and pixel_width and pixel_height:
                self._cell_px = round(pixel_width / cols), round(pixel_height / rows)
                self.cell_ratio = max(1.0, min(3.0, pixel_height * cols / (pixel_width * rows)))
            if cols and rows:
                return cols, rows
        except (OSError, ValueError):
            pass
        import shutil

        size = shutil.get_terminal_size((80, 24))
        return size.columns, size.lines

    def handle_resize(self) -> bool:
        """Return True and consume the flag when the terminal was resized."""
        return self.size() != self._previous_size

    # -- repaint ---------------------------------------------------------------

    def repaint(self, frame: Frame) -> None:
        """Render ``frame``, redrawing only rows that changed."""
        current_size = (frame.width, frame.height)
        if self._previous_size != current_size:
            if self._previous_size and self._kitty.supports_graphics():
                self._kitty._out.write(self._kitty.clear_images())
            self._sent_labels.clear()
            self._kitty.clear_screen()
            self._previous_size = current_size
            self._previous = None
            self._sent_background = None
            self._sent_box = None

        with self._lock:
            sequence = ""
            background = frame.background_placement
            if self._kitty.supports_graphics():
                if background is not None:
                    signature = (
                        background.png,
                        background.x,
                        background.y,
                        background.width_cells,
                        background.height_cells,
                    )
                    if signature != self._sent_background:
                        # Replace only this layer. Animated backgrounds must not
                        # evict the cover or force every lyric to be retransmitted.
                        if self._sent_background is not None:
                            sequence += self._kitty.delete_image(8999)
                        sequence += self._kitty.image_png(
                            background.png,
                            background.x,
                            background.y,
                            background.width_cells,
                            background.height_cells,
                            z=-1,
                            image_id=8999,
                        )
                        self._sent_background = signature
                elif self._sent_background is not None:
                    sequence += self._kitty.delete_image(8999)
                    self._sent_background = None
                if frame.artwork_placement is None and self._sent_box:
                    sequence += self._kitty.delete_image(9000)
                    self._sent_box = None
                sequence += self._labels(frame)
            sequence += self._diff(frame)
            if frame.artwork_placement is not None and self._kitty.supports_graphics():
                placement = frame.artwork_placement
                signature = (
                    placement.png,
                    placement.x,
                    placement.y,
                    placement.width_cells,
                    placement.height_cells,
                )
                if signature != self._sent_box:
                    if self._sent_box is not None:
                        sequence += self._kitty.delete_image(9000)
                    sequence += self._kitty.image_png(
                        placement.png,
                        placement.x,
                        placement.y,
                        placement.width_cells,
                        placement.height_cells,
                        z=placement.z,
                        image_id=9000,
                    )
                    self._sent_box = signature
            if sequence:
                self._kitty._out.write(sequence)
                self._kitty.flush()
            self._previous = [row[:] for row in frame.cells]

    # -- internals ---------------------------------------------------------------

    def _labels(self, frame: Frame) -> str:
        parts = []
        current = {}
        strips = [(y, y, label) for y, label in frame.labels.items()]
        strips.extend(
            (frame.height + i, y, label) for i, (y, label) in enumerate(frame.extra_labels)
        )
        for slot, y, label in strips:
            png = render_label(label, self._cell_px)
            if not png:
                continue
            # Suppress the fallback only after the complete line has shaped.
            row = frame.cells[y]
            for x in range(label.left, label.left + label.width):
                cell = row[x]
                if cell and cell.char != " ":
                    row[x] = Cell(" ", cell.style)
            current[slot] = (png, label.left, label.width, label.rows, frame.offsets.get(y, 0), y)
        for slot, old in self._sent_labels.items():
            if current.get(slot) != old:
                parts.append(self._kitty.delete_image(10000 + slot))
        for slot, item in current.items():
            if self._sent_labels.get(slot) != item:
                data, left, width, rows, shift, y = item
                parts.append(
                    self._kitty.image_png(
                        data, left, y, width, rows, z=1, image_id=10000 + slot, y_offset=shift
                    )
                )
        self._sent_labels = current
        return "".join(parts)

    def _diff(self, frame: Frame) -> str:
        parts: list[str] = []
        for y in range(frame.height):
            row = frame.cells[y]
            previous_row = None
            if self._previous is not None and y < len(self._previous):
                previous_row = self._previous[y]
            if previous_row == row:
                continue
            parts.append(self._kitty.move_to(0, y))
            parts.append(self._emit_row(row))
            parts.append(self._kitty.reset())
        return "".join(parts)

    def _emit_row(self, row: list[Cell | None]) -> str:
        parts: list[str] = []
        current_style: Style | None = None
        for cell in row:
            if cell is None:
                continue
            if cell.style != current_style:
                parts.append(self._kitty.sgr(cell.style))
                current_style = cell.style
            parts.append(cell.char)
        return "".join(parts)
