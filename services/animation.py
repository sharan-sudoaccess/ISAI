"""AnimationService (T3): ticks the animation engine at the target frame rate.

The render loop samples the shared, thread-safe AnimationEngine; this service
advances and prunes it on its own thread so animation timing never depends on
render throughput.
"""

from __future__ import annotations

import threading
import time

from animations.engine import AnimationEngine
from utils.log import LogManager
from utils.timing import FramePacer


class AnimationService:
    """Advance the shared animation engine on a dedicated thread."""

    def __init__(self, engine: AnimationEngine, log: LogManager, fps: int = 60) -> None:
        self._engine = engine
        self._log = log.child("anim")
        self._fps = fps

    def run(self, stop: threading.Event) -> None:
        """Tick the engine until ``stop`` is set."""
        pacer = FramePacer(self._fps)
        while not stop.is_set():
            if not self._engine.active_count():
                stop.wait(0.1)
                continue
            now_ms = time.perf_counter() * 1000.0
            self._engine.tick(now_ms)
            pacer.tick()
