"""Build small, loopable color fields and album transitions on the artwork worker."""

import math
from collections.abc import Callable

from PIL import Image

from theme.colors import blend, rgb

SIZE = (160, 90)
COVER_SIZE = (192, 192)


def color_field(backdrop: Image.Image, accent: str, base: str, phase: float) -> Image.Image:
    """Diffuse two pools of cover color across a dark, low-contrast lyric area."""
    # Nine samples are enough for a smooth gradient. Keep the moving light
    # concentrated near the edges to protect the contrast of the lyrics.
    grid = Image.new("RGB", (3, 3))
    warm = 0.45 + 0.32 * math.cos(phase)
    cool = 0.40 + 0.28 * math.sin(phase)
    for i, intensity in enumerate((warm, 0.10, cool, 0.11, 0.0, 0.04, cool / 3, 0.03, warm / 4)):
        grid.putpixel((i % 3, i // 3), rgb(blend(base, accent, intensity)))
    field = grid.resize(SIZE, Image.Resampling.BICUBIC)
    return Image.blend(backdrop, field, 0.32)


def ambient_loop(
    backdrop: Image.Image,
    accent: str,
    base: str,
    encode: Callable[[Image.Image], bytes],
    moving: bool,
) -> tuple[bytes, ...]:
    # One twelve-second cycle with a bounded number of small PNGs.
    count = 36 if moving else 1
    return tuple(
        encode(color_field(backdrop, accent, base, 2 * math.pi * i / count)) for i in range(count)
    )


def dissolve(
    old_box: Image.Image,
    new_box: Image.Image,
    old_bg: Image.Image,
    new_bg: Image.Image,
    encode: Callable[[Image.Image], bytes],
) -> tuple[tuple[bytes, bytes], ...]:
    frames = []
    for i in range(1, 13):
        t = i / 13
        alpha = t * t * (3 - 2 * t)
        frames.append(
            (
                encode(Image.blend(old_box, new_box, alpha)),
                encode(Image.blend(old_bg, new_bg, alpha)),
            )
        )
    return tuple(frames)
