"""First-run setup. No player, provider or audio service is started here."""

from __future__ import annotations

import codecs
import os
import select
import socket
import sys
import termios
import time
import tty
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from config.interface import INTERFACES, Interface
from config.languages import LANGUAGES
from config.loader import save_preferences
from config.settings import LanguageConfig, Settings
from renderer.frame import Frame, Style
from renderer.input import InputDecoder
from renderer.language_picker import LanguagePicker
from renderer.menu import Menu
from renderer.screen import Screen
from theme.factory import ThemeFactory
from utils.errors import ConfigError

_FIELDS = ("Interface", "Lyric language", "Online lookup", "Audio spectrum")


@dataclass
class Welcome:
    ui: Interface
    language: LanguageConfig
    online: bool
    visualizer: bool
    selection: int = 0
    picker: LanguagePicker | None = None
    error: str = ""
    wallust: bool = False
    locked: frozenset[int] = frozenset()

    @classmethod
    def from_settings(
        cls, settings: Settings, *, fresh: bool, ui_language: str | None = None
    ) -> Welcome:
        code = settings.app.ui_language
        if fresh:
            locale = (
                os.environ.get("LC_ALL")
                or os.environ.get("LC_MESSAGES")
                or os.environ.get("LANG", "")
            )
            suggestion = locale.lower().replace("-", "_").split("_")[0].split(".")[0]
            if suggestion in INTERFACES:
                code = suggestion
        return cls(
            Interface(ui_language or code),
            settings.language,
            not settings.privacy.offline,
            settings.app.visualizer,
        )

    def data(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "app": {"ui_language": self.ui.code, "visualizer": self.visualizer},
            "language": {
                "preference": self.language.preference,
                "favorites": list(self.language.favorites),
            },
            "privacy": {"offline": not self.online},
        }
        if 2 in self.locked:
            del result["privacy"]
        if 3 in self.locked:
            del result["app"]["visualizer"]
        if self.wallust:
            result["theme"] = {"name": "wallust"}
        return result

    def handle(self, key: str) -> str:
        if self.picker:
            if key == "\x1b":
                self.picker = None
            elif choice := self.picker.handle(key):
                self.language = replace(
                    self.language, preference=choice, favorites=self.picker.favorites
                )
                self.picker = None
            return ""
        self.error = ""
        if key in ("q", "\x1b"):
            return "cancel"
        if key in ("\r", "\n"):
            return "save"
        if key.startswith("choose:"):
            _, index, key = key.split(":")
            self.selection = int(index)
        if key == "/" or (self.selection == 1 and key == " "):
            self.selection = 1
            self.picker = LanguagePicker(self.language.preference, self.language.favorites)
        elif key in ("up", "down", "j", "k", "\t", "backtab"):
            self.selection = (self.selection + (-1 if key in ("up", "k", "backtab") else 1)) % len(
                _FIELDS
            )
        elif key in ("home", "end"):
            self.selection = 0 if key == "home" else len(_FIELDS) - 1
        elif key in ("left", "right", "h", "l", " "):
            if self.selection in self.locked:
                self.error = "Locked for this session"
                return ""
            step = -1 if key in ("left", "h") else 1
            if self.selection == 0:
                self.ui = self.ui.cycle(step)
            elif self.selection == 1:
                names = tuple(LANGUAGES)
                self.language = replace(
                    self.language,
                    preference=names[(names.index(self.language.preference) + step) % len(names)],
                )
            elif self.selection == 2:
                self.online = not self.online
            else:
                self.visualizer = not self.visualizer
        return ""

    def frame(self, width: int, height: int, *, standalone: bool) -> Frame:
        ui = self.ui
        if self.picker:
            return Menu(
                ThemeFactory().default(),
                None,
                1,
                True,
                0,
                1,
                language=self.language,
                ui=ui,
                picker=self.picker,
            ).frame(width, height, True)
        frame = Frame(width, height, self.language)
        paper, ink, muted, focus = "#111824", "#E8EEF9", "#ABBBD0", "#82E8CC"
        frame.fill(Style(bg=paper))
        left = max(0, (width - 58) // 2)
        span = width - left * 2
        top = max(0, (height - 25) // 2)
        bottom = min(height - 1, top + 24)

        def line(row: int, text: str, fg: str = muted) -> None:
            frame.put_ui(
                left, row, ui(text), Style(fg=fg, bg=paper, bold=fg == focus), span, center=True
            )

        if width < 24 or height < 9:
            line(height // 2, "Enlarge window", focus)
            return frame
        line(top, "Welcome", focus)
        spacious = bottom - top >= 18
        if spacious:
            line(top + 1, "Choose how ISAI works for you")
        first = top + (4 if spacious else 1)
        stride = 2 if spacious else 1
        values = (
            INTERFACES[ui.code],
            ui(LANGUAGES[self.language.preference].name),
            ui("On" if self.online else "Off"),
            ui("On" if self.visualizer else "Off"),
        )
        for i, (name, value) in enumerate(zip(_FIELDS, values, strict=True)):
            y = first + i * stride
            active = self.selection == i
            style = Style(
                fg=focus if active else ink, bg="#223A45" if active else paper, bold=active
            )
            pivot = span * 53 // 100
            frame.put_ui(left, y, ("› " if active else "  ") + ui(name), style, pivot)
            frame.put_ui(left + pivot, y, "‹", style, 2)
            frame.put_ui(left + pivot + 2, y, value, style, span - pivot - 4, center=True)
            frame.put_ui(left + span - 2, y, " ›", style, 2)
            for x in range(span):
                change = (
                    "left"
                    if pivot <= x < pivot + 2
                    else "/"
                    if i == 1 and x < span - 2
                    else "right"
                )
                frame.clicks[left + x, y] = f"choose:{i}:{change}"
        info = first + 3 * stride + 1
        if bottom - info >= 5 and self.selection < 2:
            line(
                info + 1,
                (
                    "Changes menus and controls only",
                    "Prefers matching lyrics without translating them",
                )[self.selection],
            )
        if bottom - info >= 8:
            frame.label(
                info + 3,
                LANGUAGES[self.language.preference].sample,
                Style(fg=ink, bg=paper, bold=True),
                left,
                left + span,
                rows=2,
                shaped=True,
            )
        if bottom - info >= 11:
            line(bottom - 6, "Change later with --setup")
        line(
            bottom - 3,
            "Online sends song details to lyric services"
            if self.online
            else "Offline uses local files and saved lyrics",
        )
        line(
            bottom - 2,
            "CAVA monitors all desktop audio in the widget"
            if self.visualizer
            else "Audio monitoring is off",
        )
        if self.error:
            line(bottom - 1, self.error, "#FFAE98")
        elif bottom - info >= 4:
            line(bottom - 1, "↑↓ Move   ←→ Change   / Search" if span >= 35 else "↑↓  ←→  /")
        half = span // 2
        frame.put_ui(
            left,
            bottom,
            ui("Enter Save" if standalone else "Enter Start"),
            Style(fg=focus, bg=paper, bold=True),
            half,
            center=True,
        )
        frame.put_ui(
            left + half, bottom, ui("Esc Quit"), Style(fg=ink, bg=paper), span - half, center=True
        )
        for x in range(span):
            frame.clicks[left + x, bottom] = "\r" if x < half else "\x1b"
        return frame


def run_setup(
    screen: Screen,
    draft: Welcome,
    path: Path,
    *,
    standalone: bool,
    listener: socket.socket | None = None,
) -> bool:
    fd = sys.stdin.fileno()
    saved = termios.tcgetattr(fd)
    decoder = InputDecoder()
    utf8 = codecs.getincrementaldecoder("utf-8")("replace")
    frame = None
    inputs = [fd] if listener is None else [fd, listener.fileno()]
    try:
        screen.enter(mouse=True)
        tty.setcbreak(fd)
        while True:
            if frame is None or screen.handle_resize():
                frame = draft.frame(*screen.size(), standalone=standalone)
                screen.repaint(frame)
            chunk = b""
            ready = select.select(inputs, [], [], 0.1)[0]
            if listener is not None and listener.fileno() in ready:
                if listener.recv(16) == b"quit":
                    return False
            if fd in ready:
                chunk = os.read(fd, 256)
                if not chunk:
                    return False
            events = decoder.feed(utf8.decode(chunk), time.monotonic(), arrows=True)
            for item in events:
                if (frame.width < 24 or frame.height < 9) and item not in ("\x1b", "q"):
                    continue
                key = frame.clicks.get(item, "") if isinstance(item, tuple) else item
                result = draft.handle(key)
                if result == "cancel":
                    return False
                if result == "save":
                    try:
                        save_preferences(path, draft.data())
                        return True
                    except (ConfigError, OSError):
                        draft.error = "Could not save preferences"
            if events:
                frame = None
    except KeyboardInterrupt:
        return False
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, saved)
        screen.exit()
