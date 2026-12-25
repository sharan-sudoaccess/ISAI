"""Pango handles shaping, line breaks and font fallback. Cairo paints Kitty strips."""

from dataclasses import replace
from functools import lru_cache
from html import escape
from typing import Any

from wcwidth import iter_graphemes

from config.languages import LANGUAGES, detect
from config.settings import LanguageConfig
from renderer import tamil
from renderer.frame import Label, WrappedLyric
from theme.colors import blend
from utils.text import char_width, display_width

_UNITS = 1024
_WEIGHTS = {"regular": 400, "semibold": 600, "bold": 700}


@lru_cache(maxsize=1)
def _bindings() -> tuple[Any, Any, Any] | None:
    # Keep CLI helpers and text-only systems independent of native graphics libraries.
    try:
        import cairocffi as cairo  # type: ignore[import-untyped]
        import pangocairocffi as pc  # type: ignore[import-untyped]
        import pangocffi as pango  # type: ignore[import-untyped]

        if pango.pango_version() < 15000:
            return None
        return cairo, pc, pango
    except (ImportError, OSError):
        return None


def available() -> bool:
    return _bindings() is not None


def _layout(context: Any, text: str, size: int, bold: bool, options: LanguageConfig) -> Any:
    bindings = _bindings()
    assert bindings
    cairo, pc, p = bindings
    # Transparent strips are composited on unknown backgrounds in Kitty.
    # LCD subpixel hinting leaves colored fringes in those conditions.
    font_options = cairo.FontOptions()
    font_options.set_antialias(cairo.ANTIALIAS_GRAY)
    font_options.set_hint_style(cairo.HINT_STYLE_NONE)
    context.set_font_options(font_options)
    info = LANGUAGES[detect(text, options.preference)]
    layout = pc.create_layout(context)
    desc = p.FontDescription()
    family = "serif" if options.font == "serif" else "sans-serif"
    if options.font != "system":
        base = "Noto Serif" if options.font == "serif" else "Noto Sans"
        family = f"{base} {info.font}, {base}, {family}" if info.font else f"{base}, {family}"
    desc.family = family
    desc.weight = _WEIGHTS[options.weight] if bold else 400
    desc.set_absolute_size(size * _UNITS)
    layout.font_description = desc
    lang = p.pango.pango_language_from_string(info.tag.encode())
    p.pango.pango_context_set_language(layout.context.pointer, lang)
    if options.direction != "auto":
        api = p.pango
        direction = (
            api.PANGO_DIRECTION_RTL if options.direction == "rtl" else api.PANGO_DIRECTION_LTR
        )
        api.pango_context_set_base_dir(layout.context.pointer, direction)
        api.pango_layout_set_auto_dir(layout.pointer, False)
    layout.text = text
    # Let fontconfig try its own family ordering if the requested stack has gaps.
    if options.font != "system" and _missing(layout):
        desc.family = "sans-serif"
        layout.font_description = desc
    return layout


def _direction(layout: Any) -> str:
    bindings = _bindings()
    assert bindings
    api = bindings[2].pango
    line = api.pango_layout_get_line_readonly(layout.pointer, 0)
    return (
        "rtl"
        if api.pango_layout_line_get_resolved_direction(line) == api.PANGO_DIRECTION_RTL
        else "ltr"
    )


def _missing(layout: Any) -> bool:
    bindings = _bindings()
    assert bindings
    return bool(bindings[2].pango.pango_layout_get_unknown_glyphs_count(layout.pointer))


@lru_cache(maxsize=64)
def supported(name: str, font: str = "sans") -> bool:
    bindings = _bindings()
    if not bindings:
        return False
    cairo, _, _ = bindings
    context = cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, 1, 1))
    return not _missing(
        _layout(
            context, LANGUAGES[name].sample, 24, True, LanguageConfig(preference=name, font=font)
        )
    )


def _size(height: int, rows: int, bold: bool, scale: float) -> int:
    factor = 0.82 if rows == 1 else (0.61 if bold else 0.49)
    return max(6, round(height * factor * scale))


def _paint(label: Label, width: int, height: int) -> bytes | None:
    bindings = _bindings()
    assert bindings
    cairo, pc, _ = bindings
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    context = cairo.Context(surface)
    size = _size(height, label.rows, label.bold, label.scale)
    layout = _layout(context, label.text, size, label.bold, label.language)
    if _missing(layout):
        return None
    # Markup is constructed from escaped plain text and validated palette colors.
    # Pango applies colors to the shaped layout, including RTL and mixed scripts.
    end = label.highlight
    if end is not None and (end < len(label.text) or label.transition):
        active = escape(label.text[:end])
        if label.transition:
            start, mix = label.transition
            color = blend(label.pending, label.color, mix)
            active = (
                escape(label.text[:start])
                + f'<span foreground="{color}">'
                + escape(label.text[start:end])
                + "</span>"
            )
        layout.apply_markup(
            active + f'<span foreground="{label.pending}">' + escape(label.text[end:]) + "</span>"
        )
    while True:
        ink, _ = layout.get_extents()
        ratio = min(
            (width - 3) * _UNITS / max(1, ink.width), (height - 2) * _UNITS / max(1, ink.height)
        )
        if ratio >= 1:
            break
        size = min(size - 1, int(size * ratio))
        if size < 4:
            return None
        desc = layout.font_description.copy()
        desc.set_absolute_size(size * _UNITS)
        layout.font_description = desc
    space = width - ink.width / _UNITS
    x = space / 2 if label.center else space - 1 if _direction(layout) == "rtl" else 1
    context.move_to(
        round(x - ink.x / _UNITS), round((height - ink.height / _UNITS) / 2 - ink.y / _UNITS)
    )
    context.set_source_rgb(*(int(label.color[i : i + 2], 16) / 255 for i in (1, 3, 5)))
    pc.show_layout(context, layout)
    return bytes(surface.write_to_png())


@lru_cache(maxsize=192)
def render_label(label: Label, cell: tuple[int, int]) -> bytes | None:
    engine = label.language.engine
    width, height = label.width * cell[0], label.rows * cell[1]
    if (
        engine == "text"
        or len(label.text) > 1024
        or not 4 <= width <= 8192
        or not 6 <= height <= 512
        or any(ord(ch) < 32 for ch in label.text)
    ):
        return None
    if engine in ("auto", "pango") and available():
        try:
            png = _paint(label, width, height)
            if png:
                return png
        except (ValueError, OverflowError, OSError, AttributeError):
            pass
    if engine != "pango" and tamil.compatible(label.text):
        return tamil.render_label(label, cell)
    return None


def _wrap_terminal(
    text: str, columns: int, scale: float, available_rows: int
) -> WrappedLyric | None:
    """Keep native text within its cell budget without breaking graphemes."""
    if display_width(text) <= columns:
        return None
    parts: list[tuple[int, str]] = []
    start = 0
    line_rows = 1 if available_rows < 4 else 2
    limit = min(3, available_rows // line_rows)
    while start < len(text) and len(parts) < limit:
        if text[start].isspace():
            start += 1
            continue
        end = start
        last_space = used = 0
        for cluster in iter_graphemes(text[start:]):
            if cluster.isspace():
                last_space = end
            used += char_width(cluster)
            if used > columns:
                if last_space > start and len(parts) + 1 < limit:
                    end = last_space
                break
            end += len(cluster)
        if end == start:
            return None
        # Frame.label will ellipsize any overflow on the final row.
        if len(parts) + 1 == limit:
            end = len(text)
        parts.append((start, text[start:end].rstrip()))
        start = end
    return WrappedLyric(tuple(parts), scale, line_rows=line_rows) if len(parts) >= 2 else None


@lru_cache(maxsize=128)
def wrap_active(
    text: str,
    columns: int,
    cell: tuple[int, int] | None,
    scale: float,
    available_rows: int,
    options: LanguageConfig = LanguageConfig(),
) -> WrappedLyric | None:
    """Let Pango find legal breaks, including those in unspaced CJK sentences."""
    if (
        options.wrap == "fit"
        or available_rows < 2
        or not text
        or len(text) > 1024
        or columns < 1
        or any(ord(c) < 32 for c in text)
    ):
        return None
    bindings = _bindings() if cell and options.engine in ("auto", "pango") else None
    if not bindings or not cell:
        if (
            available_rows >= 4
            and cell
            and options.engine in ("auto", "legacy")
            and tamil.compatible(text)
        ):
            return tamil.wrap_active(text, columns, cell, scale, available_rows)
        return _wrap_terminal(text, columns, scale, available_rows)
    cairo, _, p = bindings
    width = columns * cell[0] - 4
    if not 4 <= width <= 8192:
        return None
    context = cairo.Context(cairo.ImageSurface(cairo.FORMAT_ARGB32, 1, 1))
    line_rows = 1 if available_rows < 4 else 2
    size = _size(cell[1] * line_rows, line_rows, True, scale)
    layout = _layout(context, text, size, True, options)
    natural = layout.get_size()[0] // _UNITS
    if _missing(layout):
        return _wrap_terminal(text, columns, scale, available_rows)
    if natural <= width * 1.12:
        return None
    # Each row becomes a separate PNG. Preserve paragraph direction even if
    # the first word on a continuation row belongs to a different script.
    paragraph = replace(
        options, direction=_direction(layout), preference=detect(text, options.preference)
    )
    layout.wrap = p.WrapMode.WORD
    layout.width = width * _UNITS
    # Preserve whole words unless one would force the entire caption to
    # shrink. Let Pango find cluster breaks within that word in a narrow pane.
    if layout.get_size()[0] > width * _UNITS * 1.2:
        layout.wrap = p.WrapMode.WORD_CHAR
    count = min(3, available_rows // line_rows, layout.get_line_count())
    if count < 2:
        return None
    # Balance the block by minimizing its longest row for this number of lines.
    lo, hi = 1, max(width, natural)
    while lo < hi:
        mid = (lo + hi) // 2
        layout.width = mid * _UNITS
        if layout.get_line_count() <= count:
            hi = mid
        else:
            lo = mid + 1
    layout.width = hi * _UNITS
    # Pango uses UTF-8 byte offsets. LRC spans index Python code points.
    raw = text.encode()
    offsets = [0]
    # Keep display and LRC offsets on the same boundaries even on systems
    # whose Pango and terminal Unicode versions disagree about a conjunct.
    boundaries = [0]
    for cluster in iter_graphemes(text):
        boundaries.append(boundaries[-1] + len(cluster))
    for i in range(1, layout.get_line_count()):
        line = p.pango.pango_layout_get_line_readonly(layout.pointer, i)
        byte = p.pango.pango_layout_line_get_start_index(line)
        offset = len(raw[:byte].decode())
        safe = min(boundaries, key=lambda n: abs(n - offset))
        if offsets[-1] < safe < len(text):
            offsets.append(safe)
    parts = []
    for start, end in zip(offsets, offsets[1:] + [len(text)], strict=True):
        part = text[start:end]
        if part.strip():
            parts.append((start + len(part) - len(part.lstrip()), part.strip()))
    if len(parts) < 2:
        return None
    return WrappedLyric(tuple(parts), scale * min(1, width / hi), paragraph, line_rows)
