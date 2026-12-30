"""RenderService (T4): render loop that owns screen output and input.

The only thread that writes to the terminal. Holds the display state (track,
lyrics, sync index, artwork, theme), consumes events off the bus, and emits a
60 FPS diffed frame each iteration. Also reads non-blocking keys: ``q``/``Esc``
quit, ``t`` cycles themes, ``r`` reloads config.
"""

from __future__ import annotations

import codecs
import math
import os
import queue
import select
import sys
import termios
import threading
import time
import tty
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

from animations.artwork import ArtworkMotion
from animations.easing import Easing
from animations.engine import Animation, AnimationEngine
from animations.factory import AnimationFactory
from config.access import AccessPolicy
from config.interface import Interface
from config.languages import LANGUAGES, language_from_tag
from config.loader import save_language_preference, save_preferences
from config.settings import VISUAL_OPTIONS, AppConfig, LanguageConfig, Settings, VisualConfig
from lyrics.matches import MatchRequest
from lyrics.model import LyricLine, Lyrics, Track
from lyrics.sync import SyncEngine
from lyrics.timing import SongTiming, countdown
from providers.base import SearchResult
from renderer.frame import Frame, ImagePlacement
from renderer.input import InputDecoder
from renderer.language_picker import LanguagePicker
from renderer.layout import Layout
from renderer.matches import MatchMenu
from renderer.menu import Menu, adjust_delay
from renderer.renderer import Renderer
from renderer.screen import Screen
from renderer.shortcuts import Shortcuts
from renderer.spectrum import draw_spectrum
from renderer.widget import widget_frame
from services.artwork import Artwork
from services.spectrum import Spectrum
from theme.backgrounds import PROCEDURAL, background_png
from theme.model import Theme, display_theme
from theme.wallust import palette_path
from utils.errors import ConfigError
from utils.events import Event, EventBus, EventType
from utils.log import LogManager
from utils.text import display_width, truncate
from utils.timing import FramePacer, PlaybackClock
from wrappers.theme import ThemeWrapper

_PREVIOUS_VISIBLE = 4
_FOLLOWING_VISIBLE = 4


class RenderService:
    """Compose and emit frames; read user input."""

    def __init__(
        self,
        renderer: Renderer,
        screen: Screen,
        layout: Layout,
        engine: AnimationEngine,
        anim_factory: AnimationFactory,
        theme_wrapper: ThemeWrapper,
        bus: EventBus,
        log: LogManager,
        fps: int = 60,
        animation_speed: float = 1.0,
        theme_name: str = "spotify",
        theme_accent: str | None = None,
        no_artwork: bool = False,
        widget: bool = False,
        spectrum: Spectrum | None = None,
        commands: queue.Queue[str] | None = None,
        reload_config: Callable[[], Settings] | None = None,
        app: AppConfig = AppConfig(),
        language: LanguageConfig = LanguageConfig(),
        preferences: Path | None = None,
        demo: bool = False,
        visuals: VisualConfig = VisualConfig(),
        policy: AccessPolicy | None = None,
        theme_favorites: tuple[str, ...] = (),
        hidden: threading.Event | None = None,
        idle_close: int = 0,
    ) -> None:
        self._policy = policy or AccessPolicy(Settings(), offline=demo)
        self._widget = widget
        self._hidden = hidden
        self._idle_close = idle_close
        self._player_name = app.player if not demo else "auto"
        self._visuals = visuals
        self._art_motion = ArtworkMotion()
        self._ui = Interface(app.ui_language)
        self._language = language
        self._preferences = preferences
        self._menu: Menu | None = None
        self._shortcuts: Shortcuts | None = None
        self._matches: MatchMenu | None = None
        self._refreshing = False
        self._demo = demo
        self._timing = SongTiming(
            preferences.parent / "timing" if preferences and not demo else None
        )
        self._default_delay = app.lyric_delay_ms
        self._delay = app.lyric_delay_ms
        self._scale = app.lyric_scale
        self._karaoke = app.karaoke
        self._versions: tuple[Lyrics, ...] = ()
        self._notice = ""
        self._notice_until = 0.0
        self._input = InputDecoder()
        self._utf8 = codecs.getincrementaldecoder("utf-8")(errors="ignore")
        self._clicks: dict[tuple[int, int], str] = {}
        self._spectrum = spectrum
        self._commands = commands
        self._renderer = renderer
        self._screen = screen
        self._layout = layout
        self._engine = engine
        self._anim_factory = anim_factory
        self._theme_wrapper = theme_wrapper
        self._bus = bus
        self._log = log.child("render")
        self._fps = fps
        self._speed = animation_speed
        self._theme_accent = theme_accent
        self._no_artwork = no_artwork
        self._reload_config = reload_config

        self._theme_favorites = theme_favorites
        self._theme_names = theme_wrapper.names()
        self._theme_index = (
            max(0, self._theme_names.index(theme_name)) if theme_name in self._theme_names else 0
        )
        self._theme = theme_wrapper.load(theme_name, theme_accent)
        self._update_display()
        self._palette_check = 0.0
        self._palette_stamp = -1

        self._clock = PlaybackClock()
        self._track: Track | None = None
        self._lyrics: Lyrics | None = None
        self._lyrics_failed = False
        self._sync: SyncEngine | None = None
        self._widget_lines: list[str] = []
        self._slide_start: int | None = None
        self._prev_index = -1
        self._fade_id: int | None = None
        self._player_ok = False
        self._cover_accent: str | None = None
        self._box_png: bytes | None = None
        self._bg_png: bytes | None = None
        self._saved_attrs: Any | None = None

        self._events: queue.SimpleQueue[Event] = queue.SimpleQueue()
        self._handlers: dict[EventType, Callable[[Event], None]] = {}
        self._register_handlers()

    # -- event handlers ---------------------------------------------------------

    def _register_handlers(self) -> None:
        self._subscribe(EventType.TRACK_CHANGED, self._on_track_changed)
        self._subscribe(EventType.METADATA_UPDATED, self._on_metadata_updated)
        self._subscribe(EventType.PLAYBACK_STARTED, self._on_playback_started)
        self._subscribe(EventType.PLAYBACK_RESUMED, self._on_playback_resumed)
        self._subscribe(EventType.PLAYBACK_PAUSED, self._on_playback_paused)
        self._subscribe(EventType.POSITION, self._on_position)
        self._subscribe(EventType.SEEKED, self._on_seeked)
        self._subscribe(EventType.MATCH_UPDATE, self._on_match_update)
        self._subscribe(EventType.LYRICS_LOADED, self._on_lyrics_loaded)
        self._subscribe(EventType.LYRICS_FAILED, self._on_lyrics_failed)
        self._subscribe(EventType.ARTWORK_READY, self._on_artwork_ready)
        self._subscribe(EventType.PLAYER_AVAILABLE, self._on_player_available)
        self._subscribe(EventType.PLAYER_UNAVAILABLE, self._on_player_unavailable)

    def _subscribe(self, kind: EventType, handler: Callable[[Event], None]) -> None:
        self._handlers[kind] = handler
        self._bus.subscribe(kind, self._events.put)

    def _drain_events(self) -> bool:
        changed = False
        while True:
            try:
                event = self._events.get_nowait()
            except queue.Empty:
                return changed
            if event.type != EventType.POSITION or event.payload.playing != self._clock.playing():
                changed = True
            self._handlers[event.type](event)

    def _on_track_changed(self, event: Event) -> None:
        self._close_matches()
        self._refreshing = not self._demo
        self._track = event.payload
        self._art_motion.change(
            bool(event.payload.art_url) and self._visuals.motion != "off",
            time.perf_counter() * 1000,
        )
        self._delay = self._timing.get(self._track, self._default_delay)
        self._lyrics = None
        self._versions = ()
        self._lyrics_failed = False
        self._sync = None
        self._widget_lines = []
        self._slide_start = None
        self._prev_index = -1
        self._box_png = None
        self._cover_accent = None
        self._bg_png = None
        self._clock.reset()

    def _on_metadata_updated(self, event: Event) -> None:
        track: Track = event.payload
        if not self._track or track.track_id != self._track.track_id:
            return
        if track.duration_ms != self._track.duration_ms:
            self._delay = self._timing.get(track, self._default_delay)
        self._track = track

    def _on_playback_started(self, event: Event) -> None:
        playback = event.payload
        self._clock.update(True, playback.position_ms)

    def _on_playback_resumed(self, event: Event) -> None:
        self._on_playback_started(event)

    def _on_playback_paused(self, event: Event) -> None:
        playback = event.payload
        self._clock.update(False, playback.position_ms)

    def _on_position(self, event: Event) -> None:
        self._clock.update(event.payload.playing, event.payload.position_ms)

    def _on_seeked(self, event: Event) -> None:
        playback = event.payload
        self._clock.update(playback.playing, playback.position_ms)
        self._slide_start = None
        self._prev_index = -1  # retrigger line animations after jump

    def _on_lyrics_loaded(self, event: Event) -> None:
        track, lyrics = event.payload
        if self._track is None or track.track_id != self._track.track_id:
            return
        self._refreshing = False
        self._versions = (lyrics, *lyrics.variants)
        self._preferred_version()

    def _preferred_version(self) -> None:
        if self._versions:
            selected = next(
                (v for v in self._versions[1:] if v.source_provider == self._language.version),
                self._versions[0],
            )
            self._select_version(selected)

    def _apply_language(self, language: LanguageConfig, *, refresh: bool = False) -> None:
        old = self._language
        self._language = language
        if language.version != old.version:
            self._preferred_version()
        if refresh or language.preference != old.preference:
            self._refreshing = self._track is not None and not self._demo
            self._bus.publish(EventType.LANGUAGE_CHANGED, (language.preference, self._track))

    def _missing_lyrics(self, fallback: str) -> str:
        access = self._policy.current
        if not self._lyrics_failed:
            return self._ui("Searching for lyrics…")
        return self._ui(fallback if access.providers or self._demo else access.miss)

    def _render_language(self) -> LanguageConfig:
        if self._lyrics and self._language.preference == "original":
            hint = language_from_tag(self._lyrics.language)
            if hint != "original":
                return replace(self._language, preference=hint)
        return self._language

    def _select_version(self, lyrics: Lyrics) -> None:
        self._slide_start = None
        self._lyrics = lyrics
        self._widget_lines = [line.text for line in lyrics.lines]
        self._lyrics_failed = False
        self._sync = SyncEngine([line.time_ms for line in lyrics.lines])
        self._prev_index = -1

    def _on_lyrics_failed(self, event: Event) -> None:
        track = event.payload
        if self._track is not None and track.track_id == self._track.track_id:
            self._lyrics = None
            self._versions = ()
            self._refreshing = False
            self._lyrics_failed = True
            self._sync = None
            self._widget_lines = []

    def _on_artwork_ready(self, event: Event) -> None:
        artwork: Artwork | None = event.payload
        if self._track is None or self._no_artwork:
            return
        if artwork is not None and artwork.track_id != self._track.track_id:
            return
        self._art_motion.ready(artwork, time.perf_counter() * 1000)
        self._box_png = artwork.cover if artwork else None
        self._bg_png = artwork.backdrop if artwork else None
        self._cover_accent = artwork.accent if artwork else None

    def _on_player_available(self, event: Event) -> None:
        self._player_ok = True

    def _on_player_unavailable(self, event: Event) -> None:
        self._close_matches()
        self._player_ok = False
        self._art_motion.change(False, 0)
        self._lyrics = None
        self._versions = ()
        self._sync = None
        self._track = None
        self._widget_lines = []
        self._clock.reset()
        self._box_png = None
        self._cover_accent = None
        self._bg_png = None

    # -- main loop ---------------------------------------------------------------

    def run(self, stop: threading.Event) -> None:
        """Enter the terminal, render at ``fps``, handle input until ``stop``."""
        self._enter_terminal()
        try:
            pacer = FramePacer(self._fps)
            idle_since = time.monotonic()
            refresh = 0.0
            while not stop.is_set():
                now_ms = time.perf_counter() * 1000.0
                pending = self._drain_events()
                if self._theme.name == "wallust" and now_ms >= self._palette_check:
                    self._palette_check = now_ms + 1000
                    self._refresh_palette()
                changed = self._handle_input(stop)
                active = bool(self._menu or self._matches or self._shortcuts)
                if self._clock.playing() or active or changed:
                    idle_since = time.monotonic()
                elif self._idle_close and time.monotonic() - idle_since >= self._idle_close:
                    stop.set()
                    break
                if self._hidden and self._hidden.is_set():
                    stop.wait(0.2)
                    refresh = 0
                    continue
                self._screen.set_mouse(
                    self._uses_widget()
                    or self._menu is not None
                    or self._matches is not None
                    or self._shortcuts is not None
                )
                resized = self._screen.handle_resize()
                if resized:
                    width, height = self._screen.size()
                    self._layout.resize(width, height)
                    self._bus.publish(EventType.WINDOW_RESIZED)
                if not (self._clock.playing() or active):
                    live = self._spectrum and self._spectrum.enabled and not self._demo
                    if not (changed or resized or pending) and now_ms < refresh:
                        stop.wait(0.04)
                        continue
                    refresh = now_ms + (100 if live else 1500)
                else:
                    refresh = 0
                frame = self._build_frame(now_ms)
                self._screen.repaint(frame)
                self._clicks = frame.clicks
                pacer.tick()
        finally:
            self._exit_terminal()

    # -- frame composition ---------------------------------------------------------

    def _uses_widget(self) -> bool:
        return self._widget or self._visuals.view != "auto"

    def _update_display(self) -> None:
        self._display = display_theme(self._theme, self._visuals.contrast)
        self._renderer.set_theme(self._display)

    def _apply_visuals(self, visuals: VisualConfig) -> None:
        previous = self._visuals
        self._visuals = visuals
        if previous.contrast != visuals.contrast:
            self._update_display()
        if previous.motion != visuals.motion:
            self._bus.publish(EventType.MOTION_CHANGED, visuals.motion)
        if previous.view != visuals.view or visuals.motion == "off":
            self._slide_start = None
            self._prev_index = -1

    def _build_frame(self, now_ms: float) -> Frame:
        if self._shortcuts:
            theme = (
                display_theme(self._menu.theme, self._menu.visuals.contrast)
                if self._menu
                else self._display
            )
            return self._shortcuts.frame(
                self._layout.width,
                self._layout.height,
                theme,
                ui=self._menu.ui if self._menu else self._ui,
            )
        if self._matches:
            return self._matches.frame(
                self._layout.width,
                self._layout.height,
                self._display,
                self._clock.position_ms() - self._delay,
                ui=self._ui,
            )
        if self._menu:
            return self._menu.frame(
                self._layout.width,
                self._layout.height,
                self._preferences is not None,
                position_ms=self._clock.position_ms(),
                cell=self._screen.graphic_cell,
                artwork=not self._no_artwork,
            )
        if time.monotonic() >= self._notice_until:
            self._notice = ""
        art = self._art_motion.sample(
            now_ms, self._clock.playing(), self._visuals.motion, self._speed
        )
        self._box_png, self._bg_png = art if art else (None, None)
        if self._uses_widget():
            return self._widget_frame()
        frame = self._lyrics_frame(now_ms)
        if (
            self._spectrum
            and self._spectrum.enabled
            and frame.height >= 18
            and not any(y < 3 and y + label.rows > 1 for y, label in frame.labels.items())
        ):
            width = min(32, frame.width // 2)
            draw_spectrum(
                frame,
                self._spectrum.levels(self._clock.position_ms()),
                (frame.width - width) // 2,
                1,
                width,
                2,
                self._display.palette.accent,
                None if frame.background_placement else self._display.palette.background,
                self._spectrum.unavailable,
                self._visuals.spectrum,
            )
        return frame

    def _lyrics_frame(self, now_ms: float) -> Frame:
        box = self._box_placement()
        background = self._bg_placement()
        if not self._player_ok:
            return self._renderer.render(
                None,
                (),
                (),
                0.0,
                {},
                box,
                background,
                status_line=self._notice
                or self._ui("Waiting for {player} · q to quit").format(player=self._waiting_for()),
            )
        if self._lyrics is None or self._sync is None:
            status = self._missing_lyrics("No lyrics found")
            return self._renderer.render(
                None,
                (),
                (),
                0.0,
                {},
                box,
                background,
                status_line=self._notice or self._status_prefix(status),
            )

        position_ms = self._clock.position_ms() - self._delay
        index = self._sync.find_index(position_ms)
        if index != self._prev_index and self._visuals.motion != "off":
            self._fade_id = self._engine.play(
                Animation(
                    "fade",
                    int(self._theme.anim.fade_ms / self._speed),
                    easing_from(self._theme),
                    0.0,
                    1.0,
                ),
                now_ms,
            )

        lines = self._lyrics.lines
        current = lines[index] if 0 <= index < len(lines) else None
        gap = countdown(lines, index, position_ms, animate=self._visuals.motion != "off")
        if gap:
            current = LyricLine(position_ms, gap)

        previous = lines[max(0, index - _PREVIOUS_VISIBLE) : index] if index > 0 else ()
        following = (
            lines[index + 1 : index + 1 + _FOLLOWING_VISIBLE] if -1 <= index < len(lines) else ()
        )

        progress = self._line_progress(position_ms, index, lines)
        anim_values = {
            "slide": self._slide(index, position_ms + self._delay),
            "fade": self._fade_value(now_ms) if self._visuals.motion != "off" else 1.0,
            "glow": self._glow_value(now_ms) if self._visuals.motion != "off" else 0.0,
        }

        status_line = self._status_prefix(self._lyrics.source_provider or "lyrics")
        frame = self._renderer.render(
            current,
            previous,
            following,
            progress,
            anim_values,
            box,
            background,
            status_line=self._notice or status_line,
            highlight=current.highlighted(position_ms) if current and self._karaoke else None,
            lyric_scale=self._scale,
            cell=self._screen.graphic_cell,
            language=self._render_language(),
        )

        if current and self._karaoke and self._clock.playing() and self._visuals.motion != "off":
            frame.fade_word(current, position_ms)
        return frame

    def _slide(self, index: int, pos: int) -> float:
        if index != self._prev_index:
            adjacent = index > 0 and index == self._prev_index + 1 and self._visuals.motion != "off"
            self._slide_start = pos if adjacent and self._clock.playing() else None
            self._prev_index = index
        slide = 1.0
        if not self._clock.playing():
            self._slide_start = None
        if self._slide_start is not None and self._theme.anim.slide_ms:
            elapsed = (pos - self._slide_start) * self._speed
            duration = float(self._theme.anim.slide_ms)
            if self._visuals.motion == "cinematic":
                duration = max(340.0, duration)
            if self._sync and self._sync.line_time(index + 1) > 0:
                span = self._sync.line_time(index + 1) - self._sync.line_time(index)
                duration = min(duration, max(1.0, span * self._speed / 2))
            slide = easing_from(self._theme).apply(max(0.0, min(1.0, elapsed / duration)))
            if slide >= 1:
                self._slide_start = None
        return slide

    def _waiting_for(self) -> str:
        return self._ui("a media player") if self._player_name == "auto" else self._player_name

    def _widget_frame(self) -> Frame:
        track = self._track
        pos = self._clock.position_ms() if track else 0
        message = (
            self._ui("Start playback to see lyrics")
            if self._player_name == "auto"
            else self._ui("Waiting for {player}").format(player=self._player_name)
        )
        if track:
            message = self._missing_lyrics("No synced lyrics found")
        lyric_pos = pos - self._delay
        index = self._sync.find_index(lyric_pos) if self._sync else -1
        highlight = (
            self._lyrics.lines[index].highlighted(lyric_pos)
            if self._lyrics and index >= 0 and self._karaoke
            else None
        )
        gap = (
            countdown(self._lyrics.lines, index, lyric_pos, animate=self._visuals.motion != "off")
            if self._lyrics
            else ""
        )
        if gap:
            highlight = None
        slide = self._slide(index, pos)
        frame = widget_frame(
            self._layout.width,
            self._layout.height,
            self._theme,
            track.title if track else "",
            track.artist if track else "",
            self._widget_lines,
            index,
            self._clock.playing(),
            pos,
            track.duration_ms if track else 0,
            message,
            self._box_png,
            self._bg_placement(),
            ui=self._ui,
            album=track.album if track else "",
            highlight=highlight,
            lyric_scale=self._scale,
            notice=self._notice,
            accent=self._theme_accent or self._cover_accent,
            slide=slide,
            visuals=self._visuals,
            countdown=gap,
            cell_ratio=self._screen.cell_ratio,
            cell=self._screen.graphic_cell,
            language=self._render_language(),
            levels=self._spectrum.levels(pos) if self._spectrum else (),
            unavailable=self._spectrum.unavailable if self._spectrum else False,
        )

        if (
            self._lyrics
            and index >= 0
            and highlight
            and self._clock.playing()
            and self._visuals.motion != "off"
        ):
            frame.fade_word(self._lyrics.lines[index], lyric_pos)
        return frame

    def _line_progress(self, position_ms: int, index: int, lines: tuple[LyricLine, ...]) -> float:
        if index < 0 or index >= len(lines):
            return 0.0
        current_time = lines[index].time_ms
        if index + 1 < len(lines):
            next_time = lines[index + 1].time_ms
            return max(
                0.0, min(1.0, (position_ms - current_time) / max(1, next_time - current_time))
            )
        if self._track and self._track.duration_ms > current_time:
            return max(
                0.0,
                min(1.0, (position_ms - current_time) / (self._track.duration_ms - current_time)),
            )
        return 1.0

    def _fade_value(self, now_ms: float) -> float:
        if self._fade_id is None:
            return 1.0
        return max(0.0, min(1.0, self._engine.sample(self._fade_id, now_ms, default=1.0)))

    def _glow_value(self, now_ms: float) -> float:
        period = max(100, self._theme.anim.pulse_ms / self._speed)
        phase = (now_ms % period) / period
        return 0.5 + 0.5 * math.sin(2.0 * math.pi * phase)

    def _status_prefix(self, tail: str) -> str:
        track = self._track
        if track is None:
            return tail
        title = truncate(track.title, 40)
        artist = truncate(track.artist, 30)
        position = self._clock.position_ms()
        total = track.duration_ms or 0
        time_str = f"{_fmt_ms(position)} / {_fmt_ms(total)}"
        width = self._layout.width
        details = f"{artist} — {title}"
        for candidate in (f"{details} · {tail} · {time_str}", f"{title} · {tail} · {time_str}"):
            if display_width(candidate) <= width:
                return candidate
        if not self._lyrics:
            return truncate(tail, width)
        space = width - len(time_str) - 3
        return f"{truncate(title, space)} · {time_str}" if space >= 4 else time_str

    def _box_placement(self) -> ImagePlacement | None:
        if self._box_png is None:
            return None
        size = min(12, self._layout.width // 8, self._layout.height - 12)
        if size < 4:
            return None
        return ImagePlacement(self._box_png, self._layout.width - size - 1, 1, size, size // 2, z=0)

    def _bg_placement(self) -> ImagePlacement | None:
        mode = self._visuals.background
        if self._no_artwork or self._visuals.contrast == "high" or mode == "solid":
            return None
        if mode in PROCEDURAL:
            if self._screen.graphic_cell is None:
                return None
            png = background_png(
                self._theme.palette, mode, self._clock.position_ms(), self._visuals.motion
            )
            return ImagePlacement(png, 0, 0, self._layout.width, self._layout.height, z=-1)
        if self._theme.fixed_colors or not self._bg_png:
            return None
        return ImagePlacement(self._bg_png, 0, 0, self._layout.width, self._layout.height, z=-1)

    # -- input --------------------------------------------------------------------

    def _handle_input(self, stop: threading.Event) -> bool:
        items = self._input.feed(self._read_keys(), time.monotonic(), arrows=True)
        for item in items:
            key = self._clicks.get(item, "") if isinstance(item, tuple) else item
            if self._shortcuts:
                if self._shortcuts.handle(key):
                    self._shortcuts = None
            elif key == "?" and not (self._menu and self._menu.picker):
                self._shortcuts = Shortcuts()
            elif self._matches:
                self._edit_matches(key)
            elif self._menu:
                self._edit_menu(key)
            elif key == "m":
                if self._track and not self._refreshing:
                    self._matches = MatchMenu(
                        self._track,
                        self._versions,
                        self._lyrics,
                        self._demo,
                        offline=not self._policy.current.providers,
                    )
                else:
                    self._notify("Waiting for lyrics" if self._track else "Select a track first")
            elif key in ("s", "/", "o", "e", "g", "i"):
                self._menu = Menu(
                    self._theme,
                    self._theme_accent,
                    self._scale,
                    self._karaoke,
                    self._default_delay,
                    self._speed,
                    language=self._language,
                    visuals=self._visuals,
                    access=self._policy.current,
                    locks=self._policy.locks,
                    favorites=self._theme_favorites,
                    ui=self._ui,
                )
                if key == "g":
                    self._menu.browse(self._theme_wrapper, direct=True)
                if key == "e":
                    self._menu.edit_palette(self._theme_wrapper, direct=True)
                if key == "i":
                    self._menu.interface_baseline = self._menu.data()
                    self._menu.change("i", self._theme_wrapper)
                if key == "o":
                    self._menu.change("4", self._theme_wrapper)
                if key == "/":
                    self._menu.picker = LanguagePicker(
                        self._language.preference, self._language.favorites, direct=True
                    )
            elif key in ("+", "=", "-", "0"):
                self._adjust_timing(key)
            elif key == "l":
                if len(self._versions) > 1 and self._lyrics:
                    index = (self._versions.index(self._lyrics) + 1) % len(self._versions)
                    self._select_version(self._versions[index])
                    self._notify(
                        "Original" if index == 0 else self._versions[index].source_provider.title()
                    )
                else:
                    self._notify("No alternate lyrics available")
            elif key in ("q", "\x1b"):
                stop.set()
            elif (key in (" ", "n", "p") or key.startswith("seek:")) and self._commands is not None:
                try:
                    self._commands.put_nowait(
                        {" ": "play-pause", "n": "next", "p": "previous"}.get(key, key)
                    )
                except queue.Full:
                    pass
            elif key in ("f", "b", "c", "B"):
                field = {"f": "view", "b": "spectrum", "c": "contrast", "B": "background"}[key]
                choices = VISUAL_OPTIONS[field]
                choice = choices[(choices.index(getattr(self._visuals, field)) + 1) % len(choices)]
                self._apply_visuals(replace(self._visuals, **{field: choice}))
                self._notify(f"{self._ui(field.title())}  {self._ui(choice.title())}")
            elif key == "v" and self._spectrum:
                self._spectrum.toggle()
            elif key == "t":
                self._cycle_theme()
            elif key == "r":
                self._reload()
        return bool(items)

    def _close_matches(self) -> None:
        if self._matches:
            self._matches.cancel()
            self._matches = None

    def _edit_matches(self, key: str) -> None:
        if key in ("q", "\x1b", "m"):
            self._close_matches()
            return
        assert self._matches
        choice = self._matches.handle(key)
        if isinstance(choice, MatchRequest):
            self._bus.publish(EventType.MATCH_REQUEST, choice)
        elif isinstance(choice, Lyrics):
            self._select_version(choice)
            self._close_matches()
            self._notify(self._ui("Using") + " " + choice.source_provider)

    def _on_match_update(self, event: Event) -> None:
        incoming, result = event.payload
        menu = self._matches
        if not menu or menu.pending is None:
            return
        request = menu.pending
        if (
            request is not incoming
            or not self._track
            or request.track.track_id != self._track.track_id
        ):
            return
        if isinstance(result, SearchResult):
            menu.results.append(result)
            if len(menu.results) == 1:
                menu.index = len(menu.versions) + 1
            menu.message = self._ui("{count} matches · searching…").format(count=len(menu.results))
            return
        menu.pending = None
        if isinstance(result, Lyrics):
            self._versions = (result, *(v for v in self._versions if v != result))
            self._select_version(result)
            self._close_matches()
            self._notify(self._ui("Using") + " " + result.source_provider)
        elif request.selection:
            menu.message = "Match unavailable · try another"
        else:
            menu.message = (
                self._ui("{count} matches").format(count=len(menu.results))
                if menu.results
                else "No matches found"
            )

    def _adjust_timing(self, key: str) -> None:
        if not self._track:
            self._notify("Select a track first")
            return
        reset = key == "0"
        self._delay = (
            self._default_delay if reset else adjust_delay(self._delay, -1 if key == "-" else 1)
        )
        self._prev_index = -1
        self._slide_start = None
        try:
            self._timing.set(self._track, None if reset else self._delay)
        except OSError:
            self._notify(self._ui("Delay {delay:+} ms · could not save").format(delay=self._delay))
            return
        label = "Default" if reset else "Song delay"
        self._notify(f"{self._ui(label)}  {self._delay:+} ms")

    def _notify(self, text: str) -> None:
        self._notice = self._ui(text)
        self._notice_until = time.monotonic() + 1.5

    def _edit_menu(self, key: str) -> None:
        draft = self._menu
        if not draft:
            return
        direct = False
        if draft.gallery:
            gallery = draft.gallery
            action = gallery.handle(key)
            if action == "cancel":
                draft.gallery = None
                if gallery.direct:
                    self._menu = None
                return
            if action != "accept":
                return
            if gallery.selected.name != draft.theme.name:
                draft.accent = None
            draft.theme = gallery.selected
            draft.favorites = gallery.favorites
            draft.visuals = replace(draft.visuals, background=gallery.background)
            draft.error = ""
            direct = gallery.direct
            if not direct:
                draft.gallery = None
                draft.selection = 0
                return
        if draft.editor:
            editor = draft.editor
            action = editor.handle(key)
            if action == "cancel":
                draft.editor = None
                if editor.direct:
                    self._menu = None
                return
            if action != "accept":
                return
            try:
                self._theme_wrapper.check_name(editor.name)
            except ConfigError as exc:
                editor.error = str(exc)
                return
            draft.copy = draft.theme = editor.result()
            draft.accent = None
            draft.error = ""
            direct = editor.direct
            if not direct:
                draft.editor = None
                draft.selection = 0
                return
        if draft.picker:
            picker = draft.picker
            draft.error = ""
            if key == "\x1b":
                draft.picker = None
                if picker.direct:
                    self._menu = None
                return
            choice = picker.handle(key)
            if choice is None:
                return
            if not picker.direct:
                draft.choose_language(choice)
                return
            if self._preferences:
                try:
                    save_language_preference(self._preferences, choice, picker.favorites)
                except (OSError, ConfigError):
                    draft.error = "Could not save language"
                    return
            self._apply_language(
                replace(draft.language, preference=choice, favorites=picker.favorites)
            )
            self._menu = None
            self._notify(self._ui("Language") + "  " + self._ui(LANGUAGES[choice].name))
            return
        if key in ("q", "\x1b"):
            self._menu = None
        elif key in ("\n", "\r"):
            created = None
            try:
                if draft.copy and draft.theme.name == draft.copy.name:
                    created = self._theme_wrapper.save_copy(
                        draft.copy, session=self._preferences is None
                    )
                if self._preferences:
                    changes = draft.data()
                    if direct:
                        changes = {"theme": changes["theme"]}
                        if draft.gallery and draft.visuals.background != self._visuals.background:
                            changes["visuals"] = {"background": draft.visuals.background}
                    save_preferences(self._preferences, changes)
            except (OSError, ConfigError):
                if created:
                    try:
                        created.unlink(missing_ok=True)
                    except OSError:
                        draft.error = "Copy saved, preferences failed"
                draft.error = draft.error or "Could not save settings"
                if draft.editor:
                    draft.editor.error = draft.error
                if draft.gallery:
                    draft.gallery.error = draft.error
                return
            self._ui = draft.ui
            self._theme_favorites = draft.favorites
            self._theme_accent = draft.accent
            self._speed = draft.speed
            before = self._policy.current
            self._policy.apply(draft.access)
            self._apply_language(
                draft.language,
                refresh=before.lyric_sources != self._policy.current.lyric_sources
                and self._lyrics is None,
            )
            self._apply_visuals(draft.visuals)
            self._scale = draft.scale
            self._karaoke = draft.karaoke
            self._default_delay = draft.delay
            self._delay = self._timing.get(self._track, draft.delay)
            self._theme_names = self._theme_wrapper.names()
            if draft.theme.name in self._theme_names:
                self._theme_index = self._theme_names.index(draft.theme.name)
            self._set_theme(draft.theme)
            self._menu = None
            if direct:
                self._notify(
                    self._ui("Saved" if self._preferences else "Using") + " " + draft.theme.name
                )
            else:
                self._notify("Settings saved" if self._preferences else "Settings applied")
        else:
            draft.change(key, self._theme_wrapper)

    def _read_keys(self) -> str:
        try:
            fd = sys.stdin.fileno()
        except (AttributeError, OSError):
            return ""
        keys = ""
        while select.select([fd], [], [], 0)[0]:
            try:
                chunk = os.read(fd, 64)
            except OSError:
                break
            if not chunk:
                break
            keys += self._utf8.decode(chunk)
        return keys

    def _refresh_palette(self) -> None:
        try:
            stamp = palette_path().stat().st_mtime_ns
            if stamp == self._palette_stamp:
                return
            theme = self._theme_wrapper.load("wallust", self._theme_accent)
        except (OSError, ConfigError):
            # Wallust may be between writes. Keep the last usable colors.
            return
        self._palette_stamp = stamp
        if theme != self._theme:
            self._set_theme(theme)

    def _cycle_theme(self) -> None:
        self._theme_index = (self._theme_index + 1) % len(self._theme_names)
        name = self._theme_names[self._theme_index]
        try:
            self._set_theme(self._theme_wrapper.load(name, self._theme_accent))
        except (ConfigError, ValueError) as exc:
            self._log.warning("invalid theme", error=str(exc))

    def _reload(self) -> None:
        if self._reload_config is None:
            return
        try:
            settings = self._reload_config()
            theme = self._theme_wrapper.load(settings.theme.name, settings.theme.accent)
        except (ConfigError, ValueError) as exc:
            self._log.error("config reload failed", error=str(exc))
            return
        self._ui = Interface(settings.app.ui_language)
        self._theme_favorites = settings.theme.favorites
        self._theme_accent = settings.theme.accent
        self._speed = settings.app.animation_speed
        self._default_delay = settings.app.lyric_delay_ms
        self._delay = self._timing.get(self._track, self._default_delay)
        before = self._policy.current
        self._policy.reload(settings)
        self._apply_language(
            settings.language,
            refresh=before.lyric_sources != self._policy.current.lyric_sources
            and self._lyrics is None,
        )
        self._apply_visuals(settings.visuals)
        self._scale = settings.app.lyric_scale
        self._karaoke = settings.app.karaoke
        self._theme_names = self._theme_wrapper.names()
        self._theme_index = self._theme_names.index(settings.theme.name)
        self._set_theme(theme)

    def _set_theme(self, theme: Theme) -> None:
        self._theme = theme
        self._anim_factory.set_config(theme.anim)
        self._update_display()
        self._bus.publish(EventType.THEME_CHANGED, theme)

    # -- terminal lifecycle ----------------------------------------------------------

    def _enter_terminal(self) -> None:
        self._screen.enter(mouse=self._uses_widget())
        try:
            fd = sys.stdin.fileno()
            self._saved_attrs = termios.tcgetattr(fd)
            tty.setcbreak(fd)
        except (termios.error, OSError, AttributeError):
            self._saved_attrs = None

    def _exit_terminal(self) -> None:
        if self._saved_attrs is not None:
            try:
                termios.tcsetattr(sys.stdin.fileno(), termios.TCSADRAIN, self._saved_attrs)
            except (termios.error, OSError, AttributeError):
                pass
        self._screen.exit()


def _fmt_ms(ms: int) -> str:
    total = max(0, int(ms)) // 1000
    return f"{total // 60:02d}:{total % 60:02d}"


def easing_from(theme: Theme) -> Easing:
    return Easing.from_string(theme.anim.easing)
