"""Launch a dedicated Kitty window or ask the running widget to exit."""

import os
import socket
import subprocess
import sys
from pathlib import Path


def endpoint() -> str:
    session = os.environ.get("WAYLAND_DISPLAY", "default")
    # Share the endpoint with widgets that were open during the rename.
    return "\0music-aesthetic-" + str(os.getuid()) + "-" + session


def toggle(args: list[str], *, spectrum: bool = False) -> None:
    # Abstract Linux sockets disappear on exit, even after a crash.
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as client:
        try:
            client.sendto(b"spectrum" if spectrum else b"quit", endpoint())
            return
        except ConnectionRefusedError:
            pass
    subprocess.run(
        [
            "kitty",
            "--detach",
            "--class",
            "music-aesthetic" if Path(sys.prefix).parent.name == "music-aesthetic" else "isai",
            "--title",
            "ISAI",
            "-o",
            "remember_window_size=no",
            "-o",
            "initial_window_width=62c",
            "-o",
            "initial_window_height=28c",
            "-o",
            "window_padding_width=10",
            sys.executable,
            str(Path(__file__).resolve().parents[1] / "main.py"),
            "--widget",
            *(["--visualizer"] if spectrum else []),
            *args,
        ],
        check=True,
    )


def listen() -> socket.socket:
    listener = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
    listener.bind(endpoint())
    listener.setblocking(False)
    return listener
