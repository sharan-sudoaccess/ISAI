"""Tests for the ArtworkService."""

import threading
from pathlib import Path

from lyrics.model import Track
from services.artwork import ArtworkService
from theme.factory import ThemeFactory
from theme.model import Theme
from utils.events import EventBus, EventType
from utils.log import LogManager


def _log() -> LogManager:
    return LogManager(Path("/tmp/ma_test_logs"), console=False)


class _FakeImage:
    """Stub ImageWrapper returning canned values."""

    def __init__(self) -> None:
        self.calls: list[str] = []

    def fetch(self, url: str, timeout: float = 5.0) -> str:  # noqa: ANN001
        self.calls.append("fetch")
        return "img"

    def resize(self, image: object, size: int) -> object:
        from PIL import Image

        return Image.new("RGB", (size, size))

    def blur(self, image: object, radius: float) -> object:  # noqa: ANN001
        self.calls.append(f"blur:{radius}")

        return image

    def gradient_overlay(
        self,
        image: object,
        colors: list[tuple[int, int, int]],
        alpha: float = 0.35,
    ) -> object:
        return image

    def encode_png(self, image: object) -> bytes:  # noqa: ANN001
        return b"PNG"


def _theme() -> Theme:
    return ThemeFactory().create("spotify")


def test_artwork_ready_published(tmp_path: Path) -> None:
    bus = EventBus()
    results = []
    bus.subscribe(EventType.ARTWORK_READY, lambda event: results.append(event.payload))
    service = ArtworkService(
        _FakeImage(),  # type: ignore[arg-type]
        theme_wrapper=None,  # type: ignore[arg-type]
        bus=bus,
        log=_log(),
        theme=_theme(),
        enabled=True,
        blur_radius=12.0,
        gradient=True,
    )

    track = _make_track("https://art.example/a.jpg")
    bus.publish(EventType.TRACK_CHANGED, track)
    stop = threading.Event()
    thread = threading.Thread(target=service.run, args=(stop,), daemon=True)
    thread.start()

    deadline = 2.0
    start = _now()
    while not results and _now() - start < deadline:
        __import__("time").sleep(0.05)
    stop.set()
    thread.join(timeout=1)
    assert results, "ARTWORK_READY was never published"
    result = results[0]
    assert result.track_id == "artist-song"
    assert result.cover == b"PNG"
    assert result.backdrop == b"PNG"


def test_disabled_publishes_none(tmp_path: Path) -> None:
    bus = EventBus()
    results = []
    bus.subscribe(EventType.ARTWORK_READY, lambda event: results.append(event.payload))
    service = ArtworkService(
        _FakeImage(),  # type: ignore[arg-type]
        theme_wrapper=None,  # type: ignore[arg-type]
        bus=bus,
        log=_log(),
        theme=_theme(),
        enabled=False,
    )
    bus.publish(EventType.TRACK_CHANGED, _make_track("https://art.example/a.jpg"))
    already_stopped = threading.Event()
    already_stopped.set()
    service.run(already_stopped)
    assert results and results[0] is None


def _now() -> float:
    import time

    return time.monotonic()


def _make_track(url: str) -> Track:
    return Track(track_id="artist-song", title="Song", artist="Artist", art_url=url)


def test_same_cover_on_successive_tracks() -> None:
    from dataclasses import replace

    bus = EventBus()
    service = ArtworkService(
        _FakeImage(),  # type: ignore[arg-type]
        theme_wrapper=None,  # type: ignore[arg-type]
        bus=bus,
        log=_log(),
        theme=_theme(),
    )
    first = _make_track("https://art.example/album.jpg")
    bus.publish(EventType.TRACK_CHANGED, first)
    bus.publish(EventType.TRACK_CHANGED, replace(first, track_id="next"))
    assert service._queue.get_nowait().track_id == first.track_id
    assert service._queue.get_nowait().track_id == "next"


def test_neutral_cover_preserves_theme() -> None:
    from PIL import Image

    from theme.cover import cover_accent

    for gray in (0, 80, 128, 255):
        assert cover_accent(Image.new("RGB", (20, 20), (gray, gray, gray))) is None


def test_offline_cover_palette_and_cache() -> None:
    from unittest.mock import patch

    from services import demo
    from wrappers.image import ImageWrapper

    bus = EventBus()
    images = ImageWrapper(_log())
    service = ArtworkService(images, None, bus, _log(), _theme(), adaptive=True)  # type: ignore[arg-type]
    track = _make_track(Path(demo.__file__).with_name("after-hours.png").as_uri())
    results = []
    bus.subscribe(EventType.ARTWORK_READY, lambda e: results.append(e.payload))
    with patch.object(images, "fetch", wraps=images.fetch) as fetch:
        bus.publish(EventType.TRACK_CHANGED, track)
        service._process(service._queue.get_nowait())
        bus.publish(EventType.THEME_CHANGED, ThemeFactory().create("nord"))
        service._process(service._queue.get_nowait())
        fetch.assert_called_once()
    first, second = results
    assert first.cover.startswith(b"\x89PNG")
    assert first.cover == second.cover
    assert first.accent is not None and first.accent == second.accent
    assert first.backdrop != second.backdrop
