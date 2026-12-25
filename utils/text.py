"""Unicode display-width helpers.

Terminal cells are not equal to code points: East-Asian wide characters occupy
two columns, emoji often two, and combining marks zero. These helpers let the
layout engine centre and truncate text without breaking terminal rendering,
including Tamil, Japanese, Chinese and emoji.
"""

from __future__ import annotations

from wcwidth import iter_graphemes, wcswidth

_ELLIPSIS = "…"


def char_width(char: str) -> int:
    return max(0, wcswidth(char))


def display_width(text: str) -> int:
    return max(0, wcswidth(text))


def truncate(text: str, max_width: int, ellipsis: str = _ELLIPSIS) -> str:
    """Cut ``text`` so it fits in ``max_width`` columns, appending ellipsis.

    Never splits a surrogate pair. Wide characters are accounted for.
    """
    if max_width <= 0:
        return ""
    if display_width(text) <= max_width:
        return text
    if max_width <= display_width(ellipsis):
        return ellipsis[: max_width * 1]

    budget = max_width - display_width(ellipsis)
    result: list[str] = []
    used = 0
    truncated = False
    for char in iter_graphemes(text):
        width = char_width(char)
        if used + width > budget:
            truncated = True
            break
        result.append(char)
        used += width
    if not truncated:
        return text
    return "".join(result) + ellipsis


def pad(text: str, width: int) -> str:
    """Left-pad ``text`` with spaces so its display width equals ``width``."""
    missing = width - display_width(text)
    return " " * max(0, missing) + text
