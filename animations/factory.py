"""Factory mapping animation kinds to configured Animation instances."""

from __future__ import annotations

from animations.easing import Easing
from animations.engine import Animation
from theme.model import AnimConfig

_DURATIONS = {
    "fade": "fade_ms",
    "slide": "slide_ms",
    "glow": "glow_ms",
    "pulse": "pulse_ms",
    "scale": "fade_ms",
    "zoom": "fade_ms",
    "progress": "pulse_ms",
}


class AnimationFactory:
    """Create animation instances from the active theme's AnimConfig."""

    def __init__(self, config: AnimConfig) -> None:
        self._config = config

    def set_config(self, config: AnimConfig) -> None:
        """Swap the animation config (theme change)."""
        self._config = config

    def create(self, kind: str) -> Animation:
        """Build a one-shot animation for ``kind`` using theme timings."""
        field_name = _DURATIONS.get(kind, "fade_ms")
        duration = int(getattr(self._config, field_name) / max(0.1, self._config.speed))
        return Animation(
            kind=kind, duration_ms=duration, easing=Easing.from_string(self._config.easing)
        )

    def pulse(self) -> Animation:
        """Repeating pulse for the active-line glow."""
        period = int(self._config.pulse_ms / max(0.1, self._config.speed))
        return Animation.pulse(period, easing=Easing.from_string(self._config.easing))
