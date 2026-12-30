"""Offline tests for per-song timing, alternate picks and timed rendering."""

import threading
from dataclasses import replace
from pathlib import Path

import pytest

from config.loader import ConfigLoader
from lyrics.lrc import decode
from lyrics.matches import MatchRequest
from lyrics.model import LyricLine
from lyrics.timing import SongTiming, countdown
from providers.base import SearchResult
from renderer.frame import Frame, Style, slide_offset
from renderer.matches import MatchMenu
from renderer.typography import render_label, supported, wrap_active
from services.lyrics import LyricsService
from tests.test_language_picker import _send
from tests.test_lyrics_wrapper import _build, _stub_provider
from tests.test_screen import _make_screen
from tests.test_services import _FakeSource, _make_poll, _make_render_service, _playback, _track
from utils.errors import ConfigError, ProviderError
from utils.events import EventType
from utils.log import LogManager


def test_song_override_reset_and_session_fallback(tmp_path: Path) -> None:
    service = _make_render_service()
    service._timing = SongTiming(tmp_path)
    service._default_delay = 200

    def change(name: str) -> int:
        service._bus.publish(EventType.TRACK_CHANGED, _track(name))
        service._drain_events()
        return service._delay

    assert change("a") == 200
    service._clock.update(False, 1234)
    service._adjust_timing("+")
    assert service._clock.position_ms() == 1234
    assert SongTiming(tmp_path).get(_track(), 0) == 300
    assert SongTiming(tmp_path).get(replace(_track(), duration_ms=10), 0) == 0
    assert change("b") == 200
    service._adjust_timing("-")
    assert change("a") == 300
    service._adjust_timing("0")
    assert change("a") == 200 and change("b") == 100
    next(tmp_path.iterdir()).write_text("bad")
    assert change("b") == 200
    temporary = SongTiming(None)
    temporary.set(_track(), -100)
    assert temporary.get(_track(), 0) == -100
    assert SongTiming(None).get(_track(), 0) == 0


def test_variable_poll_intervals_and_explicit_seek(monkeypatch: pytest.MonkeyPatch) -> None:
    source = _FakeSource()
    poll, recorder = _make_poll(source)
    now = [0.0]
    monkeypatch.setattr("services.polling.time.monotonic", lambda: now[0])
    for t, pos in [(0, 1000), (3, 4000), (3.15, 4150)]:
        now[0] = t
        poll.accept(source.track, _playback(True, pos))
    assert not recorder.events[EventType.SEEKED]
    poll.accept(source.track, _playback(True, 4200), seeked=True)
    poll.accept(source.track, _playback(False, 400))
    now[0] += 4
    poll.accept(source.track, _playback(False, 400))
    assert len(recorder.events[EventType.SEEKED]) == 2


def test_countdown_does_not_cover_late_words_or_normal_lines() -> None:
    lyrics = decode("[00:05]<00:05>One <00:14>two\n[00:20]Three\n[00:24]Four")
    assert countdown(lyrics.lines, -1, 100).endswith("5s")
    assert not countdown(lyrics.lines, 0, 17000)
    assert countdown(lyrics.lines, 0, 18000).endswith("2s")
    assert not countdown(lyrics.lines, 1, 22000)
    assert not countdown(lyrics.lines, 2, 27000)


@pytest.mark.parametrize("widget", [False, True])
def test_gap_and_seek_in_both_views(widget: bool) -> None:
    service = _make_render_service()
    service._apply_visuals(replace(service._visuals, view="auto" if widget else "lyrics"))
    lyrics = decode("[00:08]Hello\n[00:12]World")
    service._bus.publish(EventType.PLAYER_AVAILABLE)
    service._bus.publish(EventType.TRACK_CHANGED, _track())
    service._bus.publish(EventType.LYRICS_LOADED, (_track(), lyrics))
    service._bus.publish(EventType.POSITION, _playback(False, 5100))
    service._drain_events()

    def text() -> str:
        return "".join(c.char for row in service._build_frame(1).cells for c in row if c)

    assert "3s" in text()
    service._bus.publish(EventType.SEEKED, _playback(False, 12000))
    service._drain_events()
    assert "3s" not in text() and service._prev_index == 1 and service._slide_start is None


@pytest.mark.parametrize(
    ("name", "text"), [("arabic", "صباح الخير للجميع"), ("tamil", "அனைவருக்கும் காலை வணக்கம்")]
)
def test_wrapped_word_color_transition(name: str, text: str) -> None:
    if not supported(name):
        pytest.skip("missing fonts")
    text = " ".join([text] * 3)
    block = wrap_active(text, 26, (10, 21), 1, 8)
    assert block
    start, part = block.parts[1]
    end = start + len(part)
    line = LyricLine(0, text, spans=((0, start), (1000, end)))
    frame = Frame(26, 8)
    block.draw(frame, 0, 0, 26, Style(fg="#ff0000"), end, "#0000ff")
    final = render_label(frame.labels[2], (10, 21))
    frame.fade_word(line, 1020)
    assert frame.labels[0].transition is None
    assert frame.labels[2].transition and frame.labels[2].transition[0] == 0
    intermediate = render_label(frame.labels[2], (10, 21))
    assert intermediate and final and intermediate != final


def test_lyric_fades_beside_shaped_track_title() -> None:
    frame = Frame(100, 30)
    frame.label(18, "Title", Style(), 4, 38, shaped=True)
    frame.label(18, "வணக்கம்", Style(), 42, 96, shaped=True, highlight=7)
    frame.fade_word(LyricLine(0, "வணக்கம்", spans=((1000, 7),)), 1020)
    assert frame.labels[18].transition is None
    assert frame.extra_labels[0][1].transition is not None


def test_graphic_scroll_and_terminal_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    assert slide_offset(1.5, (10, 20)) == (1, 10)
    assert slide_offset(1.5, None) == (2, 0)
    screen, out = _make_screen(monkeypatch)
    monkeypatch.setattr("renderer.screen.render_label", lambda label, cell: b"png")
    frame = Frame(40, 10)
    frame.label(2, "Test", Style(), 0, 40, shaped=True)
    frame.offsets[2] = 10
    screen.repaint(frame)
    assert ",Y=10," in out.getvalue()
    frame.offsets.clear()
    screen.repaint(frame)
    assert "d=I,i=10002" in out.getvalue()


def test_pin_save_cancel_and_invalid_settings(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = _make_render_service()
    prefs = tmp_path / "preferences.yaml"
    service._preferences = prefs
    _send(service, monkeypatch, "/ta*\r")
    loader = ConfigLoader(Path("config"), None, prefs)
    assert loader.load().language.favorites == ("tamil",)
    _send(service, monkeypatch, "/")
    draft = service._menu
    assert draft and draft.picker and draft.picker.results[:2] == ("original", "tamil")
    _send(service, monkeypatch, "*")
    service._edit_menu("\x1b")
    assert loader.load().language.favorites == ("tamil",)
    _send(service, monkeypatch, "s/ta*\r\r")
    assert not loader.load().language.favorites
    prefs.write_text("language: {favorites: [no-such-preset]}")
    with pytest.raises(ConfigError):
        loader.load()


@pytest.mark.parametrize("failure", [False, True])
def test_match_worker_and_cache(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failure: bool
) -> None:
    service = _make_render_service()
    original = decode("[00:00]Original")
    wrapper = _build(tmp_path / "cache", ["lrclib"])
    _stub_provider(
        monkeypatch, "lrclib", download_error=ProviderError("offline") if failure else None
    )
    worker = LyricsService(wrapper, service._bus, LogManager(tmp_path / "logs", console=False))
    track = _track()
    service._bus.publish(EventType.TRACK_CHANGED, track)
    service._bus.publish(EventType.LYRICS_LOADED, (track, original))
    service._drain_events()
    service._clock.update(False, 4600)
    worker._queue.get_nowait()
    _send(service, monkeypatch, "m\r")
    for i in range(2):
        request = worker._queue.get_nowait()[2]
        assert request
        worker._match(request, threading.Event())
        service._drain_events()
        if i == 0:
            assert service._matches and len(service._matches.results) == 1
            _send(service, monkeypatch, "\r")
    assert service._clock.position_ms() == 4600
    if failure:
        assert service._matches and service._lyrics is original
        assert wrapper._cache.get_lyrics(track) is None
    else:
        assert (
            not service._matches and service._lyrics and service._lyrics.lines[0].text == "line one"
        )
        assert wrapper._cache.get_lyrics(track) == service._lyrics
    wrapper.close()


def test_cancelled_search_and_stale_selection(monkeypatch: pytest.MonkeyPatch) -> None:
    service = _make_render_service()
    track = _track()
    service._bus.publish(EventType.TRACK_CHANGED, track)
    service._bus.publish(EventType.LYRICS_FAILED, track)
    service._drain_events()
    _send(service, monkeypatch, "m\r")
    menu = service._matches
    assert menu and menu.pending
    request = menu.pending
    service._bus.publish(EventType.TRACK_CHANGED, _track("b"))
    service._bus.publish(EventType.MATCH_UPDATE, (request, decode("[00:00]Old")))
    service._drain_events()
    assert request.cancelled.is_set() and service._lyrics is None and not service._matches
    offline = MatchMenu(track, (), None, True)
    assert offline.handle("\r") is None


def test_cancelled_download_cannot_replace_cache(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from utils.errors import NoLyricsError

    wrapper = _build(tmp_path / "cache", ["lrclib"])
    _stub_provider(monkeypatch, "lrclib")
    track = _track()
    result = SearchResult("lrclib", "a", "Example", "Test")
    request = MatchRequest(track, result)

    def download(*args: object) -> bytes:
        request.cancelled.set()
        return b"[00:00]Late"

    monkeypatch.setattr("providers.lrclib.LRCLIBProvider.download", download)
    with pytest.raises(NoLyricsError):
        wrapper.select_match(track, result, request.cancelled.is_set)
    assert not wrapper._cache.get_lyrics(track)
    wrapper.close()
