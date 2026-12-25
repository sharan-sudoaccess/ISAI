"""Shape Tamil in full script runs, with a shared baseline for Latin text."""

import re
import subprocess
from collections.abc import Callable
from functools import lru_cache
from io import BytesIO

from PIL import Image, ImageDraw, ImageFont, features

from renderer.frame import Label, WrappedLyric
from utils.text import display_width

TAMIL = re.compile(r"[\u0b80-\u0bff]")
_RUNS = re.compile(r"[\u0b80-\u0bff\u200c\u200d]+|[^\u0b80-\u0bff\u200c\u200d]+")
_ACTIVE_SIZE = 0.63
# The legacy backend only has fonts for Tamil and Latin. Avoid rendering
# other scripts with a missing-glyph box when the system shaper is absent.
_LEGACY_TEXT = re.compile(r"[\x20-\x7e\u00a0-\u024f\u0300-\u036f\u0b80-\u0bff\u2000-\u206f]+")


def compatible(text: str) -> bool:
    return bool(TAMIL.search(text) and _LEGACY_TEXT.fullmatch(text))


@lru_cache(maxsize=4)
def font_path(tamil: bool = True, bold: bool = False) -> str | None:
    # Older Pillow stubs omit the signature for this feature probe.
    check: Callable[[str], bool | None] = features.check
    if not check("raqm"):
        return None
    family = "Noto Sans Tamil:lang=ta" if tamil else "sans-serif:lang=en"
    if bold:
        family += ":weight=bold"
    try:
        match = subprocess.run(
            ["fc-match", "-f", "%{file}\\n%{lang}", family],
            capture_output=True,
            text=True,
            check=True,
            timeout=2,
        )
        path, _, langs = match.stdout.partition("\n")
        if tamil and "ta" not in langs.split("|"):
            return None
        return path or None
    except (OSError, subprocess.SubprocessError, UnicodeError):
        return None


@lru_cache(maxsize=64)
def _font(tamil: bool, bold: bool, size: int) -> ImageFont.FreeTypeFont:
    path = font_path(tamil, bold)
    if path is None:
        raise OSError("No compatible shaping font")
    return ImageFont.truetype(path, size, layout_engine=ImageFont.Layout.RAQM)


def _advance(text: str, size: int) -> float:
    return sum(
        _font(bool(TAMIL.search(run)), True, size).getlength(run) for run in _RUNS.findall(text)
    )


@lru_cache(maxsize=128)
def wrap_active(
    text: str, columns: int, cell: tuple[int, int] | None, scale: float, available_rows: int
) -> WrappedLyric | None:
    """Balance up to three lines, using the same font metrics as the rasterizer."""
    if available_rows < 4 or not TAMIL.search(text) or len(text) > 1024:
        return None
    words = list(re.finditer(r"\S+", text))
    if len(words) < 2:
        return None
    if cell and font_path():
        budget = columns * cell[0] * 2 - 4
        size = max(8, round(4 * cell[1] * _ACTIVE_SIZE * scale))
    else:
        budget = columns
        size = 0
    if budget <= 0:
        return None

    def measure(part: str) -> float:
        return _advance(part, size) if size else display_width(part)

    try:
        # Slight shrinking is preferable to moving a nearly fitting short caption.
        limit = budget * 1.15 if size else budget
        if measure(text) <= limit:
            return None
        widths = [measure(word[0]) for word in words]
        gaps = [measure(text[a.end() : b.start()]) for a, b in zip(words, words[1:], strict=False)]
    except (OSError, ValueError, OverflowError):
        return None

    def partition(cap: float) -> list[int]:
        starts = [0]
        used = widths[0]
        for i, gap in enumerate(gaps, 1):
            if used + gap + widths[i] > cap:
                starts.append(i)
                used = widths[i]
            else:
                used += gap + widths[i]
        return starts

    # Find the smallest possible widest row with the chosen number of breaks.
    count = min(3, available_rows // 2, len(partition(limit)))
    if count < 2:
        return None
    low, high = max(widths), sum(widths) + sum(gaps)
    while high - low > 0.25:
        mid = (low + high) / 2
        if len(partition(mid)) <= count:
            high = mid
        else:
            low = mid
    breaks = partition(high) + [len(words)]
    parts = tuple(
        (words[a].start(), text[words[a].start() : words[b - 1].end()])
        for a, b in zip(breaks, breaks[1:], strict=False)
    )
    return WrappedLyric(parts, scale * min(1, budget / max(high, 1)))


@lru_cache(maxsize=128)
def render_label(label: Label, cell: tuple[int, int]) -> bytes | None:
    """Render to a transparent strip. Never split a run to apply karaoke color."""
    if not font_path() or len(label.text) > 1024:
        return None
    width, height = label.width * cell[0], label.rows * cell[1]
    if not (4 <= width <= 8192 and 6 <= height <= 512):
        return None
    try:
        return _strip(label, width, height)
    except (OSError, ValueError, OverflowError):
        return None


def _strip(label: Label, width: int, height: int) -> bytes | None:
    # Supersample at twice the terminal's pixel resolution.
    w, h = width * 2, height * 2
    factor = 0.84 if label.rows == 1 else (_ACTIVE_SIZE if label.bold else 0.51)
    size = max(8, round(h * factor * label.scale))
    while True:
        runs = []
        x = 0.0
        left = top = bottom = right = 0.0
        split = 0.0
        for match in _RUNS.finditer(label.text):
            text = match[0]
            font = _font(bool(TAMIL.search(text)), label.bold, size)
            a, b, c, d = font.getbbox(text, anchor="ls")
            left, right = min(left, x + a), max(right, x + c)
            top, bottom = min(top, b), max(bottom, d)
            runs.append((x, text, font))
            if label.highlight is not None and match.start() < label.highlight:
                split = x + font.getlength(text[: label.highlight - match.start()])
            x += font.getlength(text)
        ratio = min((w - 4) / max(1, right - left), (h - 4) / max(1, bottom - top))
        if ratio >= 1:
            break
        size = int(size * ratio)
        if size < 6:
            return None
    dx = round((w - right - left) / 2) if label.center else round(2 - left)
    baseline = round((h - top - bottom) / 2)
    mask = Image.new("L", (w, h))
    draw = ImageDraw.Draw(mask)
    for x, text, font in runs:
        draw.text((dx + x, baseline), text, fill=255, font=font, anchor="ls")
    img = Image.new("RGBA", (w, h), label.color)
    if label.highlight is not None and label.highlight < len(label.text):
        img.paste(label.pending, (round(dx + split), 0, w, h))
    img.putalpha(mask)
    buf = BytesIO()
    img.resize((width, height), Image.Resampling.LANCZOS).save(buf, "PNG", compress_level=2)
    return buf.getvalue()
