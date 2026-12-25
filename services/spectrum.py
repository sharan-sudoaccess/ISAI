"""Optional CAVA output monitor. Only normalized frequency levels enter the UI."""

from __future__ import annotations

import math
import os
import select
import subprocess
import tempfile
import threading
import time
from pathlib import Path

from utils.log import LogManager

BANDS = 32
_CONFIG = f"""[general]
framerate = 30
bars = {BANDS}
[input]
method = pulse
source = auto
[output]
channels = mono
method = raw
raw_target = /dev/stdout
data_format = ascii
ascii_max_range = 100
bar_delimiter = 59
frame_delimiter = 10
"""


def parse_levels(line: bytes) -> tuple[int, ...] | None:
    fields = line.strip().rstrip(b";").split(b";")
    if len(fields) != BANDS or any(not f.isdigit() or len(f) > 3 for f in fields):
        return None
    values = tuple(map(int, fields))
    return values if max(values) <= 100 else None


def preview_levels(ms: int) -> tuple[int, ...]:
    """A purely visual motion sample driven by the silent demo clock."""
    t = ms / 1000
    return tuple(
        round(8 + 85 * (1 - i / 50) * abs(math.sin(t * 2 - i * 0.24) * math.cos(t * 3 + i * 1.8)))
        for i in range(BANDS)
    )


class Spectrum:
    """Hold the latest frame only. The subprocess runs while the display is enabled."""

    def __init__(self, enabled: bool, demo: bool, log: LogManager, *, locked: bool = False) -> None:
        self._log = log.child("spectrum")
        self._demo = demo
        self._enabled = threading.Event()
        self._locked = locked
        if enabled and not locked:
            self._enabled.set()
        self._latest: tuple[float, tuple[int, ...]] = (0, ())
        self.unavailable = False

    @property
    def enabled(self) -> bool:
        return self._enabled.is_set()

    def toggle(self) -> None:
        if self._locked:
            return
        if self.enabled:
            self._enabled.clear()
        else:
            self.unavailable = False
            self._enabled.set()

    def levels(self, position_ms: int) -> tuple[int, ...]:
        if not self.enabled:
            return ()
        if self._demo:
            return preview_levels(position_ms)
        when, values = self._latest
        if values and time.monotonic() - when < 0.5:
            return values
        return (0,) * BANDS

    def run(self, stop: threading.Event) -> None:
        if self._demo:
            return
        while not stop.is_set():
            if not self._enabled.wait(0.2):
                continue
            try:
                with tempfile.TemporaryDirectory(prefix="music-aesthetic-") as folder:
                    config = Path(folder) / "spectrum.conf"
                    config.write_text(_CONFIG, encoding="ascii")
                    self._capture(config, stop)
            except (OSError, subprocess.SubprocessError) as exc:
                if not self.unavailable:
                    self._log.warning("CAVA unavailable", error=str(exc))
                self.unavailable = True
                # Back off when CAVA or the sound server is missing.
                for _ in range(50):
                    if not self.enabled or stop.wait(0.1):
                        break
            finally:
                self._latest = (0, ())

    def _capture(self, config: Path, stop: threading.Event) -> None:
        with subprocess.Popen(
            ["cava", "-p", str(config)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        ) as process:
            assert process.stdout is not None
            pending = b""
            started = time.monotonic()
            try:
                while self.enabled and not stop.is_set():
                    if select.select([process.stdout], [], [], 0.1)[0]:
                        chunk = os.read(process.stdout.fileno(), 4096)
                        if not chunk:
                            raise OSError("CAVA exited before capture stopped")
                        *frames, pending = (pending + chunk).split(b"\n")
                        if len(pending) > 4096:
                            raise OSError("malformed CAVA output")
                        for line in reversed(frames):
                            levels = parse_levels(line)
                            if levels is not None:
                                self._latest = (time.monotonic(), levels)
                                self.unavailable = False
                                break
                    if not self._latest[1] and time.monotonic() - started > 4:
                        raise OSError("no levels from CAVA")
            finally:
                process.terminate()
                try:
                    process.wait(timeout=0.5)
                except subprocess.TimeoutExpired:
                    process.kill()
