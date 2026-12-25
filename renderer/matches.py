"""Keyboard and mouse chooser for local versions and ranked provider matches."""

from bisect import bisect_right

from config.interface import Interface
from lyrics.matches import MatchRequest
from lyrics.model import Lyrics, Track
from providers.base import SearchResult
from renderer.frame import Frame, Style
from theme.colors import blend
from theme.model import Theme


class MatchMenu:
    def __init__(
        self,
        track: Track,
        versions: tuple[Lyrics, ...],
        current: Lyrics | None,
        demo: bool,
        *,
        offline: bool = False,
    ) -> None:
        self.track = track
        self.versions = versions
        self.current = current
        self.times = [tuple(line.time_ms for line in version.lines) for version in versions]
        self.demo = demo or offline
        self.results: list[SearchResult] = []
        self.pending: MatchRequest | None = None
        self.message = (
            "Offline preview"
            if demo
            else "Provider search disabled"
            if offline
            else "Search for another version"
        )
        self.index = 0 if self.demo else len(versions)

    def cancel(self) -> None:
        if self.pending:
            self.pending.cancelled.set()
            self.pending = None

    def handle(self, key: str) -> Lyrics | MatchRequest | None:
        count = len(self.versions) + len(self.results) + int(not self.demo)
        if not count:
            return None
        if key in ("up", "k", "down", "j"):
            self.index = (self.index + (-1 if key in ("up", "k") else 1)) % count
        elif key in ("home", "end"):
            self.index = 0 if key == "home" else count - 1
        elif key.startswith("match:") or key in ("\r", "\n"):
            if key.startswith("match:"):
                self.index = min(count - 1, int(key[6:]))
            if self.index < len(self.versions):
                return self.versions[self.index]
            result_index = self.index - len(self.versions) - 1
            if result_index < 0:
                if self.pending:
                    return None
                self.results.clear()
                self.message = "Searching providers…"
                self.pending = MatchRequest(self.track)
            else:
                self.cancel()
                self.message = "Loading selected lyrics…"
                self.pending = MatchRequest(self.track, self.results[result_index])
            return self.pending
        return None

    def frame(
        self, width: int, height: int, theme: Theme, position: int = 0, ui: Interface = Interface()
    ) -> Frame:
        frame = Frame(width, height)
        p = theme.palette
        frame.fill(Style(bg=p.background))
        left = max(0, (width - 54) // 2)
        top = max(0, (height - 24) // 2)

        def line(y: int, text: str, *, active: bool = False, action: str = "") -> None:
            if not 0 <= y < height:
                return
            clean = "".join(c for c in text if c.isprintable())
            style = Style(
                fg=p.accent if active else p.text,
                bold=active,
                bg=blend(p.background, p.accent, 0.17) if active and action else p.background,
            )
            if action:
                frame.put_text(left, y, " " * (width - 2 * left), style)
                for x in range(left, width - left):
                    frame.clicks[x, y] = action
            frame.label(y, clean, style, left, width - left, center=not action)

        line(top, ui("LYRIC MATCHES"), active=True)
        line(top + 1, self.track.title + " · " + self.track.artist)
        rows = []
        for version in self.versions:
            suffix = "  ✓" if version is self.current else ""
            source = version.source_provider.title()
            if source in ("Local", "Romanized", "Translation"):
                source = ui(source)
            rows.append(f"{source}   ·   {len(version.lines)} {ui('lines')}{suffix}")
        if not self.demo:
            rows.append(ui("Search providers"))
        for item in self.results:
            minutes, seconds = divmod(item.duration_ms // 1000, 60)
            length = f"{minutes}:{seconds:02d}" if item.duration_ms else "—"
            rows.append(f"{item.provider}   {length}   {item.title} · {item.artist}")
        preview = height >= 17
        footer = height - 1 - top
        count = max(1, footer - top - (10 if preview else 5))
        first = max(0, min(self.index - count // 2, len(rows) - count))
        for i in range(first, min(len(rows), first + count)):
            selected = i == self.index
            line(
                top + 3 + i - first,
                ("› " if selected else "  ") + rows[i],
                active=selected,
                action=f"match:{i}",
            )
        if preview:
            line(footer - 7, "─" * (width - 2 * left))
            if self.index < len(self.versions):
                lines = self.versions[self.index].lines
                if lines:
                    current = max(0, bisect_right(self.times[self.index], position) - 1)
                    frame.label(
                        footer - 6,
                        lines[current].text,
                        Style(fg=p.accent, bold=True, bg=p.background),
                        left,
                        width - left,
                        rows=2,
                        shaped=True,
                    )
            elif self.index == len(self.versions):
                line(
                    footer - 5,
                    ui(
                        "No versions loaded"
                        if self.demo
                        else "Find versions from your configured providers"
                    ),
                )
            else:
                selected_match = self.results[self.index - len(self.versions) - 1]
                line(footer - 6, selected_match.title, active=True)
                line(footer - 5, selected_match.artist)
        line(footer - 2, ui(self.message))
        line(
            footer,
            ui("↑↓ Move   Enter Pick   Esc Back" if width >= 32 else "Enter Pick   Esc Back"),
            active=True,
        )
        return frame
