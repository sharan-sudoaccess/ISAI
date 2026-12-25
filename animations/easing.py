"""Easing functions for smooth animation interpolation."""

from __future__ import annotations

import math
from enum import Enum


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return low if value < low else high if value > high else value


class Easing(Enum):
    """Named easing curves; each maps normalized time ``t`` to a value 0..1."""

    LINEAR = "linear"
    EASE_IN = "ease_in"
    EASE_OUT = "ease_out"
    EASE_IN_OUT = "ease_in_out"
    CUBIC = "cubic"
    SINE = "sine"
    EXPO = "expo"

    def apply(self, t: float) -> float:
        """Apply the easing curve to ``t`` clamped to [0, 1]."""
        t = _clamp(t)
        if self is Easing.LINEAR:
            return t
        if self is Easing.EASE_IN:
            return t * t
        if self is Easing.EASE_OUT:
            return t * (2.0 - t)
        if self is Easing.EASE_IN_OUT:
            return t * t * (3.0 - 2.0 * t)
        if self is Easing.CUBIC:
            return t * t * t
        if self is Easing.SINE:
            return 1.0 - math.cos(t * math.pi / 2.0)
        if self is Easing.EXPO:
            return 0.0 if t <= 0.0 else math.pow(2.0, 10.0 * (t - 1.0))
        raise ValueError(f"unhandled easing {self}")

    @classmethod
    def from_string(cls, name: str) -> Easing:
        """Resolve an easing by its string id; unknown values map to LINEAR."""
        try:
            return cls(name)
        except ValueError:
            return cls.LINEAR
