"""Desktop controls shared by the installed CLI and standalone installations."""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

from integrations.desktop_setup import (
    PREFIX,
    ROOT,
    Installation,
    check_bindings,
    config_root,
    desktop_paths,
    distro,
)
from theme.wallust import palette_path


def doctor(target: Installation) -> int:
    print(f"Distribution family: {distro()}\nConfig root: {config_root()}")
    for tool in ("Hyprland", "kitty", "waybar", "rofi", "playerctl", "cava"):
        print(f"{tool}: {shutil.which(tool) or 'unavailable'}")
    if shutil.which("Hyprland"):
        version = subprocess.run(
            ["Hyprland", "--version"], capture_output=True, text=True, timeout=5
        )
        print((version.stdout or version.stderr).split("\n")[0])
    print(f"Wallust: {palette_path() if palette_path().is_file() else 'no palette found'}")
    try:
        root, paths = desktop_paths(config_root(), waybar=False)
    except ValueError as exc:
        print(f"Optional desktop: {exc}")
    else:
        print(f"Entry: {root}\nShortcut host: {paths[0]}")
        if not target.active.exists():
            check_bindings(root, paths[0], paths[0].name == "user_keybinds.lua")
    if target.active.exists():
        print("Checking installed files for changes since setup")
        target.uninstall(check=True, reload=False, quiet=True)
        record = Path(json.loads(target.active.read_text()))
        saved = json.loads((record / "paths.json").read_text())
        if saved:
            entry = record / "entry.json"
            record_root = Path(json.loads(entry.read_text())) if entry.exists() else None
            _, current = desktop_paths(config_root(), root=record_root, waybar=len(saved) == 3)
            if [str(path.resolve()) for path in current] != saved:
                print("Active paths differ from the installation record. Review custom layouts.")
    return subprocess.call([sys.executable, str(ROOT / "main.py"), "--private", "--check"])


def menu() -> int:
    choices = {
        "Toggle lyrics": ["--toggle"],
        "Toggle spectrum": ["--toggle-spectrum"],
        "Spotify lyrics": ["--open", "--player", "spotify", "--no-visualizer"],
        "Minimal lyrics": ["--open", "--view", "minimal", "--no-visualizer"],
        "Silent demo": ["--open", "--demo"],
    }
    result = subprocess.run(
        ["rofi", "-dmenu", "-i", "-p", "ISAI"],
        input="\n".join(choices),
        capture_output=True,
        text=True,
    )
    if result.returncode:
        return 0
    choice = choices.get(result.stdout.strip())
    if not choice:
        return 1
    return subprocess.call([sys.executable, str(ROOT / "main.py"), *choice])


def desktop_command(argv: list[str]) -> int:
    action = argv[0]
    parser = argparse.ArgumentParser(prog=f"isai {action}")
    if action in ("integrate", "uninstall"):
        mode = parser.add_mutually_exclusive_group()
        mode.add_argument("--check", action="store_true", help="preview files only")
        mode.add_argument("--apply", action="store_true", help="apply after preflight")
        parser.add_argument("--no-reload", action="store_true")
    if action == "placement":
        parser.add_argument("--reset", action="store_true")
        parser.add_argument("--pin", action="store_true")
        parser.add_argument("--opacity", type=int, default=100, metavar="40..100")
    if action == "integrate":
        parser.add_argument("--waybar", action="store_true", help="also add a Waybar control")
        parser.add_argument("--hypr-config", type=Path)
    args = parser.parse_args(argv[1:])
    try:
        target = Installation()
        if action == "placement":
            from wrappers.hyprland import placement_file, remember

            if not 40 <= args.opacity <= 100:
                parser.error("--opacity must be between 40 and 100")
            if args.reset:
                placement_file().unlink(missing_ok=True)
            else:
                remember(args.pin, args.opacity)
            print("Reload the ISAI Lua rule and reopen the widget to apply placement.")
            return 0
        if action == "menu":
            return menu()
        if action == "doctor":
            return doctor(target)
        if Path(sys.prefix).resolve() != target.env.resolve():
            raise ValueError(
                f"Use the managed app under {PREFIX}/bin or the original installer for this prefix."
            )
        interactive = not (args.apply or args.check) and sys.stdin.isatty()
        sources: list[Path] = []
        if action == "integrate":
            bar = args.waybar
            if interactive and not bar:
                bar = input("Also add Waybar controls? [y/N] ").strip().lower() == "y"
            target.root, sources = desktop_paths(config_root(), root=args.hypr_config, waybar=bar)

        def perform(check: bool) -> None:
            if action == "integrate":
                target.install(sources, ROOT, check=check, reload=not args.no_reload, attach=True)
            else:
                target.uninstall(check=check, reload=not args.no_reload)

        perform(True)
        if args.apply or (interactive and input(f"Proceed with {action}? [y/N] ").lower() == "y"):
            perform(False)
        return 0
    except (ValueError, OSError, subprocess.SubprocessError, EOFError) as exc:
        print(f"{action}: {exc}", file=sys.stderr)
        return 1
