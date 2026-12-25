"""Emit one JSON line per player change for Waybar's continuous custom module."""

from __future__ import annotations

import html
import json
import os
import select
import signal
import subprocess
from collections.abc import Callable

from utils.mpris import player_args

_FORMAT = "{{status}}\t{{artist}}\t{{title}}\t{{album}}"
_HINT = "Click for lyrics · Right-click to play/pause\nScroll to skip · Middle-click for spectrum"


def status_record(line: str) -> dict[str, str]:
    fields = line.rstrip("\r\n").split("\t", 3)
    if len(fields) != 4 or fields[0] not in ("Playing", "Paused"):
        return {"text": "♫ Lyrics", "class": "idle", "tooltip": "No active player\n" + _HINT}
    state, artist, title, album = [" ".join(part.split()) for part in fields]
    label = " — ".join(part for part in (artist, title) if part) or "Lyrics"
    icon = "▶" if state == "Playing" else "Ⅱ"
    detail = "\n".join(part for part in (label, album, state) if part)
    return {
        "text": icon + " " + html.escape(label),
        "class": state.lower(),
        "tooltip": html.escape(detail) + "\n\n" + _HINT,
    }


def follow(
    emit: Callable[[str], None], output_fd: int | None = None, *, player: str = "auto"
) -> int:
    def send(line: str) -> None:
        emit(json.dumps(status_record(line), ensure_ascii=False))

    send("")
    with subprocess.Popen(
        ["playerctl", *player_args(player), "--follow", "metadata", "--format", _FORMAT],
        stdout=subprocess.PIPE,
    ) as proc:
        assert proc.stdout is not None
        previous = signal.signal(signal.SIGTERM, lambda *_: proc.terminate())
        try:
            # An idle player may emit nothing for hours. Watch the bar's pipe
            # for hangup as well so closing Waybar retires both processes.
            poller = select.poll()
            poller.register(proc.stdout, select.POLLIN)
            if output_fd is not None:
                poller.register(output_fd, select.POLLHUP | select.POLLERR)
            pending = b""
            while True:
                for fd, _ in poller.poll():
                    if fd == output_fd:
                        return 0
                    chunk = os.read(fd, 8192)
                    if not chunk:
                        return 0
                    *lines, pending = (pending + chunk).split(b"\n")
                    for data in lines:
                        send(data.decode("utf-8", errors="replace"))
        finally:
            signal.signal(signal.SIGTERM, previous)
            proc.terminate()
