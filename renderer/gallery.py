"""A keyboard and mouse theme browser with independent, shaped lyric samples."""

from config.interface import Interface
from config.languages import LANGUAGES
from config.settings import VISUAL_OPTIONS, LanguageConfig, VisualConfig
from renderer.frame import Frame, ImagePlacement, Style
from renderer.typography import wrap_active
from theme.backgrounds import PROCEDURAL, background_png
from theme.model import Theme
from utils.text import display_width, truncate
from wrappers.theme import ThemeWrapper

_PAPER = "#10131C"
_TEXT = "#F1F4FC"
_MUTED = "#A6B1CB"
_FOCUS = "#98E8D5"
_GOLD = "#FFDA87"


class Gallery:
    """A draft. Opening or navigating the gallery never applies a theme."""

    def __init__(
        self,
        themes: ThemeWrapper,
        current: Theme,
        favorites: tuple[str, ...],
        background: str,
        *,
        direct: bool = False,
        copy: Theme | None = None,
    ) -> None:
        self.direct = direct
        self.current = current.name
        self.favorites = favorites
        self.background = background
        self.filtered = False
        self.error = ""
        catalog, self.skipped = themes.catalog()
        self.themes = {current.name: current}
        if copy and copy.name != current.name:
            self.themes[copy.name] = copy
        for name, theme in catalog.items():
            self.themes.setdefault(name, theme)
        self.all = tuple(
            dict.fromkeys([n for n in favorites if n in self.themes] + list(self.themes))
        )
        self.names = self.all
        self.index = self.names.index(self.current)
        self.columns = 1
        self.page = 1

    @property
    def selected(self) -> Theme:
        return self.themes[self.names[self.index]]

    def _filter(self, enable: bool) -> None:
        name = self.selected.name
        pinned = tuple(n for n in self.all if n in self.favorites)
        self.filtered = enable and bool(pinned)
        if enable and not pinned:
            self.error = "Star a theme first"
        self.names = pinned if self.filtered else self.all
        self.index = (
            self.names.index(name) if name in self.names else min(self.index, len(self.names) - 1)
        )

    def handle(self, key: str) -> str:
        self.error = ""
        if key in ("\x1b", "q"):
            return "cancel"
        if key in ("\r", "\n"):
            return "accept"
        if key.startswith(("card:", "star:")):
            action, number = key.split(":")
            if int(number) >= len(self.names):
                return ""
            self.index = int(number)
            key = "*" if action == "star" else ""
        if key in ("*", " "):
            name = self.selected.name
            if name in self.favorites:
                self.favorites = tuple(n for n in self.favorites if n != name)
            else:
                self.favorites += (name,)
            if self.filtered:
                self._filter(True)
        elif key == "f":
            self._filter(not self.filtered)
        elif key in ("b", "B"):
            modes = VISUAL_OPTIONS["background"]
            self.background = modes[
                (modes.index(self.background) + (1 if key == "b" else -1)) % len(modes)
            ]
        elif key in ("left", "h", "backtab", "right", "l", "\t"):
            self.index = (self.index + (-1 if key in ("left", "h", "backtab") else 1)) % len(
                self.names
            )
        elif key in ("down", "j", "up", "k"):
            stride = self.columns if len(self.names) > self.columns else 1
            step = stride if key in ("down", "j") else -stride
            if len(self.names) <= self.columns:
                self.index = (self.index + step) % len(self.names)
                return ""
            target = self.index + step
            if target >= len(self.names):
                target = (
                    len(self.names) - 1
                    if self.index // self.columns < (len(self.names) - 1) // self.columns
                    else self.index % self.columns
                )
            if target < 0:
                target += ((len(self.names) - 1) // self.columns + 1) * self.columns
            self.index = min(target, len(self.names) - 1)
        elif key in ("pageup", "pagedown", "home", "end"):
            jump = {
                "pageup": -self.page,
                "pagedown": self.page,
                "home": -len(self.names),
                "end": len(self.names),
            }
            self.index = min(len(self.names) - 1, max(0, self.index + jump[key]))
        return ""

    def frame(
        self,
        width: int,
        height: int,
        language: LanguageConfig,
        visuals: VisualConfig,
        persist: bool,
        position_ms: int = 0,
        cell: tuple[int, int] | None = None,
        artwork: bool = True,
        ui: Interface = Interface(),
    ) -> Frame:
        frame = Frame(width, height, language)
        frame.fill(Style(bg=_PAPER))
        left = max(0, (width - 104) // 2, min(2, (width - 30) // 2))
        span = width - 2 * left
        top = max(0, (height - 32) // 2)
        bottom = height - 1 - top
        high = visuals.contrast == "high"
        focus = "#FFEA66" if high else _FOCUS

        def put(
            y: int,
            x: int,
            text: str,
            fg: str = _TEXT,
            bg: str = _PAPER,
            action: str = "",
            bold: bool = False,
            literal: bool = False,
        ) -> None:
            if not 0 <= y < height or not 0 <= x < span:
                return
            size = min(display_width(text), span - x)
            if text == "THEME GALLERY" and span >= 46:
                size = 24
            frame.put_ui(
                left + x, y, text if literal else ui(text), Style(fg=fg, bg=bg, bold=bold), size
            )
            if action:
                for col in range(left + x, left + x + size):
                    frame.clicks[col, y] = action

        self.columns = min(3 if span >= 84 else 2 if span >= 48 else 1, len(self.names))
        start = top + (2 if height >= 12 else 1)
        band = 4 if height >= 20 else 1 if height >= 8 else 0
        room = max(1, bottom - start - band - 1)
        rows = min(3, max(1, (room + 1) // 8), (len(self.names) + self.columns - 1) // self.columns)
        self.page = rows * self.columns
        first = self.index // self.page * self.page
        card_h = min(9, max(1, (room + 1) // rows - 1))
        card_w = (span + 2) // self.columns - 2
        put(top, 0, "THEMES" if span < 32 else "THEME GALLERY", focus, bold=True)
        position = f"{self.index + 1} / {len(self.names)}"
        put(top, span - len(position), position, _MUTED)
        if span >= 34:
            toggle = ui("f  All" if self.filtered else "f  Starred")
            put(
                top,
                span - len(position) - display_width(toggle) - 3,
                toggle,
                _GOLD if self.filtered else _MUTED,
                action="f",
            )
        if band > 1 and rows == 1:
            band = min(9, band + max(0, room - card_h - 2))
        sample = LANGUAGES[language.preference].sample
        line_rows = max(0, card_h - 3)
        block = wrap_active(sample, card_w - 2, cell, 1.0, line_rows, language)
        for i in range(first, min(len(self.names), first + self.page)):
            row, col = divmod(i - first, self.columns)
            x = col * (card_w + 2)
            y = start + row * (card_h + 1)
            name = self.names[i]
            theme = self.themes[name]
            p = theme.palette
            active = i == self.index
            card = f"card:{i}"
            for line in range(card_h):
                put(y + line, x, " " * card_w, p.text, p.background, card)
            bar = focus if active else "#272F43"
            ink = _PAPER if active else _TEXT
            put(y, x, " " * card_w, ink, bar, card)
            marker = "› " if active else "  "
            put(y, x, truncate(marker + name, card_w - 5), ink, bar, card, True, literal=True)
            if name == self.current:
                put(y, x + card_w - 5, "✓", ink, bar, card)
            pinned = name in self.favorites
            put(
                y,
                x + card_w - 3,
                " ★ " if pinned else " ☆ ",
                ink if active else _GOLD if pinned else _MUTED,
                bar,
                f"star:{i}",
            )
            if card_h >= 4:
                style = Style(fg=p.accent, bg=p.background, bold=True)
                x0, x1 = left + x + 1, left + x + card_w - 1
                if block:
                    block.draw(
                        frame, y + 1 + (line_rows - block.rows) // 2, x0, x1, style, None, p.text
                    )
                else:
                    frame.label(
                        y + 1 + max(0, (line_rows - 2) // 2),
                        sample,
                        style,
                        x0,
                        x1,
                        rows=2,
                        shaped=True,
                    )
            if card_h >= 5:
                clock = card_w >= 22
                if clock:
                    put(y + card_h - 2, x + 1, "1:28", p.text, p.background)
                    put(y + card_h - 2, x + card_w - 5, "3:40", p.dim, p.background)
                inset = 6 if clock else 2
                n = card_w - 2 * inset
                filled = n * 2 // 5
                put(
                    y + card_h - 2,
                    x + inset,
                    theme.progress_bar.fill_char * filled + "●",
                    p.progress_fg,
                    p.background,
                )
                put(
                    y + card_h - 2,
                    x + inset + filled + 1,
                    theme.progress_bar.empty_char * (n - filled - 1),
                    p.progress_bg,
                    p.background,
                )
            if card_h >= 2:
                colors = (p.accent, p.text, p.dim, p.highlight_bg, p.progress_fg, p.error)
                for j, color in enumerate(colors):
                    a = card_w * j // len(colors)
                    b = card_w * (j + 1) // len(colors)
                    put(y + card_h - 1, x + a, " " * (b - a), color, color, card)
        if band:
            y = bottom - 1 - band
            label = "b  Background   " if span >= 34 else "b  "
            background = ui(self.background.title())
            if span >= 37:
                if high:
                    note = "High contrast"
                elif self.background == "solid" or (
                    self.background == "auto" and self.selected.fixed_colors
                ):
                    note = "Theme colors"
                elif not artwork or cell is None:
                    note = "Disabled"
                elif self.background == "auto":
                    note = "Cover colors"
                else:
                    note = "Animated" if visuals.motion == "cinematic" else "Still"
                note = ui(note)
                start = span - display_width(note)
                if display_width(ui(label) + background) >= start:
                    label = "b  "
                put(y, start, note, _MUTED, literal=True)
            put(y, 0, ui(label) + background, _TEXT, action="b", bold=True, literal=True)
            if band > 1:
                palette = self.selected.palette
                dynamic = (
                    cell is not None and artwork and not high and self.background in PROCEDURAL
                )
                if dynamic:
                    png = background_png(palette, self.background, position_ms, visuals.motion)
                    frame.background_placement = ImagePlacement(
                        png, left, y + 1, span, band - 1, z=-1
                    )
                style = Style(
                    bg=None if dynamic else palette.background,
                    transparent_bg=dynamic,
                    fg=palette.text,
                    bold=True,
                )
                for line in range(1, band):
                    frame.put_text(left, y + line, " " * span, style)
                    for cursor in range(left, left + span):
                        frame.clicks[cursor, y + line] = "b"
                frame.label(
                    y + band // 2 if band < 7 else y + 2,
                    self.selected.name,
                    style,
                    left,
                    left + span,
                )
                if band >= 7:
                    frame.label(
                        y + 4,
                        sample,
                        Style(bg=style.bg, transparent_bg=dynamic, fg=palette.accent, bold=True),
                        left + 1,
                        left + span - 1,
                        rows=2,
                        shaped=True,
                    )
        if self.error:
            put(bottom - 1, 0, self.error, _GOLD)
        elif self.skipped:
            put(
                bottom - 1,
                0,
                ui("Skipped {count} invalid theme(s)").format(count=self.skipped),
                _GOLD,
            )
        else:
            hint = (
                "Arrows Move   * Star   f Filter   b Background"
                if span >= 46
                else "* Star  f Filter  b Next"
                if span >= 24
                else "* Star  f List  b BG"
            )
            put(bottom - 1, 0, hint, _MUTED)
        verb = "Save" if persist and self.direct else "Apply" if self.direct else "Choose"
        accept, cancel = ui.footer(verb, "Back", span)
        put(bottom, 0, accept, focus, action="\r", bold=True, literal=True)
        put(bottom, span - display_width(cancel), cancel, _TEXT, action="\x1b", literal=True)
        return frame
