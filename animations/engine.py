"""Animation engine with interpolation and easing.

The engine tracks active animations keyed by id. Each frame the Animation
Service samples active animations with the current wall-clock and interpolates
between ``start`` and ``end`` using the configured easing curve. Finished
animations are pruned automatically.
"""

from __future__ import annotations

from dataclasses import dataclass
from threading import RLock

from animations.easing import Easing


@dataclass(frozen=True, slots=True)
class Animation:
    """An animatable value transition."""

    kind: str
    duration_ms: int
    easing: Easing = Easing.EASE_IN_OUT
    start: float = 0.0
    end: float = 1.0

    @classmethod
    def pulse(cls, period_ms: int, easing: Easing = Easing.LINEAR) -> Animation:
        """A repeating 0..1..0 pulse (used for the active-line glow)."""
        return cls(kind="pulse", duration_ms=period_ms, easing=easing, start=0.0, end=1.0)


class AnimationEngine:
    """Track and sample concurrently running animations."""

    def __init__(self) -> None:
        self._lock = RLock()
        self._animations: dict[int, tuple[Animation, float]] = {}
        self._next_id: int = 0

    def play(self, animation: Animation, now_ms: float) -> int:
        """Start ``animation`` and return its id."""
        with self._lock:
            self._next_id += 1
            self._animations[self._next_id] = (animation, now_ms)
            return self._next_id

    def stop(self, animation_id: int) -> None:
        """Remove an animation by id."""
        with self._lock:
            self._animations.pop(animation_id, None)

    def sample(self, animation_id: int, now_ms: float, default: float = 0.0) -> float:
        """Return the interpolated value of an animation at ``now_ms``.

        A finished animation returns ``end`` and is left for ``tick`` to prune.
        """
        with self._lock:
            entry = self._animations.get(animation_id)
        if entry is None:
            return default
        animation, start_ms = entry
        return self._interpolate(animation, now_ms - start_ms)

    def tick(self, now_ms: float) -> None:
        """Remove animations that have completed by ``now_ms``."""
        with self._lock:
            finished = [
                anim_id
                for anim_id, (animation, start_ms) in self._animations.items()
                if now_ms - start_ms >= animation.duration_ms
            ]
            for anim_id in finished:
                self._animations.pop(anim_id, None)

    def active_count(self) -> int:
        """Number of running animations."""
        with self._lock:
            return len(self._animations)

    def _interpolate(self, animation: Animation, elapsed_ms: float) -> float:
        if animation.duration_ms <= 0:
            return animation.end
        progress = min(1.0, max(0.0, elapsed_ms / animation.duration_ms))
        eased = animation.easing.apply(progress)
        return animation.start + (animation.end - animation.start) * eased
