"""Read Hyprland display state only for dedicated Kitty windows."""

import json
import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from config.paths import config_home


def _read(name: str) -> list[dict[str, Any]]:
    response = subprocess.run(
        ["hyprctl", "-j", name], capture_output=True, text=True, check=True, timeout=1
    )
    rows = json.loads(response.stdout)
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        raise ValueError(f"Invalid Hyprland {name} reply")
    return rows


def placement_file() -> Path:
    return config_home() / "isai-widget" / "placement"


def monitor_name() -> str:
    try:
        return placement_file().read_text().split()[0]
    except (OSError, ValueError, IndexError):
        return ""


def _widget(clients: list[dict[str, Any]]) -> dict[str, Any] | None:
    return next(
        (c for c in clients if c.get("class") in ("isai", "music-aesthetic") and c.get("mapped")),
        None,
    )


def visibility(
    monitors: list[dict[str, Any]], clients: list[dict[str, Any]], preferred: str = ""
) -> str:
    """Use actual window placement after launch, and the target output before it."""
    window = _widget(clients)
    for monitor in monitors:
        if window and monitor["id"] != window["monitor"]:
            continue
        if not window and preferred and monitor["name"] != preferred:
            continue
        if not window and not preferred and not monitor.get("focused"):
            continue
        visible = {monitor["activeWorkspace"]["id"]}
        special = monitor.get("specialWorkspace", {}).get("id")
        if special:
            visible.add(special)
        if window and not window.get("pinned") and window["workspace"]["id"] not in visible:
            return "hidden"
        if any(
            c is not window
            and c.get("monitor") == monitor["id"]
            and c.get("workspace", {}).get("id") in visible
            and c.get("fullscreen") in (2, 3)
            for c in clients
        ):
            return "fullscreen"
        return "visible"
    if preferred and not window:
        return visibility(monitors, clients)
    return "unknown"


def display_state() -> str:
    if not os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        return "other"
    try:
        return visibility(_read("monitors"), _read("clients"), monitor_name())
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        return "unknown"


def remember(pin: bool, opacity: int) -> None:
    window = _widget(_read("clients"))
    if not window or not window.get("floating"):
        raise ValueError("Open the floating ISAI widget and position it first.")
    screen = next((m for m in _read("monitors") if m["id"] == window["monitor"]), None)
    if not screen or not re.fullmatch(r"[A-Za-z0-9_.-]+", screen["name"]):
        raise ValueError("Cannot determine the widget monitor")
    width, height = screen["width"], screen["height"]
    if screen.get("transform", 0) % 2:
        width, height = height, width
    width, height = width / screen["scale"], height / screen["scale"]
    x, y = window["at"]
    w, h = window["size"]
    # Coordinates in clients are logical pixels relative to the whole desktop.
    ratios = [(x - screen["x"]) / width, (y - screen["y"]) / height, w / width, h / height]
    if not (
        0 <= ratios[0] <= 1
        and 0 <= ratios[1] <= 1
        and 0.05 <= ratios[2] <= 1
        and 0.05 <= ratios[3] <= 1
        and ratios[0] + ratios[2] <= 1.001
        and ratios[1] + ratios[3] <= 1.001
    ):
        raise ValueError("Keep the whole widget on one monitor before saving")
    path = placement_file()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as f:
        print(screen["name"], *(f"{v:.5f}" for v in ratios), int(pin), opacity, file=f)
    Path(f.name).replace(path)
