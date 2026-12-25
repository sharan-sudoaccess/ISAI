"""Install a private environment and append reversible desktop config fragments."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
HOME = Path.home()
PREFIX = HOME / ".local"
SNIPPETS = ("isai.lua", "waybar.css", "waybar.json")
LEGACY = "isai.conf"
MODULE = "custom/isai"
PACKAGES = {
    "arch": "pacman -S --needed python python-pip kitty playerctl fontconfig "
    "cairo pango harfbuzz noto-fonts noto-fonts-cjk",
    "fedora": "dnf install python3 python3-pip kitty playerctl fontconfig "
    "cairo pango harfbuzz google-noto-fonts-all google-noto-sans-cjk-fonts",
    "ubuntu": "apt install python3 python3-venv kitty playerctl fontconfig "
    "libpangocairo-1.0-0 libfribidi0 fonts-noto-core fonts-noto-cjk",
}


def distro(path: Path = Path("/etc/os-release")) -> str:
    if path.is_file():
        fields = {}
        for line in path.read_text().splitlines():
            key, _, value = line.partition("=")
            fields[key] = value.strip().strip(chr(34) + chr(39))
        for name in [fields.get("ID", ""), *fields.get("ID_LIKE", "").split()]:
            if name in PACKAGES:
                return name
    return "other"


def config_root() -> Path:
    path = Path(os.environ.get("XDG_CONFIG_HOME", ""))
    return path if path.is_absolute() else HOME / ".config"


def desktop_paths(
    config: Path,
    *,
    root: Path | None = None,
    lua_host: Path | None = None,
    layout: Path | None = None,
    style: Path | None = None,
    waybar: bool = True,
) -> tuple[Path, list[Path]]:
    """Find an active entry point and its persistent user file, never a template."""
    hypr = config / "hypr"
    if root is None:
        candidates = [hypr / "hyprland.lua", hypr / "hyprland.conf"]
        found = [p for p in candidates if p.is_file()]
        if lua_host:
            root = candidates[0]
        elif len(found) == 1:
            root = found[0]
        else:
            raise ValueError(
                "Choose the active hyprland.lua or hyprland.conf "
                "with --hypr-config PATH, or use --standalone"
            )
    root = root.expanduser().absolute()
    if root.suffix not in (".lua", ".conf") or not root.is_file():
        raise ValueError(f"Expected an existing Hyprland .lua or .conf file: {root}")
    hypr = root.parent
    user = hypr / "UserConfigs"
    host = root
    source = root.read_text()
    if root.suffix == ".lua":
        overrides = hypr / "lua/user_overrides.lua"
        keybinds = user / "user_keybinds.lua"
        if lua_host:
            host = lua_host
        elif (
            "user_overrides" in source
            and overrides.is_file()
            and "user_keybinds.lua" in overrides.read_text()
            and keybinds.is_file()
        ):
            host = keybinds
    elif lua_host:
        raise ValueError("--lua-host requires a Lua entry point")
    elif re.search(r"(?m)^\s*source\s*=\s*[^#\n]*/UserKeybinds\.conf\b", source):
        host = user / "UserKeybinds.conf"
    if not waybar:
        return root, [host]
    nested = hypr / "waybar"
    classic = config / "waybar"
    if layout:
        base = layout.expanduser().parent
        if base.name == "configs" and (base.parent / "style.css").is_file():
            base = base.parent
    else:
        bases = [nested, classic] if root.suffix == ".lua" else [classic, nested]
        for base in bases:
            layout = next(
                (
                    base / name
                    for name in ("config", "config.jsonc", "config.json")
                    if (base / name).is_file()
                ),
                None,
            )
            if layout:
                break
        if layout is None:
            raise ValueError("No active Waybar config found. Use --layout PATH or --no-waybar.")
    return root, [host, layout, style or base / "style.css"]


def waybar_config(text: str, module: str) -> str:
    """Insert one custom module, preserving comments and all other bar layouts."""
    # Mask comments and strings before matching brackets. Keep byte offsets in
    # Python string units so edits can be applied to the original source.
    tokens = re.compile(r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*.*?\*/', re.S)
    clean = tokens.sub(lambda m: m[0] if m[0][0] == '"' else " " * len(m[0]), text)

    def parse(source: str) -> Any:
        raw = tokens.sub(lambda m: m[0] if m[0][0] == '"' else " " * len(m[0]), source)
        raw = re.sub(r",(?=\s*[}\]])", "", raw.strip().rstrip(","))
        return json.loads(raw)

    original = parse(text)
    bars = original if isinstance(original, list) else [original]
    if not bars or not all(isinstance(b, dict) for b in bars):
        raise ValueError("Expected a Waybar object or list of bars")
    target = next((i for i, b in enumerate(bars) if b.get("position", "top") == "top"), 0)
    bar = bars[target]
    if MODULE in clean or "custom/music-aesthetic" in clean:
        raise ValueError("Waybar already references ISAI or Music Aesthetic")
    if not isinstance(bar.get("modules-right"), list):
        raise ValueError("Need an existing modules-right array in the top bar")
    mask = tokens.sub(lambda m: " " * len(m[0]), clean)
    depth = 0
    starts = []
    for i, c in enumerate(mask):
        if c == "{":
            if depth == 0:
                starts.append(i)
            depth += 1
        elif c == "}":
            depth -= 1
    start = starts[target] + 1
    match = re.compile(r'"modules-right"\s*:\s*\[').search(clean, start)
    if not match:
        raise ValueError("Cannot find Waybar module list")
    pos = match.end()
    entry = '"' + MODULE + '"' + ("," if bar["modules-right"] else "")
    content = module.strip()[1:-1].strip()
    updated = (
        text[:start] + "\n  " + content + ",\n" + text[start:pos] + "\n    " + entry + text[pos:]
    )
    bar[MODULE] = json.loads(module)[MODULE]
    bar["modules-right"].insert(0, MODULE)
    if parse(updated) != original:
        raise ValueError("Waybar edit would change other settings")
    return updated


def write(path: Path, data: bytes) -> None:
    mode = path.stat().st_mode & 0o777
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
    tmp = Path(f.name)
    try:
        tmp.chmod(mode)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def verify(root: Path) -> None:
    help_result = subprocess.run(["Hyprland", "--help"], capture_output=True, text=True, timeout=10)
    if "--verify-config" not in help_result.stdout + help_result.stderr:
        raise ValueError(
            "This Hyprland lacks --verify-config. Use --standalone and manual snippets."
        )
    check = subprocess.run(
        ["Hyprland", "--verify-config", "-c", str(root)], capture_output=True, text=True, timeout=20
    )
    result = check.stdout + check.stderr
    if check.returncode or "config ok" not in {s.strip().lower() for s in result.splitlines()}:
        raise ValueError(
            "Hyprland validation failed. Check the config format and --verify-config support. "
            "For older releases use --standalone and manual snippets.\n" + result[-1800:]
        )


def reload_desktop(waybar: bool) -> None:
    if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        subprocess.run(["hyprctl", "reload"], check=True, timeout=10)
        if waybar:
            subprocess.run(["pkill", "-USR2", "-u", str(os.getuid()), "-x", "waybar"], check=False)


def check_tools(desktop: bool, reload: bool, waybar: bool = True) -> None:
    """Inspect local prerequisites without creating a venv or contacting a player."""
    if sys.version_info < (3, 12):  # noqa: UP036 - bootstrap runs before package installation
        raise ValueError("ISAI needs Python 3.12 or newer")
    print(f"Python {sys.version.split()[0]} at {sys.executable}")
    if shutil.which("uv"):
        print("Environment manager: uv")
    else:
        try:
            import ensurepip
            import venv

            print(f"Environment manager: {venv.__name__} with pip {ensurepip.version()}")
        except ImportError as exc:
            raise ValueError("Install uv or the Python venv package with ensurepip") from exc
    required = ["Hyprland", "kitty"] if desktop else []
    if desktop and waybar:
        required.extend(["waybar", "playerctl"])
    if desktop and reload and os.environ.get("HYPRLAND_INSTANCE_SIGNATURE"):
        required.append("hyprctl")
        if waybar:
            required.append("pkill")
    missing = [cmd for cmd in required if not shutil.which(cmd)]
    if missing:
        raise ValueError("Missing desktop tools: " + ", ".join(missing))
    for cmd, feature in (
        ("playerctl", "fallback playback"),
        ("kitty", "graphics"),
        ("cava", "spectrum"),
        ("fc-match", "font lookup"),
    ):
        print(f"{cmd}: {shutil.which(cmd) or 'optional, missing ' + feature}")


def create_env(env: Path, package: Path) -> None:
    python = str(env / "bin/python")
    if shutil.which("uv"):
        subprocess.run(["uv", "venv", str(env), "--python", sys.executable], check=True)
        subprocess.run(["uv", "pip", "install", "--python", python, str(package)], check=True)
    else:
        subprocess.run([sys.executable, "-m", "venv", str(env)], check=True)
        subprocess.run([python, "-m", "pip", "install", str(package)], check=True)


def apply_configs(
    paths: list[Path], before: list[bytes], after: list[bytes], reload: bool, root: Path
) -> None:
    """Replace only unchanged files and undo completed writes on validation failure."""
    if not paths:
        return
    written: list[int] = []
    attempted_reload = False
    try:
        for i, path in enumerate(paths):
            if path.is_symlink() or path.read_bytes() != before[i]:
                raise ValueError(f"Config changed during setup: {path}")
            write(path, after[i])
            written.append(i)
        verify(root)
        if reload:
            attempted_reload = True
            reload_desktop(len(paths) == 3)
    except BaseException:
        for i in reversed(written):
            if not paths[i].is_symlink() and paths[i].read_bytes() == after[i]:
                write(paths[i], before[i])
        if attempted_reload:
            reload_desktop(len(paths) == 3)
        raise


class Installation:
    """Keep managed application files separate from personal lyrics and preferences."""

    def __init__(self, prefix: Path = PREFIX, root: Path | None = None) -> None:
        self.root = root or config_root() / "hypr/hyprland.lua"
        prefix = prefix.expanduser().resolve()
        # Select the existing record before touching any managed paths.
        self.previous = (prefix / "state/music-aesthetic/installed.json").is_file()
        if self.previous and (prefix / "state/isai/installed.json").is_file():
            raise ValueError("Two installation records found. Check the installation prefix.")
        name = "music-aesthetic" if self.previous else "isai"
        self.base = prefix / "share" / name
        self.command = prefix / "bin" / name
        self.state = prefix / "state" / name
        self.active = self.state / "installed.json"
        self.env = self.base / "venv"
        self.binary = self.env / "bin" / name
        self.snippets = self.base / "desktop"

    def install(self, sources: list[Path], package: Path, *, check: bool, reload: bool) -> None:
        if self.previous:
            raise ValueError(
                "Music Aesthetic is already installed. Check ./uninstall.sh --check "
                "with the same prefix before switching to ISAI."
            )
        desktop = bool(sources)
        waybar = len(sources) == 3
        if len(sources) not in (0, 1, 3):
            raise ValueError("Expected a Hyprland host and optional Waybar layout and style")
        check_tools(desktop, reload, waybar)
        if package != ROOT and (
            not package.is_file()
            or not package.name.startswith("isai-")
            or package.suffix != ".whl"
        ):
            raise ValueError(f"Expected a local isai wheel: {package}")
        print(f"Package: {package}\nLauncher: {self.command}", flush=True)
        for path in (self.active, self.command, self.env, self.snippets):
            if os.path.lexists(path):
                raise ValueError(f"Already exists: {path}. No files overwritten.")
        if self.base.is_symlink():
            raise ValueError(f"Application folder is a symlink: {self.base}")
        paths = [p.expanduser().resolve(strict=True) for p in sources]
        if len(set(paths)) != len(paths):
            raise ValueError("Hyprland, Waybar layout and stylesheet must be separate files")
        originals = [p.read_bytes() for p in paths]
        if desktop:
            if b"music-aesthetic" in originals[0] or re.search(rb"\bisai\b", originals[0]):
                raise ValueError("Hyprland host already references ISAI or Music Aesthetic")
            print(f"Hyprland entry: {self.root}")
            print("Check Super + Alt + M for conflicts before installing.")
            if self.root.suffix == ".lua" and sources[0].name != "user_keybinds.lua":
                print("Also check Super + Alt + P (pin).")
            if not waybar:
                print("Waybar integration disabled")
            if waybar:
                waybar_config(
                    originals[1].decode(), (ROOT / "integrations/waybar.json").read_text()
                )
            for path in paths:
                print(f"Desktop edit: {path}")
        if check:
            print("Preflight passed. No installation or desktop changes made.")
            return
        if desktop:
            verify(self.root)
        now = datetime.now(timezone.utc)  # noqa: UP017 - allow older bootstrap interpreters
        backup = self.state / now.strftime("%Y%m%dT%H%M%S.%fZ")
        backup.mkdir(parents=True, mode=0o700)
        for i, data in enumerate(originals):
            (backup / f"{i}.original").write_bytes(data)
        (backup / "paths.json").write_text(json.dumps([str(p) for p in paths], indent=2))
        if desktop:
            (backup / "entry.json").write_text(json.dumps(str(self.root)))
        print(f"Installation record: {backup}", flush=True)
        self.base.mkdir(parents=True, mode=0o700, exist_ok=True)
        # Reserve the environment before entering cleanup so a second installer
        # cannot remove a directory it did not create.
        self.env.mkdir(mode=0o700)
        linked = False
        created_snippets = False
        edits: list[bytes] = []
        try:
            create_env(self.env, package)
            subprocess.run([str(self.binary), "--check"], check=True)
            if desktop:
                exported = backup / "export"
                subprocess.run([str(self.binary), "--export-desktop", str(exported)], check=True)
                self.snippets.mkdir()
                created_snippets = True
                legacy = self.root.suffix == ".conf"
                if legacy:
                    include = (
                        "\n# ISAI\n"
                        "source = ~/.local/share/isai/desktop/isai.conf\n"
                    )
                else:
                    include = (
                        "\n-- ISAI\n"
                        'dofile(os.getenv("HOME") .. "/.local/share/isai/desktop/'
                        'isai.lua")\n'
                    )
                    if sources[0].name == "user_keybinds.lua":
                        # KoolDots reserves Super+Alt+P for the passthrough submap.
                        snippet = exported / SNIPPETS[0]
                        snippet.write_text(snippet.read_text().split("-- Keep only", 1)[0])
                for name in (*SNIPPETS, LEGACY):
                    (self.snippets / name).write_bytes((exported / name).read_bytes())
                edits = [originals[0] + include.encode()]
                if waybar:
                    css = "\n/* ISAI */\n" + (self.snippets / "waybar.css").read_text()
                    edits.extend(
                        [
                            waybar_config(
                                originals[1].decode(), (self.snippets / "waybar.json").read_text()
                            ).encode(),
                            originals[2] + css.encode(),
                        ]
                    )
                for i, data in enumerate(edits):
                    (backup / f"{i}.installed").write_bytes(data)
            self.command.parent.mkdir(parents=True, exist_ok=True)
            self.command.symlink_to(self.binary)
            linked = True
            # Write recovery data before any desktop file changes.
            self.active.write_text(json.dumps(str(backup)))
            apply_configs(paths, originals, edits, reload, self.root)
        except BaseException:
            if linked and self.command.is_symlink() and self.command.readlink() == self.binary:
                self.command.unlink()
            self.active.unlink(missing_ok=True)
            self._remove_files(created_snippets)
            raise
        print(f"Installed {self.command}")
        if desktop and reload:
            print("Use Super + Alt + M after the desktop loads the updated configuration.")

    def _remove_files(self, desktop: bool, names: tuple[str, ...] = (*SNIPPETS, LEGACY)) -> None:
        if self.env.exists():
            shutil.rmtree(self.env)
        if desktop and self.snippets.is_dir() and not self.snippets.is_symlink():
            for name in names:
                (self.snippets / name).unlink(missing_ok=True)
            if not any(self.snippets.iterdir()):
                self.snippets.rmdir()
        if not any(self.base.iterdir()):
            self.base.rmdir()

    def uninstall(self, *, check: bool, reload: bool, standalone: bool = False) -> None:
        if not self.active.is_file():
            raise ValueError(f"No installation record at {self.active}")
        # v0.13 and earlier used the same pointer and a list of three paths.
        backup = Path(json.loads(self.active.read_text()))
        paths = [Path(name) for name in json.loads((backup / "paths.json").read_text())]
        if len(paths) not in (0, 1, 3) or backup.parent != self.state:
            raise ValueError(f"Unexpected installation record: {backup}")
        if standalone and paths:
            raise ValueError(
                "This installation includes desktop files. Omit --standalone to restore them."
            )
        if not self.command.is_symlink() or self.command.readlink() != self.binary:
            raise ValueError("Launcher changed, refusing to remove it")
        if self.base.is_symlink() or self.env.is_symlink() or not self.env.is_dir():
            raise ValueError("Installation folder changed, refusing to remove it")
        entry = backup / "entry.json"
        root = Path(json.loads(entry.read_text())) if entry.is_file() else self.root
        names: tuple[str, ...] = (*SNIPPETS, LEGACY) if entry.is_file() else SNIPPETS
        if self.previous:
            names = tuple(n.replace("isai.", "music-aesthetic.") for n in names)
        if paths:
            if self.snippets.is_symlink():
                raise ValueError("Desktop snippet directory changed")
            for name in names:
                saved = backup / "export" / name
                installed = self.snippets / name
                if saved.exists() and (
                    installed.is_symlink() or installed.read_bytes() != saved.read_bytes()
                ):
                    raise ValueError(f"Edited snippet: {installed}. Backup: {backup}")
        originals = [(backup / f"{i}.original").read_bytes() for i in range(len(paths))]
        edits = [(backup / f"{i}.installed").read_bytes() for i in range(len(paths))]
        for path, data in zip(paths, edits, strict=True):
            if path.is_symlink() or path.read_bytes() != data:
                raise ValueError(
                    f"{path} changed since installation. Preserve your edits. Backup: {backup}"
                )
        if check:
            print(f"Ready to remove {self.command} and restore {len(paths)} desktop files.")
            return
        apply_configs(paths, edits, originals, reload, root)
        self.command.unlink()
        alias = self.command.with_name("isai")
        if self.previous and alias.is_symlink() and alias.readlink() == self.env / "bin/isai":
            alias.unlink()
        self._remove_files(bool(paths), names)
        self.active.unlink()
        print(f"Removed ISAI. Retained installation record: {backup}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["install", "uninstall"])
    parser.add_argument("--standalone", action="store_true", help="install only the terminal app")
    parser.add_argument(
        "--prefix", type=Path, help="standalone installation root (default ~/.local)"
    )
    parser.add_argument("--check", action="store_true", help="check prerequisites without changes")
    parser.add_argument(
        "--wheel", type=Path, help="install an existing local wheel instead of source"
    )
    parser.add_argument("--no-reload", action="store_true", help="skip Hyprland and Waybar reload")
    parser.add_argument(
        "--packages",
        nargs="?",
        const="auto",
        choices=("auto", *PACKAGES),
        help="print suggested packages and exit",
    )
    parser.add_argument(
        "--no-waybar", action="store_true", help="install only the Hyprland integration"
    )
    parser.add_argument("--hypr-config", type=Path, help="active hyprland.lua or hyprland.conf")
    parser.add_argument("--lua-host", type=Path)
    parser.add_argument("--layout", type=Path)
    parser.add_argument("--style", type=Path)
    args = parser.parse_args()
    if args.packages:
        selected = distro() if args.packages == "auto" else args.packages
        if selected not in PACKAGES:
            parser.error("Unknown distribution. Choose --packages arch, fedora or ubuntu")
        print("sudo " + PACKAGES[selected])
        return
    standalone = args.standalone or args.prefix is not None
    desktop_options = (
        args.lua_host or args.layout or args.style or args.no_waybar or args.hypr_config
    )
    if args.action == "uninstall" and (args.wheel or desktop_options):
        parser.error("Uninstall uses the saved installation record")
    if standalone and desktop_options:
        parser.error("Desktop configuration paths cannot be used for a standalone installation")
    if args.no_waybar and (args.layout or args.style):
        parser.error("--no-waybar cannot be combined with --layout or --style")
    paths: list[Path] = []
    root = None
    if args.action == "install":
        selected = distro()
        print(f"Distribution: {selected}")
        if selected in PACKAGES:
            print(f"Package instructions: ./install.sh --packages {selected}")
        if not standalone:
            root, paths = desktop_paths(
                config_root(),
                root=args.hypr_config,
                lua_host=args.lua_host,
                layout=args.layout,
                style=args.style,
                waybar=not args.no_waybar,
            )
    target = Installation(args.prefix or PREFIX, root)
    options = {"check": args.check, "reload": not args.no_reload}
    if args.action == "install":
        target.install(paths, args.wheel.resolve() if args.wheel else ROOT, **options)
    else:
        target.uninstall(standalone=standalone, **options)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
