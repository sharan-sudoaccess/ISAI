"""Small, loopable palette backgrounds, independent of the cover and network."""

import io
import math
from functools import lru_cache

from PIL import Image

from theme.ambience import SIZE
from theme.colors import rgb
from theme.model import Palette

PROCEDURAL = ("aurora", "tides")
_FRAMES = 72


def background_png(palette: Palette, mode: str, position_ms: int, motion: str) -> bytes:
    """Use the playback clock so pausing, seeking and reduced motion are deterministic."""
    step = (position_ms // 200) % _FRAMES if motion == "cinematic" else 0
    return _render(palette, mode, step)


@lru_cache(maxsize=_FRAMES * 2)
def _render(palette: Palette, mode: str, step: int) -> bytes:
    if mode not in PROCEDURAL:
        raise ValueError("Expected a generated background")
    phase = math.tau * step / _FRAMES
    base = rgb(palette.background)
    accent = rgb(palette.accent)
    second = rgb(palette.progress_fg if palette.progress_fg != palette.accent else palette.text)
    # Generate in a coarse grid. Leave the center quiet behind the active caption.
    grid = Image.new("RGB", (25, 15))
    for col in range(25):
        x = col / 24
        crest = math.sin(phase + 5 * x)
        ripple = math.sin(8 * x - phase)
        for row in range(15):
            y = row / 14
            if mode == "aurora":
                a = 0.39 * math.exp(-(((y - 0.08 - 0.15 * crest) / 0.22) ** 2))
                b = 0.18 * math.exp(-(((y - 1.03 - 0.13 * ripple) / 0.23) ** 2))
            else:
                a = 0.24 / (1 + math.exp(42 * (0.78 + 0.1 * crest - y)))
                b = 0.17 / (1 + math.exp(55 * (0.91 + 0.08 * ripple - y)))
                a += 0.11 * (1 - y) ** 4
            r, g, b_channel = (
                round(c * (1 - a - b) + u * a + v * b)
                for c, u, v in zip(base, accent, second, strict=True)
            )
            grid.putpixel((col, row), (r, g, b_channel))
    image = grid.resize(SIZE, Image.Resampling.BICUBIC)
    data = io.BytesIO()
    image.save(data, format="PNG", compress_level=1)
    return data.getvalue()
