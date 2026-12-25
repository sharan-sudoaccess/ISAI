#!/usr/bin/env python3
"""Benchmark the render pipeline: FPS, bytes/frame, and memory usage.

Runs headlessly (no terminal): composes frames with the real Renderer and
pushes them through the diffing Screen backed by an in-memory buffer. Reports
pure composition rate, repaint throughput, output bytes per frame, and peak
memory (tracemalloc + RSS).

Usage:
    python3 benchmark.py [--frames N] [--width W] [--height H]
"""

from __future__ import annotations

import argparse
import io
import sys
import time
import tracemalloc
from pathlib import Path

from lyrics.model import LyricLine, Lyrics
from renderer.layout import Layout
from renderer.renderer import Renderer
from renderer.screen import Screen
from theme.factory import ThemeFactory
from utils.log import LogManager
from wrappers.kitty import KittyWrapper

_DEFAULT_LINES = 80
_LINE_TEXT = "A sample line for measuring layout speed"
_PREVIOUS_VISIBLE = 4
_FOLLOWING_VISIBLE = 4
_BENCH_LOG_DIR = Path("/tmp/music-aesthetic-bench")


def _lyrics() -> Lyrics:
    lines = tuple(
        LyricLine(time_ms=1500 * i + 2500, text=_LINE_TEXT, index=i) for i in range(_DEFAULT_LINES)
    )
    return Lyrics(
        lines=lines,
        source_provider="benchmark",
        duration_ms=lines[-1].time_ms + 5000,
    )


def _slice(
    lyrics: Lyrics, index: int
) -> tuple[LyricLine | None, tuple[LyricLine, ...], tuple[LyricLine, ...]]:
    count = len(lyrics.lines)
    idx = index % count
    current = lyrics.lines[idx]
    previous = lyrics.lines[max(0, idx - _PREVIOUS_VISIBLE) : idx]
    following = lyrics.lines[idx + 1 : idx + 1 + _FOLLOWING_VISIBLE]
    return current, previous, following


def _compose(renderer: Renderer, lyrics: Lyrics, index: int) -> None:
    current, previous, following = _slice(lyrics, index)
    renderer.render(current, previous, following, 0.5, {"fade": 1.0, "glow": 0.5})


def _measure_composition(renderer: Renderer, lyrics: Lyrics, frames: int) -> tuple[float, float]:
    """Time pure frame composition and return (elapsed, peak_kib)."""
    tracemalloc.start()
    start = time.perf_counter()
    for i in range(frames):
        _compose(renderer, lyrics, i)
    elapsed = time.perf_counter() - start
    peak_kib = tracemalloc.get_traced_memory()[1] / 1024.0
    tracemalloc.stop()
    return elapsed, peak_kib


def _measure_repaint(renderer: Renderer, lyrics: Lyrics, frames: int) -> tuple[float, int]:
    """Time diffed repaints into an in-memory buffer; return (elapsed, bytes)."""
    out = io.StringIO()
    screen = Screen(KittyWrapper(out), LogManager(_BENCH_LOG_DIR, level="ERROR", console=False))
    _compose(renderer, lyrics, 0)
    screen.repaint(renderer.render(*_slice(lyrics, 0), 0.5, {"fade": 1.0, "glow": 0.5}))

    start = time.perf_counter()
    for i in range(frames):
        current, previous, following = _slice(lyrics, i)
        frame = renderer.render(current, previous, following, 0.5, {"fade": 1.0, "glow": 0.5})
        screen.repaint(frame)
    elapsed = time.perf_counter() - start
    emitted = len(out.getvalue().encode("utf-8"))
    return elapsed, emitted


def _current_rss_kib() -> int:
    """Current resident set size (KiB) on Linux via /proc/self/status."""
    try:
        for line in Path("/proc/self/status").read_text(encoding="utf-8").splitlines():
            if line.startswith("VmRSS:"):
                return int(line.split()[1])
    except (OSError, ValueError):
        pass
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Benchmark the render pipeline.")
    parser.add_argument("--frames", type=int, default=2000, help="frames to render (default 2000)")
    parser.add_argument(
        "--width", type=int, default=120, help="terminal width in cells (default 120)"
    )
    parser.add_argument(
        "--height", type=int, default=32, help="terminal height in cells (default 32)"
    )
    args = parser.parse_args(argv if argv is not None else sys.argv[1:])

    log = LogManager(_BENCH_LOG_DIR, level="ERROR", console=False)
    layout = Layout(args.width, args.height)
    renderer = Renderer(layout, ThemeFactory().default(), log)
    lyrics = _lyrics()
    rss_before = _current_rss_kib()

    comp_frames = max(1, args.frames // 2)
    comp_elapsed, peak_kib = _measure_composition(renderer, lyrics, comp_frames)
    repaint_elapsed, emitted = _measure_repaint(renderer, lyrics, args.frames)
    rss_delta_kib = _current_rss_kib() - rss_before

    comp_fps = comp_frames / comp_elapsed
    repaint_fps = args.frames / repaint_elapsed
    bytes_per_frame = emitted / args.frames

    print(f"benchmark: {args.width}x{args.height}, {args.frames} frames")
    ms_per_frame = comp_elapsed * 1000 / comp_frames
    print(f"  composition : {comp_fps:8.1f} frames/s  ({ms_per_frame:.3f} ms/frame)")
    print(f"  repaint     : {repaint_fps:8.1f} frames/s  (diffed screen)")
    print(f"  output      : {bytes_per_frame:8.1f} bytes/frame  ({emitted} bytes total)")
    print(
        f"  memory      : {peak_kib:8.1f} KiB peak (tracemalloc), "
        f"{rss_delta_kib / 1024.0:.1f} MiB RSS delta"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
