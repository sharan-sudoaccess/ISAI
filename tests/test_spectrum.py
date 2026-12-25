import threading
import time
from pathlib import Path

import pytest

from renderer.frame import Frame
from renderer.spectrum import draw_spectrum
from services.spectrum import BANDS, Spectrum, parse_levels
from utils.log import LogManager


@pytest.mark.parametrize(
    "line", [b"", b"1;2;", b"101;" * BANDS, b"0;" * 31 + b"-1;", b"x;" * BANDS]
)
def test_reject_malformed_levels(line: bytes) -> None:
    assert parse_levels(line) is None


def test_demo_motion(tmp_path: Path) -> None:
    spectrum = Spectrum(True, True, LogManager(tmp_path, console=False))
    assert spectrum.levels(0) != spectrum.levels(1200)
    assert spectrum.levels(1200) == spectrum.levels(1200)
    spectrum.toggle()
    assert not spectrum.levels(0)


def test_capture_handles_partial_frames_and_stops(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    binary = tmp_path / "cava"
    binary.write_text(
        """#!/bin/sh
printf 'noise\\n1;2;'
/bin/sleep .03
printf '"""
        + "80;" * 30
        + """\\n'
exec /bin/sleep 5
"""
    )
    binary.chmod(0o700)
    monkeypatch.setenv("PATH", str(tmp_path))
    spectrum = Spectrum(True, False, LogManager(tmp_path, console=False))
    stop = threading.Event()
    thread = threading.Thread(target=spectrum.run, args=(stop,), daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline and not any(spectrum.levels(0)):
            time.sleep(0.01)
        assert spectrum.levels(0) == (1, 2) + (80,) * 30
        spectrum.toggle()
        assert not spectrum.levels(0)
    finally:
        stop.set()
        thread.join(1)
    assert not thread.is_alive()


def test_missing_cava_is_nonfatal(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PATH", str(tmp_path))
    spectrum = Spectrum(True, False, LogManager(tmp_path, console=False))
    stop = threading.Event()
    thread = threading.Thread(target=spectrum.run, args=(stop,), daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 1
        while time.monotonic() < deadline and not spectrum.unavailable:
            time.sleep(0.01)
        assert spectrum.unavailable
    finally:
        stop.set()
        thread.join(1)
    assert not thread.is_alive()


def test_narrow_spectrum_keeps_last_band() -> None:
    frame = Frame(10, 2)
    draw_spectrum(frame, (0,) * 31 + (100,), 1, 0, 8, 2, "#aabbcc", None)
    for row in frame.cells:
        assert row[8] and row[8].char == "█"
        assert row[0] is None and row[9] is None
