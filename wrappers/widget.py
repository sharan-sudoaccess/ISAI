"""Launch a dedicated Kitty window or ask the running widget to exit."""

import os
import socket
import subprocess
import sys
from pathlib import Path


def widget_class() -> str:
    """Use the class targeted by a managed desktop, even from a source checkout."""
    local = Path.home() / ".local"
    for name in ("isai", "music-aesthetic"):
        record = local / "state" / name / "installed.json"
        rule = local / "share" / name / "desktop" / f"{name}.lua"
        if record.is_file() and rule.is_file():
            return name
    return "music-aesthetic" if Path(sys.prefix).parent.name == "music-aesthetic" else "isai"


def endpoint() -> str:
    session = os.environ.get("WAYLAND_DISPLAY", "default")
    # Share the endpoint with widgets that were open during the rename.
    return "\0music-aesthetic-" + str(os.getuid()) + "-" + session


def toggle(args: list[str], *, spectrum: bool = False, open_only: bool = False) -> None:
    # Abstract Linux sockets disappear on exit, even after a crash.
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as client:
        try:
            action = b"ping" if open_only else b"spectrum" if spectrum else b"quit"
            client.sendto(action, endpoint())
            return
        except ConnectionRefusedError:
            pass
    from wrappers.hyprland import display_state

    if "--allow-fullscreen" not in args and display_state() in ("fullscreen", "unknown"):
        raise OSError("Widget blocked by fullscreen or unavailable Hyprland display information")
    subprocess.run(
        [
            "kitty",
            "--detach",
            "--class",
            widget_class(),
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
            "--detached-widget",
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
