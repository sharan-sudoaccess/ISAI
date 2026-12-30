"""Regression checks for the Tamil preview, word timing and settings."""

import json
import threading
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image

from config.loader import ConfigLoader
from lyrics.local import load_local, track_path
from lyrics.lrc import decode, encode
from lyrics.model import Lyrics, Track
from lyrics.pipeline import LyricsPipeline
from main import main
from renderer.frame import Frame, Style
from renderer.input import InputDecoder
from renderer.tamil import font_path, render_label
from tests.test_lyrics_wrapper import TRACK, _build
from tests.test_screen import _make_screen
from tests.test_services import _make_render_service, _track
from utils.events import EventType


def test_enhanced_repeats_and_cache() -> None:
    text = "[00:01][00:06]<00:01.50>தமிழ் <00:02>எழுத்துகள்<00:03>\n[offset:100]"
    lyrics = LyricsPipeline().run(text.encode(), "local")
    first, second = lyrics.lines
    assert first.text == "தமிழ் எழுத்துகள்"
    assert first.highlighted(1599) == 0
    assert first.highlighted(1600) == len("தமிழ் ")
    assert second.highlighted(7099) == len("தமிழ் ")
    assert second.highlighted(7100) == len(second.text)
    assert decode(encode(lyrics)).lines == lyrics.lines
    assert Lyrics.from_dict(json.loads(json.dumps(lyrics.to_dict()))) == lyrics
    assert (
        Lyrics.from_dict({"lines": [{"time_ms": 0, "text": "hello"}]}).lines[0].highlighted(1)
        is None
    )


def test_cluster_is_not_split_by_bad_marker() -> None:
    line = decode("[00:00]<00:00>க<00:01>ொ<00:02>டி").lines[0]
    assert line.text[: line.highlighted(0)] == "கொ"


def test_local_precedes_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    wrapper = _build(tmp_path / "cache", [])
    wrapper._cache.put_lyrics(TRACK, decode("[00:01]old"))
    path = track_path(TRACK)
    path.parent.mkdir(parents=True)
    path.write_text("[00:00]தமிழ்")
    path.with_suffix(".romanized.lrc").write_text("[00:01]Tamizh")
    path.with_suffix(".translation.lrc").write_text("invalid")
    lyrics = wrapper.fetch_lyrics(TRACK)
    assert lyrics.lines[0].text == "தமிழ்"
    assert lyrics.variants[0].lines[0].time_ms == 1000
    assert len(lyrics.variants) == 1
    assert track_path(Track("id", "../a", "a/b")).parent == path.parent
    assert main(["--lrc", str(tmp_path / "missing")]) == 1


def _label() -> Frame:
    frame = Frame(40, 10)
    frame.fill(Style())
    frame.label(
        3, "கொடி • Tamil", Style(fg="#ff0000"), 1, 39, highlight=4, pending="#00ff00", rows=2
    )
    return frame


def test_shaped_label_bounds() -> None:
    if not font_path():
        pytest.skip("optional Tamil fonts and RAQM required")
    for size in [(6, 12), (10, 21), (14, 28)]:
        png = render_label(_label().labels[3], size)
        assert png
        with Image.open(BytesIO(png)) as strip:
            assert strip.size == (38 * size[0], 2 * size[1])
            bounds = strip.getbbox()
            assert bounds and bounds[0] > 0 and bounds[2] < strip.width
            assert strip.getchannel("R").getbbox() is not None
            assert strip.getchannel("G").getbbox() is not None


def test_graphic_cleanup_and_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    screen, out = _make_screen(monkeypatch)
    monkeypatch.setattr("renderer.screen.render_label", lambda *args: b"png")
    screen.repaint(_label())
    screen.repaint(_label())
    assert out.getvalue().count("a=T") == 1 and "கொடி" not in out.getvalue()
    monkeypatch.setattr("renderer.screen.render_label", lambda *args: None)
    screen.repaint(_label())
    assert "d=I,i=10003" in out.getvalue() and "கொடி" in out.getvalue()


def test_settings_cancel_save_and_load(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    service = _make_render_service()
    service._preferences = tmp_path / "preferences.yaml"

    def send(keys: str) -> None:
        monkeypatch.setattr(service, "_read_keys", lambda: keys)
        service._handle_input(threading.Event())

    send("sjjlq")
    assert service._scale == 1 and not service._preferences.exists()
    send("sjjljljl\r")
    settings = ConfigLoader(Path("config"), None, service._preferences).load()
    assert settings.app.tamil_scale == 1.1 and not settings.app.karaoke
    assert settings.app.lyric_delay_ms == 100
    assert InputDecoder().feed("\x1b[C", 0, arrows=True) == ["right"]


def test_offset_leaves_player_clock_alone(monkeypatch: pytest.MonkeyPatch) -> None:
    service = _make_render_service()
    track = _track()
    service._bus.publish(EventType.PLAYER_AVAILABLE)
    service._bus.publish(EventType.TRACK_CHANGED, track)
    lyrics = load_local(Path("services/tamil.lrc"))
    service._bus.publish(EventType.LYRICS_LOADED, (track, lyrics))
    service._drain_events()
    service._clock.update(False, 4000)
    service._build_frame(0)
    assert service._prev_index == 1
    monkeypatch.setattr(service, "_read_keys", lambda: "+l")
    service._handle_input(threading.Event())
    service._build_frame(10)
    assert service._lyrics == lyrics.variants[0]
    assert service._prev_index == 0 and service._clock.position_ms() == 4000


def test_wrapping_preserves_offsets_and_spacing() -> None:
    from renderer.tamil import wrap_active

    text = "தமிழ்   எழுத்துகள்  with  English  words   தமிழ்"
    block = wrap_active(text, 16, None, 1, 6)
    assert block and 2 <= len(block.parts) <= 3
    frame = Frame(16, 6)
    boundary = text.index("English") + len("English")
    block.draw(frame, 0, 0, 16, Style(fg="#00ff00", bold=True), boundary, "#ffffff")
    for i, (start, part) in enumerate(block.parts):
        assert part == text[start : start + len(part)]
        label = frame.labels[2 * i]
        assert label.highlight == min(len(part), max(0, boundary - start))
    assert " ".join(part for _, part in block.parts).split() == text.split()
    assert wrap_active(text, 200, None, 1, 6) is None
    assert wrap_active(text, 16, None, 1, 3) is None
    assert wrap_active("குறுஞ்செய்தி", 3, None, 1, 6) is None
    assert wrap_active("English only", 5, None, 1, 6) is None


@pytest.mark.parametrize(
    "size", [(25, 8), (28, 12), (28, 14), (36, 15), (43, 24), (62, 28), (100, 30)]
)
def test_wrapped_widget_reserves_space(size: tuple[int, int]) -> None:
    from renderer.widget import widget_frame
    from theme.factory import ThemeFactory

    width, height = size
    text = " ".join(["தமிழ் எழுத்துகள் அழகாகத் தெரிகின்றன"] * 4)
    frame = widget_frame(
        width,
        height,
        ThemeFactory().default(),
        "Title",
        "Artist",
        ["முன்பு", text, "பிறகு"],
        1,
        True,
        12000,
        30000,
        "",
        b"cover",
        None,
        highlight=6,
        cell=(10, 21),
        slide=0.2,
    )
    labels = sorted([*frame.labels.items(), *frame.extra_labels], key=lambda pair: pair[0])
    focus = [(y, label) for y, label in labels if label.highlight is not None]
    assert 2 <= len(focus) <= 3
    assert " ".join(label.text for y, label in focus) == text
    assert focus[0][1].highlight == 6 and focus[-1][1].highlight == 0
    occupied: set[tuple[int, int]] = set()
    for y, label in labels:
        cells = {
            (col, row)
            for row in range(y, y + label.rows)
            for col in range(label.left, label.left + label.width)
        }
        assert occupied.isdisjoint(cells)
        occupied.update(cells)
        assert y + label.rows <= (height - 4 if height >= 14 else height)
        box = frame.artwork_placement
        if box and y < box.y + box.height_cells:
            assert label.left >= box.x + box.width_cells


def test_wrapped_standard_view_leaves_art_and_status_clear() -> None:
    from lyrics.model import LyricLine
    from renderer.frame import ImagePlacement

    service = _make_render_service()
    service._renderer._layout.resize(38, 18)
    current = LyricLine(3000, "தமிழ் எழுத்துகள் அழகாகத் தெரிகின்றன " * 4)
    box = ImagePlacement(b"cover", 32, 1, 5, 3)
    frame = service._renderer.render(
        current, (), (), 0.5, {}, box, status_line="நேரம்", highlight=6, cell=(10, 21)
    )
    focus = [(y, label) for y, label in frame.labels.items() if label.bold]
    assert len(focus) >= 2
    assert all(y >= 4 and y + label.rows <= 15 for y, label in focus)
    assert frame.labels[15].text == "நேரம்"


def test_tamil_wrap_uses_terminal_pixel_metrics() -> None:
    from renderer.tamil import wrap_active

    if not font_path():
        pytest.skip("optional Tamil fonts and RAQM required")
    text = load_local(Path("services/tamil.lrc")).lines[4].text
    medium = wrap_active(text, 58, (10, 21), 1.0, 10)
    narrow = wrap_active(text, 38, (10, 21), 1.0, 10)
    assert medium and narrow
    assert 2 <= len(medium.parts) <= len(narrow.parts) <= 3
    assert wrap_active(text, 58, (25, 15), 1.0, 10) is None
