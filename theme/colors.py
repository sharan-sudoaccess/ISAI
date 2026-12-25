"""Small RGB helpers shared by terminal rendering and artwork processing."""

from functools import lru_cache


@lru_cache(maxsize=256)
def rgb(color: str) -> tuple[int, int, int]:
    return int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)


def blend(start: str, end: str, ratio: float) -> str:
    ratio = max(0.0, min(1.0, ratio))
    return "#" + "".join(
        f"{round(a + (b - a) * ratio):02x}" for a, b in zip(rgb(start), rgb(end), strict=True)
    )
