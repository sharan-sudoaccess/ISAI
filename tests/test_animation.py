"""Tests for the animation engine and easing curves."""

from animations.easing import Easing
from animations.engine import Animation, AnimationEngine


def test_linear_endpoints() -> None:
    assert Easing.LINEAR.apply(0) == 0
    assert Easing.LINEAR.apply(1) == 1
    assert Easing.LINEAR.apply(0.5) == 0.5


def test_ease_in_out_midpoint() -> None:
    assert Easing.EASE_IN_OUT.apply(0.5) == 0.5
    assert Easing.EASE_IN_OUT.apply(0.0) == 0.0
    assert Easing.EASE_IN_OUT.apply(1.0) == 1.0


def test_sample_interpolates() -> None:
    engine = AnimationEngine()
    anim_id = engine.play(Animation("fade", 1000, Easing.LINEAR, 0.0, 1.0), now_ms=0)
    assert engine.sample(anim_id, 0) == 0.0
    assert engine.sample(anim_id, 500) == 0.5
    assert engine.sample(anim_id, 1000) == 1.0
    assert engine.sample(anim_id, 5000) == 1.0


def test_tick_prunes_finished() -> None:
    engine = AnimationEngine()
    anim_id = engine.play(Animation("fade", 100, Easing.LINEAR), now_ms=0)
    assert engine.active_count() == 1
    engine.tick(50)
    assert engine.active_count() == 1
    engine.tick(101)
    assert engine.active_count() == 0
    assert engine.sample(anim_id, 101) == 0.0


def test_stop() -> None:
    engine = AnimationEngine()
    anim_id = engine.play(Animation("fade", 1000, Easing.LINEAR), now_ms=0)
    engine.stop(anim_id)
    assert engine.active_count() == 0


def test_from_string_fallback() -> None:
    assert Easing.from_string("cubic") is Easing.CUBIC
    assert Easing.from_string("nope") is Easing.LINEAR
