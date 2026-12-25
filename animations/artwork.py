"""Select pre-rendered artwork frames without decoding images on the UI thread."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from services.artwork import Artwork


class ArtworkMotion:
    def __init__(self) -> None:
        self.current: Artwork | None = None
        self.outgoing: Artwork | None = None
        self.pending_since: float | None = None
        self.last_frame: float | None = None
        self.elapsed = 0.0
        self.fade = 0.0

    def change(self, has_art: bool, now: float) -> None:
        self.outgoing = self.current if has_art else None
        self.pending_since = now if self.outgoing else None
        self.current = None
        self.last_frame = None
        self.elapsed = 0.0
        self.fade = 0.0

    def ready(self, artwork: Artwork | None, now: float) -> None:
        self.current = artwork
        if (
            not artwork
            or not artwork.transition
            or not self.outgoing
            or (
                self.outgoing.track_id != artwork.previous_id
                or self.pending_since is None
                or now - self.pending_since > 850
            )
        ):
            self.outgoing = None
        self.pending_since = None
        self.last_frame = now
        self.fade = 0.0

    def sample(
        self, now: float, playing: bool, mode: str, speed: float
    ) -> tuple[bytes, bytes] | None:
        current = self.current
        if not current:
            if (
                mode != "off"
                and self.outgoing
                and self.pending_since is not None
                and now - self.pending_since <= 850
            ):
                return self.outgoing.cover, self.outgoing.backdrop
            self.outgoing = None
            return None
        dt = max(0, now - self.last_frame) if self.last_frame is not None else 0
        self.last_frame = now
        if self.outgoing and mode != "off":
            self.fade += dt * speed
            duration = 600 if mode == "cinematic" else 320
            index = int(len(current.transition) * self.fade / duration)
            if index < len(current.transition):
                return current.transition[index]
        self.outgoing = None
        if playing and mode == "cinematic":
            self.elapsed += dt * speed
        if mode == "cinematic" and current.loop:
            n = int(self.elapsed * len(current.loop) / 12000) % len(current.loop)
            return current.cover, current.loop[n]
        return current.cover, current.backdrop
