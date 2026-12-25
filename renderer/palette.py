"""Keyboard and mouse palette editor with an isolated preview."""

from dataclasses import dataclass, replace

from config.interface import Interface
from config.languages import LANGUAGES
from config.settings import LanguageConfig
from renderer.frame import Frame, Style
from theme.colors import rgb
from theme.files import valid_name
from theme.model import Theme
from utils.text import display_width, truncate

_ROLES = {
    "accent": "Accent",
    "background": "Background",
    "text": "Text",
    "dim": "Muted text",
    "highlight_bg": "Line highlight",
    "progress_fg": "Progress",
    "progress_bg": "Track",
    "glow": "Glow",
    "error": "Error",
    "border": "Border",
}
_COLORS = (
    "#FF796E",
    "#FFB86C",
    "#F7DF83",
    "#A5EA8C",
    "#5CDCBA",
    "#79D6FF",
    "#93A8FF",
    "#CAACFF",
    "#FF95CC",
    "#FAFAFF",
    "#BCC2D0",
    "#81889F",
    "#41475D",
    "#23263A",
    "#131625",
    "#000000",
)
_PAPER, _INK, _MUTED, _FOCUS = "#11141E", "#F6F7FD", "#AFB7CD", "#98E8D5"


def _contrast(fg: str, bg: str) -> float:
    def luminance(color: str) -> float:
        channels = (v / 255 for v in rgb(color))
        r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels)
        return float(r * 0.2126 + g * 0.7152 + b * 0.0722)

    low, high = sorted((luminance(fg), luminance(bg)))
    return (high + 0.05) / (low + 0.05)


@dataclass
class PaletteEditor:
    original: Theme
    name: str
    direct: bool = False
    index: int = 0
    mode: str = ""
    buffer: str = ""
    error: str = ""

    def __post_init__(self) -> None:
        self.palette = self.original.palette

    @property
    def role(self) -> str:
        return tuple(_ROLES)[self.index]

    def result(self) -> Theme:
        return replace(self.original, name=self.name, palette=self.palette, fixed_colors=True)

    def _set(self, value: str) -> None:
        self.palette = replace(self.palette, **{self.role: value})

    def _input(self, key: str) -> None:
        if key == "\x1b":
            self.mode = ""
        elif key in ("\r", "\n"):
            if self.mode == "hex":
                if len(self.buffer) != 6:
                    self.error = "Enter 6 hex digits"
                    return
                self._set("#" + self.buffer)
            else:
                if not valid_name(self.buffer):
                    self.error = "Use letters, digits, - or _"
                    return
                self.name = self.buffer
            self.mode = ""
        elif key == "\x15":
            self.buffer = ""
        elif key in ("\x7f", "\b"):
            self.buffer = self.buffer[:-1]
        elif len(key) == 1 and key.isascii():
            if self.mode == "hex":
                if key in "0123456789abcdefABCDEF" and len(self.buffer) < 6:
                    self.buffer += key.upper()
            elif (key.isalnum() or key in "_-") and len(self.buffer) < 40:
                self.buffer += key

    def handle(self, key: str) -> str:
        """Return an action only on final confirmation or cancellation."""
        self.error = ""
        if self.mode:
            self._input(key)
        elif key in ("q", "\x1b"):
            return "cancel"
        elif key in ("\r", "\n"):
            return "accept"
        elif key in ("e", "#", " ", "n"):
            self.mode, self.buffer = ("name" if key == "n" else "hex"), ""
        elif key in ("j", "down", "\t", "k", "up", "backtab"):
            self.index = (self.index + (1 if key in ("j", "down", "\t") else -1)) % len(_ROLES)
        elif key in ("home", "end"):
            self.index = 0 if key == "home" else len(_ROLES) - 1
        elif key.startswith("color:"):
            self.index = int(key.split(":")[1])
        elif key in ("h", "left", "l", "right"):
            choices = tuple(
                dict.fromkeys((getattr(self.original.palette, self.role).upper(), *_COLORS))
            )
            current = getattr(self.palette, self.role).upper()
            index = choices.index(current) if current in choices else 0
            self._set(choices[(index + (1 if key in ("l", "right") else -1)) % len(choices)])
        elif key.startswith("swatch:"):
            self._set(_COLORS[int(key.split(":")[1])])
        elif key == "r":
            self._set(getattr(self.original.palette, self.role))
        elif key == "R":
            self.palette = self.original.palette
        return ""

    def frame(
        self,
        width: int,
        height: int,
        language: LanguageConfig,
        persist: bool,
        high: bool,
        ui: Interface = Interface(),
    ) -> Frame:
        frame = Frame(width, height, language)
        frame.fill(Style(bg=_PAPER))
        left = max(0, (width - 56) // 2)
        span = width - 2 * left
        top = max(0, (height - 26) // 2)
        bottom = height - top - 1
        focus = "#FFEA66" if high else _FOCUS

        def put(
            y: int,
            x: int,
            text: str,
            fg: str = _INK,
            bg: str = _PAPER,
            action: str = "",
            bold: bool = False,
            literal: bool = False,
        ) -> None:
            if not 0 <= y < height or not 0 <= x < span:
                return
            size = min(display_width(text), span - x)
            if action.startswith("color:") and x == 0 and text.strip():
                size = max(1, span - 13)
            frame.put_ui(
                left + x, y, text if literal else ui(text), Style(fg=fg, bg=bg, bold=bold), size
            )
            if action:
                for col in range(left + x, left + x + size):
                    frame.clicks[col, y] = action

        name_width = max(1, span - 18 if span >= 35 else span - 9)
        put(top, 0, "PALETTE", focus, bold=True)
        put(top, 9, truncate(self.name, name_width), _INK, action="n", literal=True)
        if span >= 35:
            put(top, span - 8, "n Rename", _MUTED, action="n")
        start = top + (2 if height >= 18 else 1)
        preview = height >= 14 and span >= 23
        swatches = height >= 19 and span >= 32
        end = bottom - 2 - (7 if preview else 0) - (2 if swatches else 0)
        count = min(len(_ROLES), max(1, end - start + 1))
        offset = max(0, min(self.index - count // 2, len(_ROLES) - count))
        p = self.palette
        if self.mode == "hex" and len(self.buffer) == 6:
            p = replace(p, **{self.role: "#" + self.buffer})
        for i in range(offset, offset + count):
            role = tuple(_ROLES)[i]
            color = getattr(p, role)
            y = start + i - offset
            active = i == self.index
            bg = "#283447" if active else _PAPER
            action = f"color:{i}"
            put(y, 0, " " * span, _INK, bg, action)
            mark = "› " if active else "  "
            title = _ROLES[role]
            if span < 30:
                title = {
                    "highlight_bg": "Line",
                    "background": "Base",
                    "progress_fg": "Fill",
                    "dim": "Muted",
                }.get(role, title)
            put(
                y,
                0,
                mark + ui(title),
                focus if active else _MUTED,
                bg,
                action,
                active,
            )
            put(y, span - 13, "██", color, bg, action)
            put(y, span - 9, color.upper(), _INK, bg, "e" if active else action, active)
            if active:
                put(y, span - 10, "‹", focus, bg, "left")
                put(y, span - 2, "›", focus, bg, "right")
        if swatches:
            for i, color in enumerate(_COLORS):
                x = i * span // len(_COLORS)
                stop = (i + 1) * span // len(_COLORS)
                put(end + 1, x, "█" * (stop - x - 1), color, action=f"swatch:{i}")
        if preview:
            y = bottom - 8
            for row in range(y, y + 6):
                put(
                    row,
                    0,
                    " " * span,
                    p.text,
                    p.highlight_bg if row in (y + 2, y + 3) else p.background,
                )
            put(y, 0, "─" * span, p.border, p.background)
            put(y + 1, 2, "Music Aesthetic", p.text, p.background, bold=True)
            if span >= 34:
                put(y + 1, span - 13, "●  PREVIEW", p.dim, p.background)
            frame.label(
                y + 2,
                LANGUAGES[language.preference].sample,
                Style(fg=p.accent, bg=p.highlight_bg, bold=True),
                left + 1,
                left + span - 1,
                rows=2,
                shaped=True,
            )
            bar = self.original.progress_bar
            length = span - 16
            filled = length * 2 // 5
            put(y + 5, 1, "01:28", p.dim, p.background)
            put(y + 5, 8, bar.fill_char * filled + "●", p.progress_fg, p.background)
            put(
                y + 5,
                9 + filled,
                bar.empty_char * (length - filled - 1),
                p.progress_bg,
                p.background,
            )
            put(y + 5, span - 6, "03:40", p.dim, p.background)
        if self.mode:
            prefix = "Hex  #" if self.mode == "hex" else ui("Name") + "  "
            put(bottom - 1, 0, prefix + self.buffer[-max(1, span - 7) :] + "_", focus, bold=True)
        else:
            low = min(
                _contrast(p.text, p.background),
                _contrast(p.accent, p.background),
                _contrast(p.accent, p.highlight_bg),
            )
            if low < 3:
                put(bottom - 1, 0, "Low contrast · check text and accent", "#FFB86C")
            elif high:
                put(bottom - 1, 0, "High contrast overrides playback colors", focus)
            else:
                hint = (
                    "←→ Swatches   e Hex   r Reset   R Reset all"
                    if span >= 43
                    else "←→ Color  e Hex  n Name"
                    if span >= 23
                    else "←→  e Hex  n Name"
                )
                put(bottom - 1, 0, hint, _MUTED)
        if self.error:
            put(
                bottom - 1 if not self.mode else bottom - 2,
                0,
                ui(self.error).ljust(span)[:span],
                "#FFB86C",
            )
        verb = (
            "Set"
            if self.mode
            else "Use"
            if not self.direct
            else "Save copy"
            if persist
            else "Apply"
        )
        accept, cancel = ui.footer(verb, "Back", span)
        put(bottom, 0, accept, focus, action="\r", bold=True, literal=True)
        put(bottom, span - display_width(cancel), cancel, _INK, action="\x1b", literal=True)
        return frame
