"""Tests for the ImageWrapper (Pillow)."""

import io
from pathlib import Path

from PIL import Image

from utils.log import LogManager
from wrappers.image import ImageWrapper


def _log() -> LogManager:
    return LogManager(Path("/tmp/ma_test_logs"), console=False)


def _solid_rgb(size: int = 200, color: tuple[int, int, int] = (10, 120, 230)) -> Image.Image:
    return Image.new("RGB", (size, size), color)


def test_resize_square_cover() -> None:
    wrapper = ImageWrapper(_log())
    image = Image.new("RGB", (400, 200), (0, 0, 0))
    resized = wrapper.resize(image, 100)
    assert resized.size == (100, 100)


def test_blur() -> None:
    wrapper = ImageWrapper(_log())
    blurred = wrapper.blur(_solid_rgb(), radius=3.0)
    assert blurred.size == (200, 200)


def test_gradient_overlay_keeps_size() -> None:
    wrapper = ImageWrapper(_log())
    result = wrapper.gradient_overlay(_solid_rgb(), [(0, 0, 0), (255, 255, 255)], alpha=0.4)
    assert result.size == (200, 200)
    assert result.mode == "RGB"


def test_encode_png_roundtrip() -> None:
    wrapper = ImageWrapper(_log())
    png = wrapper.encode_png(_solid_rgb())
    decoded = Image.open(io.BytesIO(png))
    assert decoded.size == (200, 200)
    assert decoded.format == "PNG"


def test_fetch_returns_none_on_bad_url() -> None:
    wrapper = ImageWrapper(_log(), session=_FailingSession())
    assert wrapper.fetch("http://localhost:1/nope.png") is None


def test_fetch_empty_url_returns_none() -> None:
    wrapper = ImageWrapper(_log())
    assert wrapper.fetch("") is None


def test_fetch_logs_error_types_without_artwork_locations(tmp_path: Path) -> None:
    wrapper = ImageWrapper(LogManager(tmp_path, console=False), session=_FailingSession())
    assert wrapper.fetch("https://private.example/cover?key=hidden") is None
    assert wrapper.fetch((tmp_path / "private-cover.png").as_uri()) is None
    log = (tmp_path / "app.log").read_text()
    assert "OSError" in log and "FileNotFoundError" in log
    assert "private" not in log and "hidden" not in log and str(tmp_path) not in log


class _FailingSession:
    """Requests session stub that always raises."""

    def get(self, *args: object, **kwargs: object) -> object:
        raise OSError(f"connection refused for {args[0]}")
