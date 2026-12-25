"""Create portable installation snippets without editing a live desktop."""

import json
import shlex
import sys
from pathlib import Path

from utils.mpris import player_args


def export_desktop(destination: Path, player: str = "auto") -> None:
    root = Path(__file__).resolve().parents[1]
    templates = root / "integrations"
    if not (templates / "isai.lua").is_file():
        templates = Path(sys.prefix) / "share" / "isai"
    # Use the active interpreter directly so the compositor need not activate a venv.
    selection = player_args(player)
    command = shlex.join([sys.executable, str(root / "main.py"), *selection])
    lua = (templates / "isai.lua").read_text(encoding="utf-8")
    lua = lua.replace(
        '"isai --toggle"', json.dumps(command + " --toggle", ensure_ascii=False)
    )
    legacy = (templates / "isai.conf").read_text(encoding="utf-8")
    legacy = legacy.replace("isai --toggle", command + " --toggle")
    config = json.loads((templates / "waybar.json").read_text(encoding="utf-8"))
    module = config["custom/isai"]
    for key, value in module.items():
        if isinstance(value, str) and value.startswith("isai "):
            module[key] = command + value[len("isai") :]
        elif isinstance(value, str) and value.startswith("playerctl "):
            module[key] = shlex.join(["playerctl", *selection]) + value[len("playerctl") :]
    css = (templates / "waybar.css").read_text(encoding="utf-8")
    destination.mkdir(parents=True, exist_ok=False)
    (destination / "isai.lua").write_text(lua, encoding="utf-8")
    (destination / "isai.conf").write_text(legacy, encoding="utf-8")
    (destination / "waybar.json").write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
    (destination / "waybar.css").write_text(css, encoding="utf-8")
