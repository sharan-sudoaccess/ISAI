"""A scrollable reference that never forwards playback commands."""

from dataclasses import dataclass

from config.interface import Interface
from renderer.frame import Frame, Style
from theme.model import Theme

_KEYS = (
    ("s", "Settings"),
    ("i", "Interface language"),
    ("o", "Privacy and providers"),
    ("e", "Edit theme palette"),
    ("g", "Theme gallery"),
    ("B", "Cycle background"),
    ("/", "Find a language"),
    ("c", "High contrast"),
    ("f", "Switch layout"),
    ("b", "Spectrum style"),
    ("v", "Toggle spectrum"),
    ("m", "Lyric matches"),
    ("l", "Local version"),
    ("+ / -", "Lyrics later / earlier"),
    ("0", "Reset song delay"),
    ("t", "Switch theme"),
    ("r", "Reload settings"),
    ("Space", "Play / pause"),
    ("p / n", "Previous / next"),
    ("q", "Quit player view"),
    ("", "IN SETTINGS"),
    ("1 2 3 4", "Jump to section"),
    ("Tab", "Next section"),
    ("⇧ Tab", "Previous section"),
    ("↑ ↓", "Move selection"),
    ("← →", "Change value"),
    ("+ / -", "Provider earlier / later"),
    ("Enter", "Save or apply"),
    ("Esc", "Discard changes"),
    ("", "THEME GALLERY"),
    ("*", "Star / unstar"),
    ("f", "Filter favorites"),
    ("b / B", "Next / previous backdrop"),
    ("", "LANGUAGE SEARCH"),
    ("*", "Pin / unpin"),
    ("Ctrl U", "Clear search"),
    ("Enter", "Choose language"),
)


@dataclass
class Shortcuts:
    start: int = 0
    page: int = 1

    def handle(self, key: str) -> bool:
        if key in ("?", "q", "\x1b", "\r", "\n"):
            return True
        delta = {
            "j": 1,
            "down": 1,
            "k": -1,
            "up": -1,
            "pagedown": self.page,
            "pageup": -self.page,
            "home": -len(_KEYS),
            "end": len(_KEYS),
        }
        self.start = max(0, min(self.start + delta.get(key, 0), len(_KEYS) - self.page))
        return False

    def frame(self, width: int, height: int, theme: Theme, ui: Interface = Interface()) -> Frame:
        frame = Frame(width, height)
        p = theme.palette
        frame.fill(Style(bg=p.background))
        left = max(0, (width - 46) // 2)
        span = width - left * 2
        gap = 2 if height >= 10 else 1
        self.page = max(1, min(len(_KEYS), height - gap * 2))
        self.start = min(self.start, len(_KEYS) - self.page)
        top = max(0, (height - self.page - 2 * gap) // 2)

        def put(x: int, y: int, text: str, key: bool = False) -> None:
            frame.put_ui(
                left + x,
                y,
                ui(text),
                Style(fg=p.accent if key else p.text, bg=p.background, bold=key),
                min(
                    span - x,
                    span - 11
                    if text == "SHORTCUTS"
                    else 10
                    if text == "↑↓ Scroll"
                    else 7
                    if key and x == 1
                    else span - x,
                ),
            )

        put(0, top, "SHORTCUTS", True)
        pos = f"{self.start + 1}–{self.start + self.page} / {len(_KEYS)}"
        if span >= len(pos) + 11:
            put(span - len(pos), top, pos)
        for i, (key, label) in enumerate(_KEYS[self.start : self.start + self.page]):
            y = top + gap + i
            if key:
                put(1, y, key, True)
                put(9 if span >= 26 else 8, y, label)
            else:
                put(0, y, label, True)
        bottom = top + gap * 2 + self.page - 1
        close = "Esc Close" if span >= 22 else "Esc"
        if span >= 16:
            put(0, bottom, "↑↓ Scroll")
        x = max(0, span - len(close))
        put(x, bottom, close, True)
        for col in range(left + x, left + span):
            frame.clicks[col, bottom] = "\x1b"
        return frame
