"""Render bass-to-treble levels in one or two terminal rows."""

from renderer.frame import Frame, Style
from theme.colors import blend

_BLOCKS = " ▁▂▃▄▅▆▇█"


def draw_spectrum(
    frame: Frame,
    levels: tuple[int, ...],
    x: int,
    y: int,
    width: int,
    rows: int,
    accent: str,
    background: str | None,
    unavailable: bool = False,
    mode: str = "bars",
) -> None:
    if width < 8 or rows < 1 or not levels:
        return

    def style(color: str) -> Style:
        return Style(fg=color, bg=background, transparent_bg=background is None)

    if unavailable:
        text = "CAVA unavailable" if width >= 16 else "No CAVA"
        frame.put_text(x, y + rows - 1, text, style(accent))
        return
    width = min(width, len(levels))
    if mode == "mirror":
        # Reflect the same frequency range about the bass at the center.
        half = (width + 1) // 2
        peaks = tuple(
            max(levels[i * len(levels) // half : (i + 1) * len(levels) // half])
            for i in range(half)
        )
        levels = peaks[::-1] + peaks[width % 2 :]
    floor = style(blend(background or "#11111b", accent, 0.43))
    for i in range(width):
        # Retain peaks when combining adjacent bands in a narrow window.
        peak = max(levels[i * len(levels) // width : (i + 1) * len(levels) // width])
        height = round(peak * rows * 8 / 100)
        if not height:
            frame.put(x + i, y + rows - 1, "·", floor)
            continue
        color = style(blend(accent, "#ffffff", 0.45 * i / max(1, width - 1)))
        if mode == "dots":
            glyphs = "·∘•●"
            for row in range(rows):
                value = min(8, height - row * 8)
                if value > 0:
                    frame.put(x + i, y + rows - 1 - row, glyphs[min(3, (value + 1) // 2)], color)
            continue
        if mode == "wave":
            # Braille dots mark one of four vertical positions in each cell.
            point = min(rows * 4 - 1, height // 2)
            frame.put(x + i, y + rows - 1 - point // 4, "⣀⠤⠒⠉"[point % 4], color)
            continue
        for row in range(rows):
            value = min(8, height - row * 8)
            if value > 0:
                frame.put(x + i, y + rows - 1 - row, _BLOCKS[value], color)
