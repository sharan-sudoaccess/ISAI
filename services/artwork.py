"""ArtworkService (T2b): downloads and processes album art on its own thread.

Prepares a cover, a tinted backdrop and optional motion frames.
Ready PNGs are published on
``ARTWORK_READY``; the render loop turns them into placements using the
current screen size.
"""

from __future__ import annotations

import queue
import threading
from dataclasses import dataclass

from PIL import Image

from lyrics.model import Track
from theme.ambience import COVER_SIZE, SIZE, ambient_loop, color_field, dissolve
from theme.colors import blend, rgb
from theme.cover import cover_accent
from theme.model import Theme
from utils.events import Event, EventBus, EventType
from utils.log import LogManager
from wrappers.image import ImageWrapper
from wrappers.theme import ThemeWrapper

_BOX_PX = 320
_BG_WIDTH_PX = 480
_BG_HEIGHT_PX = 270


@dataclass(frozen=True, slots=True)
class Artwork:
    track_id: str
    cover: bytes
    backdrop: bytes
    accent: str | None = None
    loop: tuple[bytes, ...] = ()
    previous_id: str | None = None
    transition: tuple[tuple[bytes, bytes], ...] = ()


@dataclass(frozen=True, slots=True)
class _Scene:
    url: str
    theme: Theme
    motion: str
    cover: Image.Image
    background: Image.Image
    loop: tuple[bytes, ...]
    backdrop: bytes


class ArtworkService:
    """Fetch and process album artwork, then publish ready PNGs."""

    def __init__(
        self,
        image: ImageWrapper,
        theme_wrapper: ThemeWrapper,
        bus: EventBus,
        log: LogManager,
        theme: Theme,
        enabled: bool = True,
        blur_radius: float = 40.0,
        gradient: bool = True,
        size: int = _BOX_PX,
        adaptive: bool = False,
        transparency: float = 0.25,
        motion: str = "cinematic",
    ) -> None:
        self._image = image
        self._cached: tuple[str, Image.Image, bytes, str | None] | None = None
        self._theme_wrapper = theme_wrapper
        self._bus = bus
        self._log = log.child("artwork")
        self._enabled = enabled
        self._theme = theme
        self._blur_radius = blur_radius
        self._gradient = gradient
        self._size = size
        self._adaptive = adaptive
        self._transparency = transparency
        self._motion = motion
        self._previous: tuple[str, _Scene] | None = None
        self._queue: queue.Queue[Track] = queue.Queue()
        self._last_track: Track | None = None
        self._lock = threading.RLock()
        bus.subscribe(EventType.TRACK_CHANGED, self._on_track_changed)
        bus.subscribe(EventType.METADATA_UPDATED, self._on_metadata_updated)
        bus.subscribe(EventType.MOTION_CHANGED, self._on_motion_changed)
        bus.subscribe(EventType.THEME_CHANGED, self._on_theme_changed)

    def set_theme(self, theme: Theme) -> None:
        """Update the theme used for the backdrop tint."""
        with self._lock:
            self._theme = theme

    def run(self, stop: threading.Event) -> None:
        """Process queued tracks until ``stop`` is set."""
        while not stop.is_set():
            try:
                track = self._queue.get(timeout=0.25)
                while True:
                    try:
                        track = self._queue.get_nowait()
                    except queue.Empty:
                        break
            except queue.Empty:
                continue
            self._process(track)

    def _on_track_changed(self, event: Event) -> None:
        track: Track = event.payload
        with self._lock:
            self._last_track = track if self._enabled else None
        if not self._enabled or not track.art_url:
            self._publish_none(track)
            return
        self._queue.put(track)

    def _on_metadata_updated(self, event: Event) -> None:
        with self._lock:
            previous = self._last_track
        if previous and previous.art_url != event.payload.art_url:
            self._on_track_changed(event)

    def _on_motion_changed(self, event: Event) -> None:
        with self._lock:
            self._motion = event.payload
            track = self._last_track
        if track and track.art_url:
            self._queue.put(track)

    def _on_theme_changed(self, event: Event) -> None:
        self.set_theme(event.payload)
        # Rebuild the backdrop using the cached artwork, if any.
        with self._lock:
            track = self._last_track
        if track is not None and track.art_url:
            self._queue.put(track)

    def _process(self, track: Track) -> None:
        if not track.art_url:
            self._publish_none(track)
            return
        with self._lock:
            theme = self._theme
            motion = self._motion
        try:
            image: Image.Image | None
            if self._cached and self._cached[0] == track.art_url:
                _, image, box_png, accent = self._cached
            else:
                image = self._image.fetch(track.art_url)
                if image is None:
                    self._publish_none(track)
                    return
                box = self._image.resize(image, self._size)
                box_png = self._image.encode_png(box)
                accent = cover_accent(box) if self._adaptive else None
                self._cached = (track.art_url, image, box_png, accent)

            if theme.fixed_colors:
                accent = None
            old = self._previous[1] if self._previous else None
            if old and (old.url, old.theme, old.motion) == (track.art_url, theme, motion):
                scene = old
            else:
                scene = self._prepare(track.art_url, image, theme, motion, accent)
            transition: tuple[tuple[bytes, bytes], ...] = ()
            previous_id = None
            if self._previous and motion != "off":
                old_id, old = self._previous
                if old_id != track.track_id and old.url != track.art_url:
                    previous_id = old_id
                    transition = dissolve(
                        old.cover,
                        scene.cover,
                        old.background,
                        scene.background,
                        self._image.encode_png,
                    )
            with self._lock:
                if self._last_track != track or self._theme != theme or motion != self._motion:
                    return
                self._previous = (track.track_id, scene)
            result = Artwork(
                track.track_id, box_png, scene.backdrop, accent, scene.loop, previous_id, transition
            )
            self._bus.publish(EventType.ARTWORK_READY, result)
        except Exception as exc:
            self._log.exception("artwork processing failed", exc)
            self._publish_none(track)

    def _prepare(
        self, url: str, image: Image.Image, theme: Theme, motion: str, accent: str | None
    ) -> _Scene:
        thumb = self._image.resize(image, COVER_SIZE[0])
        if theme.fixed_colors:
            return _Scene(
                url,
                theme,
                motion,
                thumb,
                Image.new("RGB", SIZE, rgb(theme.palette.background)),
                (),
                b"",
            )
        background = self._image.resize(image, _BG_WIDTH_PX)
        blurred = self._image.blur(background, self._blur_radius / 2 if theme.blur else 0.0)
        # Keep the lyric area dark, even with bright covers or light palettes.
        base = blend(theme.palette.background, "#070811", 0.72)
        top = blend(base, accent or theme.palette.accent, 0.20) if self._gradient else base
        colors = [rgb(top), rgb(base), rgb(base)]
        blurred = self._image.gradient_overlay(blurred, colors, alpha=1 - self._transparency)
        backdrop = blurred.resize((_BG_WIDTH_PX, _BG_HEIGHT_PX))
        loop: tuple[bytes, ...] = ()
        small = backdrop.resize(SIZE)
        if self._gradient:
            color = accent or theme.palette.accent
            loop = ambient_loop(small, color, base, self._image.encode_png, motion == "cinematic")
            small = color_field(small, color, base, 0)
        bg_png = loop[0] if loop else self._image.encode_png(backdrop)
        return _Scene(url, theme, motion, thumb, small, loop, bg_png)

    def _publish_none(self, track: Track) -> None:
        with self._lock:
            if self._last_track is not None and self._last_track != track:
                return
        self._bus.publish(EventType.ARTWORK_READY, None)
