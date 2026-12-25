"""Keyboard settings with an isolated draft and live palette preview."""

from dataclasses import asdict, dataclass, field, replace
from typing import Any

from config.access import Access
from config.interface import INTERFACES, Interface
from config.languages import LANGUAGES
from config.settings import LANGUAGE_OPTIONS, VISUAL_OPTIONS, LanguageConfig, VisualConfig
from renderer.frame import Frame, Style
from renderer.gallery import Gallery
from renderer.language_picker import LanguagePicker
from renderer.palette import PaletteEditor
from renderer.spectrum import draw_spectrum
from renderer.typography import available, supported
from theme.colors import blend
from theme.files import with_accent
from theme.model import Theme, display_theme
from utils.errors import ConfigError
from utils.text import display_width
from wrappers.theme import ThemeWrapper

_NAMES = (
    "Theme",
    "Accent",
    "Lyric size",
    "Word timing",
    "Default delay",
    "Animation",
    "Language",
    "Renderer",
    "Font",
    "Weight",
    "Spacing",
    "Wrapping",
    "Local version",
    "Direction",
    "View",
    "Spectrum",
    "Motion",
    "Contrast",
    "Background",
    "Interface",
    "Offline",
    "Remote covers",
    "Lyric cache",
    "LRCLIB",
    "Kugou",
    "NetEase",
    "QQ",
    "Musixmatch",
)
_NETWORK = _NAMES.index("Offline")
_PROVIDERS = _NAMES.index("LRCLIB")
_SECTIONS = ("General", "Lyrics", "Visuals", "Privacy")
_STARTS = (0, _NAMES.index("Language"), _NAMES.index("View"), _NETWORK)
_DISPLAY = {
    "ltr": "Left to right",
    "rtl": "Right to left",
    "sans": "Noto Sans",
    "serif": "Noto Serif",
    "legacy": "Tamil RAQM",
    "text": "Terminal",
    "pango": "Pango",
    "semibold": "Semibold",
    "fit": "Fit one line",
    "original": "Original",
}
_ACCENTS = (None, "#FFAC96", "#F6D187", "#83E4BF", "#85CEFF", "#C7AEFF", "#FA9FC6")


@dataclass
class Menu:
    theme: Theme
    accent: str | None
    scale: float
    karaoke: bool
    delay: int
    speed: float
    language: LanguageConfig = LanguageConfig()
    selection: int = 0
    error: str = ""
    picker: LanguagePicker | None = None
    visuals: VisualConfig = VisualConfig()
    access: Access = Access()
    locks: frozenset[str] = frozenset()
    changed: set[str] = field(default_factory=set)
    editor: PaletteEditor | None = None
    copy: Theme | None = None
    gallery: Gallery | None = None
    favorites: tuple[str, ...] = ()

    ui: Interface = Interface()
    interface_baseline: dict[str, Any] | None = None

    def browse(self, themes: ThemeWrapper, *, direct: bool = False) -> None:
        self.gallery = Gallery(
            themes,
            self.theme,
            self.favorites,
            self.visuals.background,
            direct=direct,
            copy=self.copy,
        )

    def edit_palette(self, themes: ThemeWrapper, *, direct: bool = False) -> None:
        name = (
            self.theme.name
            if self.copy and self.copy.name == self.theme.name
            else themes.suggest_name(self.theme.name)
        )
        self.editor = PaletteEditor(self.theme, name, direct)

    @property
    def section(self) -> int:
        return max(i for i, start in enumerate(_STARTS) if start <= self.selection)

    def data(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "language": asdict(self.language),
            "visuals": asdict(self.visuals),
            "theme": {
                "name": self.theme.name,
                "accent": self.accent,
                "favorites": list(self.favorites),
            },
            "app": {
                "lyric_scale": self.scale,
                "karaoke": self.karaoke,
                "lyric_delay_ms": self.delay,
                "animation_speed": self.speed,
            },
        }

        for key in self.changed:
            if key == "ui_language":
                data["app"][key] = self.ui.code
            elif key == "order":
                data["providers"] = {"order": list(self.access.order)}
            elif key == "cache":
                data["cache"] = {"enabled": self.access.cache}
            else:
                data.setdefault("privacy", {})[key] = getattr(self.access, key)
        if self.interface_baseline is not None and self.interface_baseline == {
            **data,
            "app": {k: v for k, v in data["app"].items() if k != "ui_language"},
        }:
            return {"app": {"ui_language": self.ui.code}}
        return data

    def _change_access(self, key: str) -> None:
        option = (
            ("offline", "remote_artwork", "cache")[self.selection - _NETWORK]
            if self.selection < _PROVIDERS
            else "order"
        )
        if option in self.locks:
            self.error = "Locked for this session"
            return
        if option == "order":
            provider = _NAMES[self.selection].lower()
            order = list(self.access.order)
            if provider not in order:
                order.append(provider)
            elif key in ("+", "=", "-"):
                index = order.index(provider)
                order.pop(index)
                order.insert(max(0, index + (1 if key == "-" else -1)), provider)
            else:
                order.remove(provider)
            self.access = replace(self.access, order=tuple(order))
        elif option == "cache":
            self.access = replace(self.access, cache=not self.access.cache)
        elif option == "offline":
            self.access = replace(self.access, offline=not self.access.offline)
        else:
            self.access = replace(self.access, remote_artwork=not self.access.remote_artwork)
        self.changed.add(option)

    def choose_language(self, name: str) -> None:
        self.selection = _NAMES.index("Language")
        assert self.picker
        self.language = replace(self.language, preference=name, favorites=self.picker.favorites)
        self.picker = None

    def change(self, key: str, themes: ThemeWrapper) -> None:
        self.error = ""
        if key == "i":
            self.selection = _NAMES.index("Interface")
            return
        if key == "g" or (key == " " and self.selection == 0):
            self.browse(themes)
            return
        if key == "e":
            self.edit_palette(themes)
            return
        if key == "/" or (key == " " and _NAMES[self.selection] == "Language"):
            self.picker = LanguagePicker(self.language.preference, self.language.favorites)
            return
        if key.startswith("setting:"):
            _, number, key = key.split(":")
            self.selection = int(number)
        key = {"up": "k", "down": "j", "left": "h", "right": "l"}.get(key, key)
        if key in ("1", "2", "3", "4"):
            self.selection = _STARTS[int(key) - 1]
            return
        if key in ("\t", "backtab", "pageup", "pagedown"):
            step = -1 if key in ("backtab", "pageup") else 1
            self.selection = _STARTS[(self.section + step) % len(_STARTS)]
            return
        if key in ("home", "end"):
            self.selection = 0 if key == "home" else len(_NAMES) - 1
            return
        if key in ("j", "k"):
            self.selection = (self.selection + (1 if key == "j" else -1)) % len(_NAMES)
            return
        if key not in ("h", "l", " ", "-", "+", "="):
            return
        if self.selection >= _NETWORK:
            self._change_access(key)
            return
        step = -1 if key in ("h", "-") else 1
        if _NAMES[self.selection] == "Interface":
            self.ui = self.ui.cycle(step)
            self.changed.add("ui_language")
            return
        match self.selection:
            case 0 | 1:
                name, accent = self.theme.name, self.accent
                if self.selection == 0:
                    names = themes.names()
                    if self.copy and self.copy.name not in names:
                        names.append(self.copy.name)
                    i = names.index(name) if name in names else 0
                    name = names[(i + step) % len(names)]
                else:
                    i = _ACCENTS.index(accent) if accent in _ACCENTS else 0
                    accent = _ACCENTS[(i + step) % len(_ACCENTS)]
                try:
                    self.theme = (
                        with_accent(self.copy, accent)
                        if self.copy and name == self.copy.name
                        else themes.load(name, accent)
                    )
                    self.accent = accent
                except (ConfigError, ValueError):
                    self.error = "Cannot load this theme"
            case 2:
                self.scale = max(0.7, min(1.4, round(self.scale + 0.1 * step, 1)))
            case 3:
                self.karaoke = not self.karaoke
            case 4:
                self.delay = adjust_delay(self.delay, step)
            case 5:
                self.speed = max(0.25, min(3.0, self.speed + step * 0.25))

            case _:
                if self.selection >= _NAMES.index("View"):
                    key = tuple(VISUAL_OPTIONS)[self.selection - _NAMES.index("View")]
                    values = VISUAL_OPTIONS[key]
                    current = values.index(getattr(self.visuals, key))
                    self.visuals = replace(
                        self.visuals, **{key: values[(current + step) % len(values)]}
                    )
                    return
                option = tuple(LANGUAGE_OPTIONS)[self.selection - 6]
                choices = LANGUAGE_OPTIONS[option]
                index = choices.index(getattr(self.language, option))
                value = choices[(index + step) % len(choices)]
                change: dict[str, Any] = {option: value}
                self.language = replace(self.language, **change)

    def _values(self) -> tuple[str, ...]:
        return (
            self.theme.name,
            self.accent or "Auto",
            f"{self.scale:.0%}",
            "On" if self.karaoke else "Off",
            f"{self.delay:+} ms",
            f"{self.speed:g}x",
            LANGUAGES[self.language.preference].name,
            *(
                _DISPLAY.get(value, value.title())
                for value in (
                    self.language.engine,
                    self.language.font,
                    self.language.weight,
                    self.language.spacing,
                    self.language.wrap,
                    self.language.version,
                    self.language.direction,
                )
            ),
            self.visuals.view.title(),
            self.visuals.spectrum.title(),
            self.visuals.motion.title(),
            self.visuals.contrast.title(),
            self.visuals.background.title(),
            INTERFACES[self.ui.code],
            "On (locked)" if "offline" in self.locks else "On" if self.access.offline else "Off",
            "On" if self.access.covers else "Paused" if self.access.remote_artwork else "Off",
            "Off (locked)" if "cache" in self.locks else "On" if self.access.cache else "Off",
            *(
                f"#{self.access.order.index(name.lower()) + 1}"
                if name.lower() in self.access.order
                else "Off"
                for name in _NAMES[_PROVIDERS:]
            ),
        )

    def frame(
        self,
        width: int,
        height: int,
        persist: bool,
        *,
        position_ms: int = 0,
        cell: tuple[int, int] | None = None,
        artwork: bool = True,
    ) -> Frame:
        if self.gallery:
            return self.gallery.frame(
                width,
                height,
                self.language,
                self.visuals,
                persist,
                position_ms,
                cell,
                artwork,
                ui=self.ui,
            )
        if self.editor:
            return self.editor.frame(
                width, height, self.language, persist, self.visuals.contrast == "high", ui=self.ui
            )
        ui = self.ui
        picker = self.picker
        name = picker.focused if picker else self.language.preference
        options = replace(self.language, preference=name) if name else self.language
        frame = Frame(width, height, options)
        p = display_theme(self.theme, self.visuals.contrast).palette
        paper = p.background
        frame.fill(Style(bg=paper))
        ink = p.accent if self.visuals.contrast == "high" else self.accent or p.accent
        muted = blend(paper, p.text, 0.72)
        tint = blend(paper, ink, 0.20)
        left = max(0, (width - 54) // 2, min(2, (width - 28) // 2))
        right = width - left
        span = right - left
        top = max(0, (height - 26) // 2)
        footer = min(height - 1, top + 25)
        preview = height >= 16
        sample = footer - (5 if height >= 24 else 4)
        end = sample - 1 if preview else footer - 1

        def draw(
            row: int,
            x: int,
            text: str,
            fg: str,
            *,
            bg: str = paper,
            bold: bool = False,
            action: str = "",
            slot: int | None = None,
            center: bool = False,
            literal: bool = False,
        ) -> None:
            if not 0 <= row < height or x < 0:
                return
            size = display_width(text) if slot is None else slot
            frame.put_ui(
                x,
                row,
                text if literal else ui(text),
                Style(fg=fg, bg=bg, bold=bold),
                size,
                center=center,
            )
            if action:
                for col in range(x, min(width, x + size)):
                    frame.clicks[col, row] = action

        def centered(row: int, text: str, fg: str) -> None:
            draw(row, left, text, fg, slot=span, center=True)

        draw(
            top,
            left,
            "LANGUAGE" if picker else "SETTINGS",
            ink,
            bold=True,
            slot=11 if span >= 24 else 8,
        )
        if picker:
            count = len(picker.results)
            position = f"{picker.index + 1 if count else 0} / {count}"
            if span >= 18:
                draw(top, right - len(position), position, muted)
            search_y = top + (2 if height >= 21 else 1)
            search_bg = blend(paper, p.text, 0.09)
            draw(search_y, left, " " * span, ink, bg=search_bg)
            draw(search_y, left, " / ", ink, bg=search_bg, bold=True)
            prompt = "Type a name or code" if span >= 25 else "Search"
            query = picker.query or ui(prompt)
            clear = bool(picker.query) and span >= 22
            query_end = right - (7 if clear else 1)
            if clear:
                draw(search_y, right - 6, "Clear ", ink, bg=search_bg, action="\x15")
            frame.label(
                search_y,
                query,
                Style(fg=p.text if picker.query else muted, bg=search_bg),
                left + 3,
                query_end,
                language=LanguageConfig(),
                center=False,
            )
            first_row = search_y + (2 if height >= 14 else 1)
            items = picker.window(span, end - first_row)
            column_width = (span - 2) // 2 if picker.column_size else span
            for column, offset, key in items:
                row = first_row + offset
                x = left + column * (column_width + 2)
                info = LANGUAGES[key]
                selected = name == key
                bg = tint if selected else paper
                fg = ink if selected else p.text
                tag = info.tag if key != "original" else ""
                draw(row, x, " " * column_width, fg, bg=bg, action="pick:" + key)
                draw(row, x, "› " if selected else "  ", fg, bg=bg, bold=True)
                if key != "original":
                    pin = "★" if key in picker.favorites else "☆"
                    draw(
                        row,
                        x + column_width - 1,
                        pin,
                        ink if key in picker.favorites else muted,
                        bg=bg,
                        action="pin:" + key,
                    )
                draw(
                    row,
                    x + 2,
                    info.name,
                    fg,
                    slot=column_width - 10 if column_width >= 21 else column_width - 4,
                    bg=bg,
                    bold=selected,
                )
                if column_width >= 21:
                    draw(
                        row, x + column_width - len(tag) - 3, tag, ink if selected else muted, bg=bg
                    )
                if key == picker.current:
                    draw(row, x + column_width - 2, "✓", ink, bg=bg, bold=True)
            if not items:
                centered(first_row, "No matches", p.text)
                if end - first_row > 2:
                    centered(first_row + 2, "Backspace to edit", muted)
            elif picker.query and preview:
                sample = min(sample, first_row + max(row for _, row, _ in items) + 4)
            hint = (
                "* Pin / unpin    Ctrl+U Clear"
                if picker.query
                else "* Pin / unpin    ✓ Current    Home / End Jump"
            )
            if width < 46:
                hint = "* Pin / unpin"
        else:
            if span >= 40:
                draw(top, left + 12, "e  Palette", ink, bold=True, action="e")
            if span >= 52:
                draw(top, left + 25, "g Gallery", ink, bold=True, action="g")
            shortcut = "/  Find language" if span >= 28 else "/ Search"
            if span >= 18:
                draw(top, right - len(shortcut), shortcut, ink, bold=True, action="/")
            section = self.section
            start_index = _STARTS[section]
            stop_index = (*_STARTS, len(_NAMES))[section + 1]
            tab_y = top + (2 if height >= 15 else 1)
            if height >= 5:
                for number, tab in enumerate(_SECTIONS):
                    x = left + span * number // len(_SECTIONS)
                    size = left + span * (number + 1) // len(_SECTIONS) - x
                    selected = number == section
                    label = f"{number + 1}  {ui(tab)}" if size >= 12 else ui(tab)
                    if size < 7:
                        label = ("Main", "Text", "View", "Data")[number]
                    label = ui(label)
                    draw(
                        tab_y,
                        x,
                        label,
                        paper if selected else muted,
                        bg=ink if selected else blend(paper, p.text, 0.08),
                        bold=selected,
                        action=str(number + 1),
                        slot=size,
                        center=True,
                    )
            values = self._values()
            first_row = tab_y + (2 if height >= 15 else 1) if height >= 5 else int(height >= 3)
            # Give the focused value a dedicated line on narrow displays.
            stacked = span < 29 and end - first_row >= 2
            room = max(1, end - first_row - int(stacked))
            count = min(stop_index - start_index, room)
            first = max(start_index, min(self.selection - count // 2, stop_index - count))
            stride = 2 if room >= 2 * count - 1 and height >= 20 else 1
            for i in range(first, first + count):
                selected = self.selection == i
                row = first_row + (i - first) * stride + int(stacked and i > self.selection)
                bg = tint if selected else paper
                fg = ink if selected else p.text
                lang = _NAMES[i] == "Language"
                action = "/" if lang else f"setting:{i}:"
                draw(row, left, " " * span, fg, bg=bg, action=action)
                title = ("› " if selected else "  ") + ui(_NAMES[i])
                raw = values[i] if i == 0 or _NAMES[i] == "Interface" else ui(values[i])
                value_size = display_width(raw)
                if ui.code != "en" and (raw != values[i] or _NAMES[i] == "Interface"):
                    value_size = max(value_size, min(16, span // 3))
                if selected and stacked:
                    draw(row, left, title, fg, bg=bg, bold=True, slot=span)
                    row += 1
                    draw(row, left, " " * span, fg, bg=bg, action=action)
                    size = min(value_size, span - 4)
                    start = left + (span - size) // 2
                else:
                    size = min(value_size, max(1, span - (14 if span >= 29 else 10)))
                    start = right - 2 - size
                    draw(row, left, title, fg, bg=bg, bold=selected, slot=start - left - 2)
                draw(
                    row,
                    start,
                    raw,
                    fg if selected else muted,
                    slot=size,
                    center=True,
                    literal=True,
                    bg=bg,
                    bold=selected,
                    action="/" if lang else f"setting:{i}:l",
                )
                if selected:
                    draw(row, start - 2, "‹ ", ink, bg=bg, action=f"setting:{i}:h")
                    draw(row, start + size, " ›", ink, bg=bg, action=f"setting:{i}:l")
            if (
                height >= 10
                and not self.error
                and (not preview or row < end - 1 or sample + 2 < footer - 1)
            ):
                tip = "Tab  Switch section" if span >= 34 else "Tab  Section"
                index = f"{self.selection - start_index + 1} / {stop_index - start_index}"
                hint_y = end - 1 if preview and row < end - 1 else footer - 1
                draw(hint_y, left, tip, muted, action="\t")
                draw(hint_y, right - len(index), index, muted)
            hints = (
                "g Gallery · e Palette · ←→ Theme",
                "Auto uses the saved palette"
                if self.theme.fixed_colors
                else "Auto uses the cover accent",
                "Adjust the target size",
                "Highlight timed words",
                "Global delay · 0 resets song override",
                "Change the transition speed",
                "Space to search languages",
                "Auto uses Pango in Kitty",
                "Preview a typeface",
                "Emphasis for the active line",
                "Space between captions",
                "Smart allows up to three lines",
                "Uses your alternate LRC files",
                "Auto follows the first strong letter",
                "f cycles views in the current terminal",
                "b changes style · v toggles spectrum",
                "Subtle keeps the background still",
                "High hides the backdrop · c toggles contrast",
                "g Preview gallery · B Cycle background",
                "Changes menus and controls only",
            )
            if self.selection >= _PROVIDERS:
                hint = (
                    "Space toggles · + earlier · - later"
                    if span >= 34
                    else "Space on/off · +/- rank"
                )
            elif self.selection >= _NETWORK:
                hint = (
                    "Block providers and remote covers",
                    "Allow cover downloads when online",
                    "Read and save downloaded lyrics",
                )[self.selection - _NETWORK]
            else:
                hint = hints[self.selection]
        if preview and name:
            draw(sample - 1, left, "─" * span, blend(paper, p.text, 0.24))
            if not picker and self.selection >= _NETWORK:
                status = "Offline" if self.access.offline else "Online"
                covers = "remote covers" if self.access.covers else "local covers"
                centered(sample, f"{ui(status)} · {ui(covers)}", ink)
                sources = ui("Local files") + (" + " + ui("cache") if self.access.cache else "")
                if self.access.providers:
                    count = len(self.access.providers)
                    sources += f" + {count} " + ui("providers" if count != 1 else "provider")
                if span < len(sources):
                    sources = ui("Files") + (" + " + ui("cache") if self.access.cache else "")
                    if self.access.providers:
                        sources += f" + {len(self.access.providers)} " + ui("online")
                centered(sample + 1, sources, p.text)
            elif not picker and _NAMES[self.selection] == "Spectrum":
                from services.spectrum import preview_levels

                levels = preview_levels(1250)
                x = left + max(0, (span - len(levels)) // 2)
                draw_spectrum(
                    frame, levels, x, sample, span, 2, ink, paper, mode=self.visuals.spectrum
                )
            else:
                frame.label(
                    sample,
                    LANGUAGES[name].sample,
                    Style(fg=ink, bg=paper, bold=True),
                    left,
                    right,
                    rows=2,
                    scale=self.scale,
                    shaped=True,
                )
                if options.engine in ("auto", "pango"):
                    if not available():
                        hint = "Pango unavailable"
                    elif not supported(name, options.font):
                        hint = "Missing font for preview"
        if self.error:
            centered(footer - 1, self.error, p.error)
        elif preview and name:
            centered(sample + 2, hint, muted)
        action = "Save" if persist else "Apply"
        back = "Cancel"
        if picker and not picker.direct:
            action, back = "Choose", "Back"
        accept, cancel = ui.footer(action if name else "", back, span)
        nav = ui("↑↓ Move   ←→ Change" if not picker else "Arrows to move")
        if not name:
            nav = ui("Ctrl+U Clear")
        cancel_x = right - display_width(cancel)
        accept_x = max(left, cancel_x - display_width(accept) - 3)
        if accept_x - left >= display_width(nav) + 3:
            draw(footer, left, nav, muted, literal=True)
        elif accept_x - left >= 8:
            draw(footer, left, "↑↓  ←→", muted)
        draw(footer, accept_x, accept, ink, bold=True, action="\r", literal=True)
        draw(footer, cancel_x, cancel, p.text, action="\x1b", literal=True)
        return frame


def adjust_delay(current: int, step: int) -> int:
    return max(-10000, min(10000, current + step * 100))
