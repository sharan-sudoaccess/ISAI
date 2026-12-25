"""ImageWrapper: album-art download and manipulation via Pillow.

Handles http(s) and ``file://`` URLs. Produces square, normalized RGB images
for the renderer plus blur and gradient overlays for the backdrop effect.
"""

from __future__ import annotations

import io
import urllib.parse
from typing import Any

import requests
from PIL import Image, ImageDraw, ImageFilter

from config.access import AccessPolicy
from utils.log import LogManager
from wrappers.base import ImageSource

Color = tuple[int, int, int]


class ImageWrapper(ImageSource):
    """Adapter around Pillow + requests for album artwork."""

    def __init__(
        self,
        log: LogManager,
        max_side: int = 512,
        session: Any = None,
        *,
        policy: AccessPolicy | None = None,
    ) -> None:
        self._log = log.child("image")
        self._policy = policy
        self._max_side = max_side
        self._session = session if session is not None else requests.Session()

    def fetch(self, url: str, timeout: float = 5.0) -> Image.Image | None:
        """Download and decode an image; None on any failure."""
        if not url:
            return None
        try:
            if url.startswith("file://"):
                path = urllib.parse.unquote(urllib.parse.urlparse(url).path)
                return self._finalize(Image.open(path))
            if self._policy and not self._policy.current.covers:
                return None
            response = self._session.get(url, timeout=timeout, stream=True)
            response.raise_for_status()
            image = Image.open(io.BytesIO(response.content))
            image.load()
            return self._finalize(image)
        except Exception as exc:
            # Exception messages can repeat a signed URL or local filename.
            self._log.warning("artwork fetch failed", error=type(exc).__name__)
            return None

    def resize(self, image: Image.Image, size: int) -> Image.Image:
        """Return ``image`` as a square ``size`` x ``size`` cover crop."""
        img = image.copy()
        img.thumbnail((size, size))
        width, height = img.size
        side = min(width, height)
        left = (width - side) // 2
        top = (height - side) // 2
        img = img.crop((left, top, left + side, top + side))
        return img.resize((size, size), Image.Resampling.LANCZOS)

    def blur(self, image: Image.Image, radius: float) -> Image.Image:
        """Return a gaussian-blurred copy of ``image``."""
        return image.filter(ImageFilter.GaussianBlur(radius=max(0.1, radius)))

    def gradient_overlay(
        self,
        image: Image.Image,
        colors: list[Color],
        alpha: float = 0.35,
    ) -> Image.Image:
        """Return ``image`` composited with a top-to-bottom color gradient."""
        rgba = image.convert("RGBA")
        width, height = rgba.size
        gradient = self._vertical_gradient(width, height, colors, alpha)
        return Image.alpha_composite(rgba, gradient).convert("RGB")

    def encode_png(self, image: Image.Image) -> bytes:
        """Encode ``image`` to PNG bytes."""
        buffer = io.BytesIO()
        image.save(buffer, format="PNG", compress_level=1)
        return buffer.getvalue()

    # -- internals --------------------------------------------------------------

    def _finalize(self, image: Image.Image) -> Image.Image:
        img = image.convert("RGB")
        img.thumbnail((self._max_side, self._max_side))
        return img

    def _vertical_gradient(
        self,
        width: int,
        height: int,
        colors: list[Color],
        alpha: float,
    ) -> Image.Image:
        canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(canvas)
        count = len(colors)
        if count < 2:
            color = colors[0] + (int(alpha * 255),)
            draw.rectangle((0, 0, width, height), fill=color)
            return canvas
        for index in range(count - 1):
            start_color, end_color = colors[index], colors[index + 1]
            start_y = int((index / (count - 1)) * (height - 1))
            end_y = int(((index + 1) / (count - 1)) * (height - 1))
            span = max(1, end_y - start_y)
            for y in range(start_y, end_y + 1):
                t = (y - start_y) / span
                rgb = tuple(
                    int(a + (b - a) * t) for a, b in zip(start_color, end_color, strict=True)
                )
                draw.line([(0, y), (width - 1, y)], fill=(rgb[0], rgb[1], rgb[2], int(alpha * 255)))
        return canvas
