"""Tests for PollingService and RenderService event handling."""

import io
import threading
import time
from pathlib import Path
from typing import Any
from unittest.mock import Mock

from animations.engine import AnimationEngine
from animations.factory import AnimationFactory
from lyrics.model import Lyrics, PlaybackState, Track
from renderer.layout import Layout
from renderer.renderer import Renderer
from renderer.screen import Screen
from services.artwork import Artwork
from services.lyrics import LyricsService
from services.polling import PollingService
from services.render import RenderService
from theme.factory import ThemeFactory
from utils.errors import NoLyricsError
from utils.events import Event, EventBus, EventType
from utils.log import LogManager
from wrappers.base import SpotifySource
from wrappers.kitty import KittyWrapper
from wrappers.theme import ThemeWrapper


def _log() -> LogManager:
    return LogManager(Path("/tmp/ma_test_logs"), console=False)


def _track(track_id: str = "a", title: str = "Song") -> Track:
    return Track(track_id=track_id, title=title, artist="Artist", duration_ms=120_000)


def _playback(playing: bool = True, position_ms: int = 1_000) -> PlaybackState:
    return PlaybackState(playing=playing, position_ms=position_ms)


def test_lyrics_status_logs_omit_track_identity(tmp_path: Path) -> None:
    bus = EventBus()
    stop = threading.Event()
    wrapper = Mock()
    wrapper.fetch_lyrics.side_effect = NoLyricsError("private artist - private title")
    service = LyricsService(wrapper, bus, LogManager(tmp_path, console=False))
    bus.subscribe(EventType.LYRICS_FAILED, lambda event: stop.set())
    bus.publish(EventType.TRACK_CHANGED, _track("private artist - private title"))
    service.run(stop)
    log = (tmp_path / "app.log").read_text()
    assert "fetching lyrics" in log and "no lyrics available" in log
    assert "private" not in log


# -- PollingService ------------------------------------------------------------


class _FakeSource(SpotifySource):
    def __init__(self) -> None:
        self.track = _track()
        self.playback = _playback()
        self.available = True

    def get_track(self) -> Track:
        return self.track

    def get_playback(self) -> PlaybackState:
        return self.playback

    def control(self, command: str) -> None:
        pass

    def player_available(self) -> bool:
        return self.available

    def close(self) -> None:
        pass


class _Recorder:
    def __init__(self) -> None:
        self.events: dict[EventType, list[Any]] = {event_type: [] for event_type in EventType}

    def record(self, event: Event) -> None:
        self.events[event.type].append(event.payload)


def _make_poll(source: _FakeSource) -> tuple[PollingService, _Recorder]:
    bus = EventBus()
    recorder = _Recorder()
    for event_type in EventType:
        bus.subscribe(event_type, recorder.record)
    service = PollingService(source, bus, _log(), interval_ms=1)
    return service, recorder


def test_poll_publishes_new_track() -> None:
    source = _FakeSource()
    service, recorder = _make_poll(source)
    service._poll()
    changed = recorder.events[EventType.TRACK_CHANGED]
    assert len(changed) == 1
    assert changed[0].track_id == "a"
    assert len(recorder.events[EventType.PLAYBACK_STARTED]) == 1


def test_poll_publishes_pause_transition() -> None:
    source = _FakeSource()
    service, recorder = _make_poll(source)
    service._poll()
    source.playback = _playback(playing=False)
    service._poll()
    assert len(recorder.events[EventType.PLAYBACK_PAUSED]) == 1


def test_poll_publishes_unavailable() -> None:
    source = _FakeSource()
    service, recorder = _make_poll(source)
    service._poll()
    service.set_unavailable()
    assert len(recorder.events[EventType.PLAYER_UNAVAILABLE]) == 1


def test_poll_run_loop_stops() -> None:
    source = _FakeSource()
    service, recorder = _make_poll(source)
    stop = threading.Event()
    thread = threading.Thread(target=service.run, args=(stop,), daemon=True)
    thread.start()
    time.sleep(0.05)
    stop.set()
    thread.join(timeout=1)
    assert not thread.is_alive()


# -- RenderService -------------------------------------------------------------


def _make_render_service(no_artwork: bool = False) -> RenderService:
    theme = ThemeFactory().create("spotify")
    renderer = Renderer(Layout(80, 24), theme, _log())
    kitty = KittyWrapper(out=io.StringIO(), cell_px=(12, 24))
    screen = Screen(kitty, _log())
    return RenderService(
        renderer=renderer,
        screen=screen,
        layout=Layout(80, 24),
        engine=AnimationEngine(),
        anim_factory=AnimationFactory(theme.anim),
        theme_wrapper=ThemeWrapper(ThemeFactory(), Path("/tmp/ma_no_themes"), _log()),
        bus=EventBus(),
        log=_log(),
        fps=60,
        theme_name="spotify",
        no_artwork=no_artwork,
    )


def _event(type_: EventType, payload: Any = None) -> Event:
    return Event(type=type_, payload=payload, at_ms=0)


def test_render_clears_lyrics_on_track_change() -> None:
    service = _make_render_service()
    service._lyrics = Lyrics((), source_provider="lrclib")
    service._on_track_changed(_event(EventType.TRACK_CHANGED, _track("b")))
    assert service._lyrics is None


def test_render_artwork_flag_blocks_images() -> None:
    service = _make_render_service(no_artwork=True)
    service._track = _track()
    service._on_artwork_ready(_event(EventType.ARTWORK_READY, Artwork("a", b"BOX", b"BG")))
    assert service._box_png is None
    assert service._bg_png is None


def test_render_artwork_ready_sets_images() -> None:
    service = _make_render_service()
    service._track = _track()
    service._on_artwork_ready(_event(EventType.ARTWORK_READY, Artwork("a", b"BOX", b"BG")))
    assert service._box_png == b"BOX"
    assert service._bg_png == b"BG"


def test_render_stale_artwork_ignored() -> None:
    service = _make_render_service()
    service._track = _track("current")
    service._on_artwork_ready(_event(EventType.ARTWORK_READY, Artwork("stale", b"BOX", b"BG")))
    assert service._box_png is None


def test_render_cycle_theme_changes_theme() -> None:
    service = _make_render_service()
    before = service._theme.name
    service._cycle_theme()
    assert service._theme.name != before


def test_render_drains_track_and_position_in_order() -> None:
    service = _make_render_service()
    service._bus.publish(EventType.PLAYER_AVAILABLE)
    service._bus.publish(EventType.TRACK_CHANGED, _track())
    service._bus.publish(EventType.POSITION, _playback(playing=False, position_ms=850))
    service._drain_events()
    assert service._player_ok and service._track == _track()
    assert service._clock.position_ms() == 850
    service._bus.publish(EventType.PLAYER_UNAVAILABLE)
    service._bus.publish(EventType.ARTWORK_READY, Artwork("a", b"old", b"old"))
    service._drain_events()
    assert service._track is None and service._bg_png is None


def test_default_player_resizes_and_keeps_lyrics_view_available() -> None:
    from config.settings import VisualConfig
    from lyrics.model import LyricLine

    service = _make_render_service()
    track = _track()
    service._bus.publish(EventType.PLAYER_AVAILABLE)
    service._bus.publish(EventType.TRACK_CHANGED, track)
    lyrics = Lyrics((LyricLine(0, "காலை வெளிச்சம்"),), "test")
    service._bus.publish(EventType.LYRICS_LOADED, (track, lyrics))
    service._bus.publish(EventType.ARTWORK_READY, Artwork("a", b"cover", b"bg"))
    service._bus.publish(EventType.POSITION, _playback(False))
    service._drain_events()
    for width, height in ((160, 45), (86, 22), (60, 25)):
        service._layout.resize(width, height)
        frame = service._build_frame(time.perf_counter() * 1000)
        art = frame.artwork_placement
        assert art is not None
        caption = next(label for label in frame.labels.values() if label.text == "காலை வெளிச்சம்")
        if width >= 86:
            assert caption.left >= art.x + art.width_cells
        assert {"p", " ", "n", "s", "seek:0"} <= set(frame.clicks.values())
    service._apply_visuals(VisualConfig(view="lyrics"))
    assert not service._uses_widget()
    assert not service._build_frame(1).clicks


def test_widget_seek_pause_and_track_reset() -> None:
    from lyrics.model import LyricLine

    service = _make_render_service()
    track = _track()
    service._on_track_changed(_event(EventType.TRACK_CHANGED, track))
    lines = tuple(LyricLine(n * 1000, f"Line {n}") for n in range(6))
    service._on_lyrics_loaded(_event(EventType.LYRICS_LOADED, (track, Lyrics(lines, "test"))))
    service._on_artwork_ready(
        _event(EventType.ARTWORK_READY, Artwork("a", b"cover", b"bg", "#ffcc88"))
    )
    service._on_position(_event(EventType.POSITION, _playback(position_ms=500)))
    service._widget_frame()
    service._on_position(_event(EventType.POSITION, _playback(position_ms=1100)))
    service._widget_frame()
    assert service._slide_start is not None
    service._on_playback_paused(_event(EventType.PLAYBACK_PAUSED, _playback(False, 1150)))
    service._widget_frame()
    assert service._slide_start is None
    service._on_seeked(_event(EventType.SEEKED, _playback(False, 4000)))
    service._widget_frame()
    assert service._prev_index == 4 and service._slide_start is None
    service._on_track_changed(_event(EventType.TRACK_CHANGED, _track("b")))
    assert service._cover_accent is None and not service._widget_lines
