"""The renderer: (lines + progress + theme) -> Frame.

The renderer knows nothing about players or providers. It only receives the
active line, surrounding lines, the intra-line progress, animation values, and
a theme, and produces a dense Frame.
"""

from __future__ import annotations

from config.languages import needs_shaping
from config.settings import LanguageConfig
from lyrics.model import LyricLine
from renderer.frame import Frame, ImagePlacement, Style, slide_offset
from renderer.layout import Layout
from renderer.typography import wrap_active
from theme.colors import blend
from theme.model import Theme
from utils.errors import RenderError
from utils.log import LogManager


class Renderer:
    """Compose centered lyrics plus status chrome into a Frame."""

    def __init__(self, layout: Layout, theme: Theme, log: LogManager) -> None:
        self._layout = layout
        self._theme = theme
        self._log = log

    def set_theme(self, theme: Theme) -> None:
        """Swap the active theme (theme change event)."""
        self._theme = theme

    def render(
        self,
        current: LyricLine | None,
        previous: tuple[LyricLine, ...],
        following: tuple[LyricLine, ...],
        progress: float,
        anim_values: dict[str, float],
        artwork_placement: ImagePlacement | None = None,
        background_placement: ImagePlacement | None = None,
        status_line: str = "",
        highlight: int | None = None,
        lyric_scale: float = 1.0,
        cell: tuple[int, int] | None = None,
        language: LanguageConfig = LanguageConfig(),
    ) -> Frame:
        """Build a full frame for the given lyric context."""
        try:
            return self._compose(
                current,
                previous,
                following,
                progress,
                anim_values,
                artwork_placement,
                background_placement,
                status_line,
                highlight,
                lyric_scale,
                cell,
                language,
            )
        except Exception as exc:
            self._log.error("renderer failed", exc=str(exc))
            raise RenderError(f"frame composition failed: {exc}") from exc

    def _compose(
        self,
        current: LyricLine | None,
        previous: tuple[LyricLine, ...],
        following: tuple[LyricLine, ...],
        progress: float,
        anim_values: dict[str, float],
        artwork_placement: ImagePlacement | None,
        background_placement: ImagePlacement | None,
        status_line: str,
        highlight: int | None,
        lyric_scale: float,
        cell: tuple[int, int] | None,
        language: LanguageConfig,
    ) -> Frame:
        frame = Frame(self._layout.width, self._layout.height, language)
        palette = self._theme.palette
        transparent = background_placement is not None
        background = Style(transparent_bg=True) if transparent else Style(bg=palette.background)
        frame.fill(background)
        frame.artwork_placement = artwork_placement
        frame.background_placement = background_placement

        fade = max(0.0, min(1.0, anim_values.get("fade", 1.0)))
        glow_on = anim_values.get("glow", 0.0) > 0.5

        anchor = self._layout.anchor_row(len(previous), len(following))

        visible = previous + following + ((current,) if current else ())
        shaped = bool(cell and language.engine in ("auto", "pango")) or any(
            needs_shaping(line.text) for line in visible
        )
        step = 2 if frame.height >= 2 and shaped else 1
        if step == 2 and language.spacing == "relaxed" and frame.height >= 18:
            step = 3
        elif step == 2 and language.spacing == "normal" and frame.height >= 32:
            step = 3
        top = artwork_placement.y + artwork_placement.height_cells if artwork_placement else 0
        bottom = frame.height - (3 if frame.height >= 6 else 0)
        block = (
            wrap_active(current.text, frame.width, cell, lyric_scale, bottom - top, language)
            if current
            else None
        )
        if step >= 2:
            anchor = max(top, (bottom + top - 2) // 2)
        if block:
            anchor = max(top, (bottom + top - block.rows) // 2)
        elif current:
            anchor = max(0, min(anchor, bottom - step))
        fraction = 1 - anim_values.get("slide", 1.0) if not block else 0.0
        shift, pixels = slide_offset(step * fraction, cell)
        # A short viewport may not have room to slide the incoming lyric.
        if current and anchor + shift + min(step, 2) + bool(pixels) > bottom:
            shift = pixels = 0
        anchor += shift
        for offset, line in enumerate(reversed(previous)):
            row = anchor - (1 + offset) * step
            self._draw_line(
                frame,
                row,
                line,
                dimmed=True,
                fade=fade,
                transparent=transparent,
                rows=step,
                scale=lyric_scale,
            )

        if current is not None:
            intensity = fade * (0.7 + 0.3 * anim_values.get("glow", 0.0))
            color = palette.accent if shaped else blend(palette.text, palette.glow, intensity)
            color = blend(color, palette.dim, fraction * 0.65)
            current_style = Style(fg=color, bg=palette.highlight_bg, bold=True, glow=glow_on)
            if block:
                block.draw(
                    frame,
                    anchor,
                    0,
                    frame.width,
                    current_style,
                    highlight,
                    blend(palette.dim, palette.text, 0.68),
                )
            else:
                self._draw_line(
                    frame,
                    anchor,
                    current,
                    style=current_style,
                    rows=step,
                    highlight=highlight,
                    scale=lyric_scale,
                )
        elif following:
            self._draw_line(
                frame,
                anchor,
                following[0],
                dimmed=False,
                fade=fade,
                transparent=transparent,
                rows=step,
                scale=lyric_scale,
            )
            following = following[1:]

        for offset, line in enumerate(following):
            row = anchor + (1 + offset) * step
            if block:
                row += block.rows - min(step, 2)
            self._draw_line(
                frame,
                row,
                line,
                dimmed=True,
                fade=fade,
                transparent=transparent,
                rows=step,
                scale=lyric_scale,
            )

        if pixels:
            for y, label in frame.labels.items():
                if y + label.rows < bottom:
                    frame.offsets[y] = pixels
        if frame.height >= 6:
            self._draw_progress_bar(frame, progress, transparent)
        if frame.height >= 6 or current is None:
            self._draw_status(frame, status_line, transparent)
        return frame

    def _draw_line(
        self,
        frame: Frame,
        row: int,
        line: LyricLine,
        dimmed: bool = False,
        fade: float = 1.0,
        style: Style | None = None,
        transparent: bool = False,
        rows: int = 1,
        highlight: int | None = None,
        scale: float = 1.0,
    ) -> None:
        rows = min(2, rows)
        if row < 0 or row + rows > frame.height - (3 if frame.height >= 6 else 0):
            return
        box = frame.artwork_placement
        if box and row < box.y + box.height_cells and row + rows > box.y and rows > 1:
            return
        palette = self._theme.palette
        text = self._layout.truncate(line.text)
        if style is None:
            color = palette.dim if dimmed else palette.text
            if dimmed and rows > 1:
                color = blend(palette.dim, palette.text, 0.56)
            bg = Style(transparent_bg=True) if transparent else Style(bg=palette.background)
            style = Style(
                fg=color,
                dim=dimmed and not self._theme.high_contrast,
                bg=bg.bg,
                transparent_bg=bg.transparent_bg,
            )
        if not text:
            return
        frame.label(
            row,
            line.text,
            style,
            0,
            frame.width,
            rows=min(2, rows),
            shaped=True,
            highlight=highlight,
            pending=blend(palette.dim, palette.text, 0.68),
            scale=scale,
        )

    def _draw_progress_bar(self, frame: Frame, progress: float, transparent: bool = False) -> None:
        width = self._layout.width
        row = max(0, self._layout.height - 2)
        bar = self._theme.progress_bar
        filled = self._layout.progress_bar_width(progress)
        bg = Style(transparent_bg=True) if transparent else Style(bg=self._theme.palette.background)
        fill_style = Style(
            fg=self._theme.palette.progress_fg, bg=bg.bg, transparent_bg=bg.transparent_bg
        )
        empty_style = Style(
            fg=self._theme.palette.progress_bg, bg=bg.bg, transparent_bg=bg.transparent_bg
        )
        x = 0
        while x < width:
            if x < filled:
                frame.put(x, row, bar.fill_char, fill_style)
            else:
                frame.put(x, row, bar.empty_char, empty_style)
            x += 1

    def _draw_status(self, frame: Frame, status_line: str, transparent: bool = False) -> None:
        if not status_line:
            return
        row = max(0, self._layout.height - 3)
        bg = Style(transparent_bg=True) if transparent else Style(bg=self._theme.palette.background)
        style = Style(fg=self._theme.palette.text, bg=bg.bg, transparent_bg=bg.transparent_bg)
        frame.label(row, status_line, style, 0, frame.width)
