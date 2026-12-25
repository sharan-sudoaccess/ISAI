"""Music Aesthetic - animations package."""

from animations.easing import Easing
from animations.engine import Animation, AnimationEngine
from animations.factory import AnimationFactory

__all__ = ["Animation", "AnimationEngine", "AnimationFactory", "Easing"]
