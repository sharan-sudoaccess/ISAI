"""Kitty terminal wrapper: ANSI emission + Kitty graphics protocol.

This adapter owns every escape sequence in the project. It writes to a
``TextIO`` and can build reusable escape strings for the renderer/screen.
"""

from __future__ import annotations

import base64
import os
import sys
from typing import TextIO

from renderer.frame import Style

_CSI = "\x1b["
_GRAPHICS = "\x1b_"  # APC start — kitty graphics protocol commands open with ESC _
_ST = "\x1b\\"  # ST — terminates a kitty graphics protocol command


def hex_to_rgb(value: str | None) -> tuple[int, int, int] | None:
    """Parse ``#RRGGBB`` (or ``RRGGBB``) into an RGB tuple; None on failure."""
    if not value:
        return None
    raw = value.lstrip("#")
    if len(raw) != 6:
        return None
    try:
        return int(raw[0:2], 16), int(raw[2:4], 16), int(raw[4:6], 16)
    except ValueError:
        return None


class KittyWrapper:
    """All terminal output flows through this wrapper."""

    def __init__(
        self,
        out: TextIO | None = None,
        cell_px: tuple[int, int] = (12, 24),
    ) -> None:
        self._out = out if out is not None else sys.stdout
        self._cell_px = cell_px

    # -- raw sequences ------------------------------------------------------

    def mouse(self, enabled: bool) -> None:
        mode = "h" if enabled else "l"
        self._write(f"{_CSI}?1000{mode}{_CSI}?1006{mode}")

    def enter_alt_screen(self) -> None:
        self._write(f"{_CSI}?1049h")

    def exit_alt_screen(self) -> None:
        self._write(f"{_CSI}?1049l")

    def hide_cursor(self) -> None:
        self._write(f"{_CSI}?25l")

    def show_cursor(self) -> None:
        self._write(f"{_CSI}?25h")

    def clear_screen(self) -> None:
        self._write(f"{_CSI}2J{_CSI}H")

    def move_to(self, x: int, y: int) -> str:
        """Escape sequence to move the cursor to cell (x, y) (1-based)."""
        return f"{_CSI}{max(1, y + 1)};{max(1, x + 1)}H"

    def sgr(self, style: Style) -> str:
        """Escape sequence enabling ``style`` (SGR parameters)."""
        params: list[str] = ["0"]
        if style.bold:
            params.append("1")
        if style.dim:
            params.append("2")
        if style.italic:
            params.append("3")
        fg = hex_to_rgb(style.fg)
        if fg is not None:
            params.append(f"38;2;{fg[0]};{fg[1]};{fg[2]}")
        if style.transparent_bg:
            params.append("49")
        else:
            bg = hex_to_rgb(style.bg)
            if bg is not None:
                params.append(f"48;2;{bg[0]};{bg[1]};{bg[2]}")
        return f"{_CSI}{';'.join(params)}m" if params else f"{_CSI}0m"

    def reset(self) -> str:
        """Reset all styling."""
        return f"{_CSI}0m"

    def styled(self, text: str, style: Style) -> str:
        """Wrap ``text`` in SGR for ``style`` and reset afterwards."""
        return f"{self.sgr(style)}{text}{self.reset()}"

    def image_png(
        self,
        png_bytes: bytes,
        x: int,
        y: int,
        width_cells: int,
        height_cells: int,
        z: int = 0,
        image_id: int | None = None,
        y_offset: int = 0,
    ) -> str:
        """Escape sequence that displays a PNG at (x, y) sized in cells.

        ``z=-1`` places the image behind terminal text (background layer);
        ``z=0`` places it on top.
        """
        if not png_bytes:
            return ""
        encoded = base64.b64encode(png_bytes).decode("ascii")
        # Offset strips are already rasterized at the native cell resolution.
        size = f"Y={y_offset}" if y_offset else f"c={width_cells},r={height_cells}"
        header = f"Gf=100,a=T,t=d,{size},C=1,q=2,z={z}"
        if image_id is not None:
            header += f",i={image_id}"
        chunks: list[str] = []
        for index in range(0, len(encoded), 4096):
            if index:
                header = "Gq=2"
            payload = encoded[index : index + 4096]
            last = index + 4096 >= len(encoded)
            chunks.append(f"{_GRAPHICS}{header}{',m=0' if last else ',m=1'};{payload}{_ST}")
        return self.move_to(x, y) + "".join(chunks)

    def delete_image(self, image_id: int) -> str:
        return f"{_GRAPHICS}Ga=d,d=I,i={image_id},q=2{_ST}"

    def clear_images(self) -> str:
        """Escape sequence that deletes every image in the terminal."""
        return f"{_GRAPHICS}Ga=d{_ST}"

    # -- environment ---------------------------------------------------------

    def supports_graphics(self) -> bool:
        """True when running in a terminal that speaks the kitty protocol."""
        term = os.environ.get("TERM", "")
        return "kitty" in term or os.environ.get("KITTY_WINDOW_ID") is not None

    def flush(self) -> None:
        self._out.flush()

    def refresh(self) -> None:
        """Force a full redraw from the terminal side."""
        self._write(f"{_CSI}?2026l")  # stop synchronous paint, if any

    # -- internals ------------------------------------------------------------

    def _write(self, sequence: str) -> None:
        self._out.write(sequence)
