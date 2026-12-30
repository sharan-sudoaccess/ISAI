"""Responsive cover, synchronized lyrics, track timeline and transport hints."""

from config.interface import Interface
from config.languages import needs_shaping
from config.settings import LanguageConfig, VisualConfig
from renderer.frame import Frame, ImagePlacement, Style, slide_offset
from renderer.spectrum import draw_spectrum
from renderer.typography import wrap_active
from theme.colors import blend
from theme.model import Theme, display_theme


def _clock(ms: int) -> str:
    seconds = max(0, ms) // 1000
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def widget_frame(
    width: int,
    height: int,
    theme: Theme,
    title: str,
    artist: str,
    lines: list[str],
    index: int,
    playing: bool,
    position: int,
    total: int,
    message: str,
    cover: bytes | None,
    backdrop: ImagePlacement | None,
    *,
    album: str = "",
    accent: str | None = None,
    slide: float = 1.0,
    countdown: str = "",
    cell_ratio: float = 2.0,
    levels: tuple[int, ...] = (),
    unavailable: bool = False,
    highlight: int | None = None,
    lyric_scale: float = 1.0,
    notice: str = "",
    cell: tuple[int, int] | None = None,
    language: LanguageConfig = LanguageConfig(),
    visuals: VisualConfig = VisualConfig(),
    ui: Interface = Interface(),
) -> Frame:
    minimal = visuals.view == "minimal"
    compact = visuals.view == "compact"
    full = visuals.view == "fullscreen"
    frame = Frame(width, height, language)
    high = visuals.contrast == "high"
    if (
        high
        or visuals.background == "solid"
        or (theme.fixed_colors and visuals.background == "auto")
    ):
        backdrop = None
    if high or theme.fixed_colors or visuals.background != "auto":
        accent = None
    p = display_theme(theme, visuals.contrast).palette
    frame.background_placement = backdrop
    ink = accent or p.accent
    paper = p.background
    normal = p.text
    muted = p.dim if high or theme.fixed_colors else blend(paper, normal, 0.72)
    rail = p.progress_bg if high or theme.fixed_colors else blend(paper, normal, 0.34)

    def style(color: str, bold: bool = False) -> Style:
        return Style(
            fg=color, bold=bold, transparent_bg=backdrop is not None, bg=None if backdrop else paper
        )

    frame.fill(style(normal))

    def put(
        y: int,
        text: str,
        color: str,
        left: int,
        right: int,
        *,
        center: bool = False,
        bold: bool = False,
        rows: int = 1,
        lit: int | None = None,
        zoom: float = 1.0,
    ) -> None:
        frame.label(
            y,
            text,
            style(color, bold),
            left,
            right,
            center=center,
            rows=rows,
            highlight=lit,
            pending=normal,
            scale=lyric_scale * zoom if rows > 1 else 1.0,
            shaped=rows > 1 or lit is not None,
        )

    active = countdown or (lines[index] if 0 <= index < len(lines) else "")
    if height < 12 or width < 28 or (height < 14 and needs_shaping(active)):
        # At very short heights spend all available rows on the active caption.
        header_rows = 0 if active and height <= 4 and not notice else 1
        if header_rows:
            put(0, notice or title or "ISAI", ink, 0, width, center=True, bold=True)
        if height > header_rows:
            line = active or message or artist
            block = wrap_active(line, width, cell, lyric_scale, height - header_rows, language)
            if block:
                block.draw(
                    frame,
                    header_rows + (height - header_rows - block.rows) // 2,
                    0,
                    width,
                    style(ink, True),
                    highlight,
                    normal,
                )
            else:
                put(
                    max(header_rows, (height + header_rows - 2) // 2),
                    line,
                    ink if active else normal,
                    0,
                    width,
                    center=True,
                    bold=bool(active),
                    lit=highlight,
                    rows=min(2, height - header_rows),
                )
        return frame

    # Stacked in a floating window. In a wide terminal give lyrics their own column.
    wide = not (compact or minimal) and cover is not None and width >= 86 and height >= 22
    margin = max(2, width // 16 if full or minimal else width // 22)
    if compact:
        margin = max(margin, (width - 60) // 2)
    if minimal:
        cover = None
    right = width - margin
    lyric_left = margin
    lyric_top = 6
    lyric_bottom = height - 6
    meta_x = margin
    meta_y = 1
    meta_end = right
    if cover is not None and height >= 18 and width >= 40:
        max_rows = height - 11 if wide else min(height - 13, height * 2 // 5)
        max_cols = width * 2 // 5
        if compact:
            max_rows = min(max_rows, 7)
            max_cols = (width - 2 * margin) // 3
        if full and wide:
            max_rows = height - 10
            max_cols = width // 3
        rows = min(max_rows, max(1, int(max_cols / cell_ratio)))
        cols = round(rows * cell_ratio)
        if wide:
            meta_end = margin + cols
            lyric_left = meta_end + margin
            lyric_top = 4 if full else 3
            y = max(1, (height - rows - 10) // 2)
            meta_y = y + rows + 1
        else:
            y = 1
            meta_x = margin + cols + 3
            meta_y = max(1, 1 + (rows - 6) // 2)
            lyric_top = rows + 2
        frame.artwork_placement = ImagePlacement(cover, margin, y, cols, rows)

    state = ("PLAYING" if playing else "PAUSED") if title else "IDLE"
    # Keep the state label on the first row. Center the metadata beside tall covers.
    state_x = lyric_left if wide else meta_x
    if minimal:
        lyric_top = 4
        lyric_bottom = height - 5
        meta_x = margin
        meta_end = right
    else:
        frame.put_ui(state_x, 1, "●  " + ui(state), style(ink, True), min(right - state_x, 12))
    for x in range(state_x, state_x + len(state) + 3) if not minimal else ():
        frame.clicks[x, 1] = " "
    title_row = meta_y if wide else meta_y + 2
    if minimal:
        header = "  ·  ".join(item for item in (title, artist) if item)
        put(1, header or "ISAI", muted, margin, right, center=True)
    elif wide:
        put(title_row, title or "ISAI", normal, meta_x, meta_end, bold=True, rows=2)
        put(title_row + 2, artist or "Waiting for a media player", muted, meta_x, meta_end)
        if album and not full and title_row + 3 < height - 4:
            put(title_row + 3, album, muted, meta_x, meta_end)
    else:
        put(title_row, title or "ISAI", normal, meta_x, meta_end, bold=True)
        put(title_row + 1, artist or "Waiting for a media player", muted, meta_x, meta_end)
    if album and not minimal and not wide and title_row + 2 < lyric_top - 1:
        put(title_row + 2, album, muted, meta_x, meta_end)

    if levels:
        # Use the space below the metadata when the cover is tall, or the header's right edge.
        if minimal:
            x, y, rows = (width - min(right - margin, len(levels))) // 2, height - 3, 1
        elif full and wide:
            x, y, rows = right - min(len(levels), max(0, right - state_x - 12)), 1, 2
        elif not wide and lyric_top - title_row >= 6:
            x, y, rows = meta_x, lyric_top - 3, 2
        else:
            x = max(state_x + 12, right - len(levels))
            y, rows = 1, 1
        draw_spectrum(
            frame,
            levels,
            x,
            y,
            right - x,
            rows,
            ink,
            None if backdrop else paper,
            unavailable,
            visuals.spectrum,
        )
    center = (lyric_top + lyric_bottom) // 2
    if lines:
        span = lyric_bottom - lyric_top
        step = 3 if span >= 16 else 2 if span >= 4 or needs_shaping(active) else 1
        if span >= 2 and cell and language.engine in ("auto", "pango"):
            step = max(2, step)
        if language.spacing == "relaxed" and span >= 6:
            step = 3
        elif language.spacing == "compact":
            step = min(2, step)
        if (full or minimal) and span >= 8 and language.spacing != "compact":
            step = 4 if span >= 12 else 3
        radius = min(1 if compact or minimal else 4, span // (2 * step))
        if minimal:
            radius = 0
        # Interpolate a fractional line position. Rows move in terminal-cell steps
        # while color and emphasis crossfade continuously between two lyrics.
        anchor = index if countdown else max(0, index)
        enlargement = 1.15 if (full or minimal) and step >= 3 else 1.0
        block = wrap_active(
            active, right - lyric_left, cell, lyric_scale * enlargement, span + 2, language
        )
        if block:
            center = lyric_top + (span + 2 - block.rows) // 2
            block.draw(frame, center, lyric_left, right, style(ink, True), highlight, normal)
        offset = 1 - slide if index > 0 and radius and not block else 0.0
        shift, pixels = slide_offset(offset * step, cell)
        for delta in range(-radius - 1, radius + 1):
            n = anchor + delta
            if not (delta == 0 and countdown) and not 0 <= n < len(lines):
                continue
            distance = abs(delta + offset)
            row = center + delta * step + shift
            if block:
                if delta == 0:
                    continue
                if delta > 0:
                    row += block.rows - 2
            if distance >= radius + 1 or not lyric_top <= row <= lyric_bottom - bool(pixels):
                continue
            focus = max(0.0, 1 - distance) if index >= 0 or countdown else 0.0
            color = muted if high else blend(muted, paper, min(0.55, max(0, distance - 1) * 0.17))
            # In the immersive views give the focused line more vertical room.
            tall = (full or minimal) and step >= 3 and not block
            if tall and row + 3 > height - 4 and not minimal:
                tall = False
            put(
                row,
                (countdown if delta == 0 and countdown else lines[n]) or "♪",
                blend(color, ink, focus),
                lyric_left,
                right,
                center=True,
                bold=focus >= 0.5,
                rows=3 if tall else min(step, 2),
                zoom=(2 / 3 + 0.46 * focus) if tall else 1.0,
                lit=highlight if n == index else None,
            )
            if pixels:
                frame.offsets[row] = pixels
    else:
        put(center, message, muted, lyric_left, right, center=True)

    start, end = _clock(position), _clock(total)
    bar_start, bar_end = margin + len(start) + 2, right - len(end) - 2
    count = bar_end - bar_start
    ratio = min(1.0, max(0.0, position / total)) if total > 0 else 0
    head = int((count - 1) * ratio)
    y = height - (1 if minimal else 4)
    put(y, start, normal, margin, bar_start)
    put(
        y,
        theme.progress_bar.fill_char * head + "●",
        p.progress_fg if theme.fixed_colors else ink,
        bar_start,
        bar_end,
    )
    put(y, theme.progress_bar.empty_char * (count - head - 1), rail, bar_start + head + 1, bar_end)
    put(y, end, muted, bar_end + 2, right)
    if total > 0 and count > 1:
        for i in range(count):
            # The MPRIS end position is exclusive.
            frame.clicks[bar_start + i, y] = f"seek:{round((total - 1) * i / (count - 1))}"
    if notice:
        put(2 if minimal else height - 2, notice, ink, margin, right, center=True, bold=True)
        return frame
    if minimal:
        return frame
    action = "pause" if playing else "play"
    hints = [
        ("p", "prev"),
        ("space", action),
        ("n", "next"),
        ("v", visuals.spectrum),
        ("s", "settings"),
        ("q", "quit"),
    ]
    available = right - margin
    if available >= 60:
        hints.insert(-1, ("?", "help"))
    if available < 50 + len(visuals.spectrum) - 4:
        hints = [(key, label if key == "space" else "") for key, label in hints]
    # Reserve enough space for shaped controls while keeping every shortcut clickable.
    if ui.code != "en":
        widths = {"play": 6, "pause": 6, "next": 6, "quit": 8, "settings": 8, "prev": 4, "help": 5}

        def hint_width(label: str) -> int:
            return widths.get(label, 6) if label else 0

        for hide in ("v", "n", "p", "q", "s", "?", "space"):
            if (
                sum(len(key) + int(bool(label)) + hint_width(label) for key, label in hints)
                + 2 * (len(hints) - 1)
                <= available
            ):
                break
            hints = [(key, "" if key == hide else label) for key, label in hints]
        parts = [key + (" " * (hint_width(label) + 1) if label else "") for key, label in hints]
    else:
        parts = [f"{key} {label}".strip() for key, label in hints]
    length = sum(map(len, parts))
    gap = min(4, (available - length) // (len(hints) - 1))
    x = margin + (available - length - gap * (len(hints) - 1)) // 2
    for (key, label), part in zip(hints, parts, strict=True):
        put(height - 2, key, normal, x, right, bold=True)
        if label:
            frame.put_ui(
                x + len(key) + 1, height - 2, ui(label), style(muted), len(part) - len(key) - 1
            )
        for col in range(x, x + len(part)):
            frame.clicks[col, height - 2] = " " if key == "space" else key
        x += len(part) + gap
    return frame
