"""Offline checks for visual settings, layouts, motion and terminal rendering."""

from dataclasses import replace
from pathlib import Path

import pytest
from PIL import Image

from animations.artwork import ArtworkMotion
from config.loader import ConfigLoader
from config.settings import VISUAL_OPTIONS, VisualConfig
from main import _parse_args, _with_visuals
from renderer.frame import Frame, ImagePlacement, Style
from renderer.spectrum import draw_spectrum
from renderer.widget import widget_frame
from services.artwork import Artwork, ArtworkService
from tests.test_artwork import _log, _make_track, _theme
from tests.test_language_picker import _send
from tests.test_screen import _frame, _make_screen
from tests.test_services import _make_render_service
from utils.errors import ConfigError
from utils.events import EventBus, EventType
from wrappers.image import ImageWrapper


def test_visual_options_and_cli(tmp_path: Path) -> None:
    prefs = tmp_path / "config.yaml"
    prefs.write_text("visuals: {motion: off, spectrum: dots}\n")
    loader = ConfigLoader(Path("config"), None, prefs)
    settings = loader.load()
    assert settings.visuals == VisualConfig("auto", "dots", "off")
    args = _parse_args(["--view", "minimal", "--spectrum-style", "wave"])
    assert _with_visuals(settings, args).visuals == VisualConfig("minimal", "wave", "off")
    for field in VISUAL_OPTIONS:
        prefs.write_text(f"visuals: {{{field}: bad}}\n")
        with pytest.raises(ConfigError, match=f"visuals.{field}"):
            loader.load()


def test_visual_settings_preview_cancel_save_and_shortcuts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    service = _make_render_service()
    prefs = tmp_path / "prefs.yaml"
    service._preferences = prefs
    _send(service, monkeypatch, "s\t\tljh")
    draft = service._build_frame(0)
    assert any(c and c.char in "⣀⠤⠒⠉" for row in draft.cells for c in row)
    _send(service, monkeypatch, "q")
    assert service._menu is None
    assert service._visuals == VisualConfig() and not prefs.exists()
    _send(service, monkeypatch, "s\t\tljljl\r")
    expected = VisualConfig("fullscreen", "mirror", "subtle")
    assert service._visuals == expected and service._uses_widget()
    _send(service, monkeypatch, "fb")
    assert service._visuals == VisualConfig("minimal", "dots", "subtle")
    assert ConfigLoader(Path("config"), None, prefs).load().visuals == expected


@pytest.mark.parametrize("view", VISUAL_OPTIONS["view"])
@pytest.mark.parametrize("width,height", [(22, 8), (32, 14), (56, 23), (86, 22), (130, 36)])
def test_tamil_views(view: str, width: int, height: int) -> None:
    active = "தமிழ் எழுத்துகள்"
    frame = widget_frame(
        width,
        height,
        _theme(),
        "Title",
        "Artist",
        ["Previous", active, "Next"],
        1,
        True,
        8000,
        20000,
        "",
        b"cover",
        None,
        levels=(65,) * 32,
        cell=(10, 21),
        visuals=VisualConfig(view=view),
    )
    captions = " ".join(frame.labels[y].text for y in sorted(frame.labels))
    assert active in captions
    assert all(
        0 <= y <= height - label.rows and 0 <= label.left <= width - label.width
        for y, label in frame.labels.items()
    )
    if view == "minimal":
        assert frame.artwork_placement is None
        assert all(label.text not in ("Previous", "Next") for label in frame.labels.values())
    if width >= 28:
        assert "seek:19999" in frame.clicks.values()
    if width >= 86 and view == "fullscreen":
        assert frame.artwork_placement and frame.artwork_placement.height_cells >= 10


@pytest.mark.parametrize("width", [15, 32])
def test_spectrum_styles(width: int) -> None:
    styles = {}
    for mode in VISUAL_OPTIONS["spectrum"]:
        frame = Frame(width, 2)
        draw_spectrum(frame, tuple(range(3, 99, 3)), 0, 0, width, 2, "#ff0000", None, mode=mode)
        styles[mode] = tuple("".join(c.char if c else " " for c in row) for row in frame.cells)
    assert len(set(styles.values())) == 4
    assert all(row == row[::-1] for row in styles["mirror"])


def test_artwork_cache_motion_and_transition(monkeypatch: pytest.MonkeyPatch) -> None:
    bus = EventBus()
    images = ImageWrapper(_log())
    monkeypatch.setattr(images, "fetch", lambda url: Image.new("RGB", (40, 40), url))
    service = ArtworkService(images, None, bus, _log(), _theme(), adaptive=True)  # type: ignore[arg-type]
    results: list[Artwork] = []
    bus.subscribe(EventType.ARTWORK_READY, lambda event: results.append(event.payload))
    track = _make_track("#fb2040")
    other = replace(track, track_id="other", art_url="#2050ff")
    for t in (track, replace(track, track_id="same"), other):
        bus.publish(EventType.TRACK_CHANGED, t)
        service._process(service._queue.get_nowait())
    first, same, second = results
    assert first.loop is same.loop and len(set(first.loop)) == 36
    assert not same.transition and first.accent != second.accent
    assert second.previous_id == "same" and len(set(second.transition)) == 12
    assert second.loop[0] == second.backdrop != first.backdrop
    bus.publish(EventType.MOTION_CHANGED, "off")
    service._process(service._queue.get_nowait())
    assert len(results[-1].loop) == 1 and not results[-1].transition
    bus.publish(EventType.TRACK_CHANGED, track)
    service._process(service._queue.get_nowait())
    assert not results[-1].transition


def test_motion_freezes_and_never_replays_stale_art() -> None:
    motion = ArtworkMotion()
    a = Artwork("a", b"a", b"1", loop=(b"1", b"2"))
    b = Artwork("b", b"b", b"3", previous_id="a", transition=((b"c", b"4"),))
    motion.ready(a, 0)
    assert motion.sample(6000, True, "cinematic", 1) == (b"a", b"2")
    assert motion.sample(14000, False, "cinematic", 1) == (b"a", b"2")
    motion.change(True, 14000)
    assert motion.sample(14100, True, "cinematic", 1) == (b"a", b"1")
    motion.ready(b, 14200)
    assert motion.sample(14500, True, "cinematic", 1) == (b"c", b"4")
    assert motion.sample(14800, True, "cinematic", 1) == (b"b", b"3")
    motion.ready(a, 15000)
    motion.change(True, 15000)
    assert motion.sample(15900, True, "cinematic", 1) is None
    motion.ready(b, 16000)
    assert motion.sample(16001, True, "cinematic", 1) == (b"b", b"3")
    motion.change(False, 16002)
    assert motion.sample(16003, True, "cinematic", 1) is None


def test_off_disables_slides_and_cover_transitions() -> None:
    service = _make_render_service()
    service._clock.update(True, 10)
    service._apply_visuals(VisualConfig(motion="off"))
    service._slide(0, 10)
    assert service._slide(1, 1000) == 1.0
    motion = ArtworkMotion()
    motion.ready(Artwork("a", b"a", b"1"), 0)
    motion.change(True, 10)
    motion.ready(Artwork("b", b"b", b"2", previous_id="a", transition=((b"c", b"3"),)), 20)
    assert motion.sample(21, True, "off", 1) == (b"b", b"2")


def test_motion_keeps_existing_labels_and_cover(monkeypatch: pytest.MonkeyPatch) -> None:
    screen, out = _make_screen(monkeypatch)
    monkeypatch.setattr("renderer.screen.render_label", lambda *args: b"label")
    cover = ImagePlacement(b"cover", 0, 0, 5, 5)
    for png in (b"one", b"two"):
        frame = _frame(ImagePlacement(png, 0, 0, 40, 10), cover)
        frame.label(6, "தமிழ்", Style(), 0, 40, rows=2, shaped=True)
        screen.repaint(frame)
    assert out.getvalue().count("a=T") == 4


def test_subtle_uses_static_background_and_shorter_fade() -> None:
    motion = ArtworkMotion()
    a = Artwork("a", b"a", b"1", loop=(b"1", b"2"))
    b = Artwork("b", b"b", b"3", previous_id="a", transition=((b"c", b"4"),))
    motion.ready(a, 0)
    assert motion.sample(7000, True, "subtle", 1) == (b"a", b"1")
    motion.change(True, 7001)
    motion.ready(b, 7002)
    assert motion.sample(7302, True, "subtle", 1) == (b"c", b"4")
    assert motion.sample(7322, True, "subtle", 1) == (b"b", b"3")


def test_superseded_artwork_never_reaches_renderer(monkeypatch: pytest.MonkeyPatch) -> None:
    bus = EventBus()
    images = ImageWrapper(_log())
    service = ArtworkService(images, None, bus, _log(), _theme(), motion="off")  # type: ignore[arg-type]
    results: list[Artwork] = []
    bus.subscribe(EventType.ARTWORK_READY, lambda event: results.append(event.payload))
    track = _make_track("first")

    def fetch(url: str) -> Image.Image:
        if url == "first":
            bus.publish(EventType.TRACK_CHANGED, replace(track, track_id="next", art_url="second"))
        return Image.new("RGB", (24, 24), "#aabbcc")

    monkeypatch.setattr(images, "fetch", fetch)
    bus.publish(EventType.TRACK_CHANGED, track)
    service._process(service._queue.get_nowait())
    assert results == []
    service._process(service._queue.get_nowait())
    assert [item.track_id for item in results] == ["next"]
