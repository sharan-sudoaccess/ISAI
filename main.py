#!/usr/bin/env python3
"""ISAI (இசை) — synchronized lyrics for Linux terminals.

Entry point / composition root. Wires configuration, wrappers, services, and
threads with dependency injection, then runs until the user quits.
"""

from __future__ import annotations

import argparse
import errno
import os
import queue
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from functools import partial
from pathlib import Path

from animations.engine import AnimationEngine
from animations.factory import AnimationFactory
from cache.json_cache import JsonCache
from cache.keys import KeyBuilder
from cache.maintenance import manage_cache
from config.access import AccessPolicy
from config.interface import INTERFACES
from config.languages import LANGUAGES
from config.loader import ConfigLoader
from config.paths import app_dir, config_home, user_dir
from config.settings import VISUAL_OPTIONS, Settings, player_name, validate_settings
from lyrics.local import load_local
from lyrics.pipeline import LyricsPipeline
from providers.factory import ProviderFactory, available_names
from renderer.layout import Layout
from renderer.renderer import Renderer
from renderer.screen import Screen
from renderer.tamil import font_path
from renderer.typography import available, supported
from renderer.welcome import Welcome, run_setup
from services import (
    AnimationService,
    ArtworkService,
    LyricsService,
    PollingService,
    RenderService,
)
from services.demo import preview
from services.mpris import MprisService
from services.spectrum import Spectrum
from theme.factory import ThemeFactory
from theme.files import write_theme
from theme.wallust import palette_path
from utils.errors import ConfigError, MusicAestheticError
from utils.events import EventBus
from utils.log import LogManager
from wrappers.cache import CacheWrapper
from wrappers.desktop import export_desktop
from wrappers.image import ImageWrapper
from wrappers.kitty import KittyWrapper
from wrappers.lyrics import LyricsWrapper
from wrappers.spotify import SpotifyWrapper
from wrappers.theme import ThemeWrapper
from wrappers.waybar import follow
from wrappers.widget import listen, toggle

ROOT = Path(__file__).resolve().parent
CONFIG_DIR = ROOT / "config"
ASSETS_DIR = app_dir(config_home())
USER_CONFIG = ASSETS_DIR / "config.yaml"
CACHE_DIR = app_dir(user_dir("XDG_CACHE_HOME", ".cache"))


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="isai",
        epilog="Desktop commands: isai doctor | integrate | menu | placement | uninstall",
        allow_abbrev=False,
        description="ISAI (இசை) — synchronized lyrics for Linux terminals.",
    )
    parser.add_argument("-c", "--config", type=Path, default=USER_CONFIG, help="config file path")
    parser.add_argument(
        "--language", choices=tuple(LANGUAGES), help="prefer lyrics in this language"
    )
    parser.add_argument(
        "--ui-language", choices=tuple(INTERFACES), help="interface language (en or ta)"
    )
    setup = parser.add_mutually_exclusive_group()
    setup.add_argument("--setup", action="store_true", help="edit initial preferences and exit")
    setup.add_argument("--skip-setup", action="store_true", help="skip first-run setup this time")
    parser.add_argument("-t", "--theme", type=str, default=None, help="override theme name")
    parser.add_argument("-f", "--fps", type=int, default=None, help="override render frame rate")
    parser.add_argument(
        "--no-artwork", action="store_true", help="disable album artwork and backdrop"
    )
    parser.add_argument(
        "--check", action="store_true", help="validate config + environment, then exit"
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="debug logging")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--list-themes", action="store_true", help="show built-in and local themes")
    mode.add_argument("--import-theme", type=Path, metavar="FILE", help="install a new YAML theme")
    mode.add_argument(
        "--export-theme", type=Path, metavar="FILE", help="export selected theme to a new YAML file"
    )
    parser.add_argument(
        "--as", dest="theme_alias", metavar="NAME", help="local name for --import-theme"
    )
    mode.add_argument(
        "--export-desktop",
        type=Path,
        metavar="DIR",
        help="write local Hyprland and Waybar snippets into a new directory",
    )
    parser.add_argument("--detached-widget", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument(
        "--allow-fullscreen",
        action="store_true",
        help="allow a separate Kitty window over fullscreen apps",
    )
    parser.add_argument(
        "--idle-close",
        type=int,
        default=0,
        metavar="SECONDS",
        help="close the widget after this many seconds without playback",
    )
    mode.add_argument("--widget", action="store_true", help="widget mode with optional spectrum")
    mode.add_argument("--open", action="store_true", help="open Kitty widget if absent")
    mode.add_argument("--toggle", action="store_true", help="open or close the Kitty widget")
    mode.add_argument("--waybar", action="store_true", help="stream playback JSON to Waybar")
    mode.add_argument(
        "--toggle-spectrum", action="store_true", help="toggle spectrum or open widget"
    )
    parser.add_argument(
        "--visualizer",
        action=argparse.BooleanOptionalAction,
        help="show or disable the output spectrum (on by default in the widget)",
    )
    parser.add_argument(
        "--playerctl", action="store_true", help="force playerctl instead of native MPRIS"
    )
    parser.add_argument(
        "--player",
        type=player_name,
        metavar="NAME",
        help="follow only this player (e.g. spotify), or auto",
    )
    parser.add_argument("--view", choices=VISUAL_OPTIONS["view"], help="choose a terminal layout")
    parser.add_argument(
        "--contrast", choices=VISUAL_OPTIONS["contrast"], help="set display contrast"
    )
    parser.add_argument(
        "--background", choices=VISUAL_OPTIONS["background"], help="choose a backdrop style"
    )
    parser.add_argument("--motion", choices=VISUAL_OPTIONS["motion"], help="set visual motion")
    parser.add_argument(
        "--spectrum-style", choices=VISUAL_OPTIONS["spectrum"], help="choose a spectrum style"
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="only local files and cached lyrics, no remote covers",
    )
    parser.add_argument("--no-cache", action="store_true", help="skip lyric cache reads and writes")
    parser.add_argument(
        "--private",
        action="store_true",
        help="offline, no cache, logs, preference writes or spectrum capture",
    )
    parser.add_argument(
        "--providers",
        type=_provider_order,
        metavar="LIST",
        help="ordered comma-separated provider names, or none",
    )
    mode.add_argument(
        "--list-providers", action="store_true", help="show provider names and active order"
    )
    for action, help_text in (
        ("info", "inspect"),
        ("prune", "remove expired entries from"),
        ("clear", "remove all entries from"),
    ):
        mode.add_argument(
            "--cache-info" if action == "info" else f"--{action}-cache",
            dest="cache_action",
            action="store_const",
            const=action,
            help=f"{help_text} the lyric cache (optionally scope with --language)",
        )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="confirm --clear-cache or --prune-cache (default is a dry run)",
    )
    parser.add_argument("--demo", action="store_true", help="silent offline preview")
    parser.add_argument("--version", action="version", version="%(prog)s 0.27.1")
    local = parser.add_mutually_exclusive_group()
    local.add_argument(
        "--lrc", type=Path, help="load a local timed file for the first track or demo"
    )
    local.add_argument("--tamil-demo", action="store_true", help="silent Tamil typography preview")
    local.add_argument("--languages-demo", action="store_true", help="silent multilingual preview")
    args = parser.parse_args(argv)
    args.toggle = args.toggle or args.open
    if args.idle_close < 0 or (args.idle_close and not (args.widget or args.toggle)):
        parser.error("--idle-close needs --widget, --open or --toggle and a non-negative delay")
    if args.theme_alias is not None and not args.import_theme:
        parser.error("--as requires --import-theme")
    if (args.import_theme or args.export_theme) and (args.check or args.private):
        parser.error("run theme file operations separately from --check and --private")
    if args.yes and args.cache_action not in ("prune", "clear"):
        parser.error("--yes requires --prune-cache or --clear-cache")
    if args.cache_action and (args.check or args.private or args.no_cache):
        parser.error("run cache maintenance separately from --check, --private or --no-cache")
    if args.private and args.toggle_spectrum:
        parser.error("--private disables the spectrum")
    if args.languages_demo:
        args.demo = True
        args.lrc = ROOT / "services" / "languages.lrc"
    if args.tamil_demo:
        args.demo = True
        args.lrc = ROOT / "services" / "tamil.lrc"
    args.local = None
    args.preferences = ASSETS_DIR / "preferences.yaml" if args.config == USER_CONFIG else None
    if args.setup and (
        args.private
        or args.preferences is None
        or args.check
        or args.demo
        or args.toggle
        or args.toggle_spectrum
        or args.waybar
        or args.export_desktop
        or args.list_themes
        or args.list_providers
        or args.import_theme
        or args.export_theme
        or args.cache_action
    ):
        parser.error("--setup requires the default profile and cannot run with another mode")
    return args


def _provider_order(value: str) -> tuple[str, ...]:
    if value.strip().lower() == "none":
        return ()
    names = tuple(name.strip().lower() for name in value.split(","))
    if len(names) != len(set(names)) or set(names) - available_names():
        raise argparse.ArgumentTypeError(
            "choose distinct names from " + ", ".join(sorted(available_names()))
        )
    return names


def _policy(settings: Settings, args: argparse.Namespace) -> AccessPolicy:
    return AccessPolicy(
        settings,
        offline=args.offline or args.private or args.demo,
        no_cache=args.no_cache or args.private,
        providers=args.providers,
    )


class CompositionRoot:
    """Build every component and run the application."""

    def __init__(self, settings: Settings, log: LogManager, args: argparse.Namespace) -> None:
        self._settings = settings
        self._log = log
        self._args = args
        self._loader = ConfigLoader(
            CONFIG_DIR, user_config=args.config, preferences=args.preferences
        )

        self._theme_wrapper = ThemeWrapper(ThemeFactory(), ASSETS_DIR / "themes", log)
        self._theme = self._theme_wrapper.load(settings.theme.name, settings.theme.accent)

        self._layout = Layout(80, 24)
        self._kitty = KittyWrapper(sys.stdout)
        self._screen = Screen(self._kitty, log)
        self._renderer = Renderer(self._layout, self._theme, log)

        self._engine = AnimationEngine()
        self._anim_factory = AnimationFactory(self._theme.anim)

        self._policy = _policy(settings, args)
        self._repo = JsonCache(
            CACHE_DIR / settings.language.preference, ttl_days=settings.cache.ttl_days
        )
        self._cache = CacheWrapper(self._repo, KeyBuilder(), settings.cache, log, self._policy)
        self._pipeline = LyricsPipeline()
        self._provider_factory = ProviderFactory(
            log,
            list(settings.providers.order),
            settings.providers.timeout_seconds,
        )
        self._lyrics_wrapper = LyricsWrapper(
            self._provider_factory,
            self._pipeline,
            self._cache,
            log,
            settings.language.preference,
            args.local,
            policy=self._policy,
            cache_for=lambda name: CacheWrapper(
                JsonCache(CACHE_DIR / name, ttl_days=settings.cache.ttl_days),
                KeyBuilder(),
                settings.cache,
                log,
                self._policy,
            ),
        )
        self._image_wrapper = ImageWrapper(log, policy=self._policy)
        self._spotify = SpotifyWrapper(log, player=settings.app.player)

        self._commands: queue.Queue[str] = queue.Queue(maxsize=8)
        self._bus = EventBus()
        self._stop = threading.Event()
        self._hidden = threading.Event()
        enabled = (
            args.widget and settings.app.visualizer if args.visualizer is None else args.visualizer
        )
        self._spectrum = Spectrum(enabled, args.demo, log, locked=args.private)

    def build_services(self) -> list[tuple[str, Callable[[threading.Event], None]]]:
        """Return (name, run) pairs for every runtime service."""
        settings = self._settings
        services: list[tuple[str, Callable[[threading.Event], None]]] = [
            (
                "render",
                RenderService(
                    self._renderer,
                    self._screen,
                    self._layout,
                    self._engine,
                    self._anim_factory,
                    self._theme_wrapper,
                    self._bus,
                    self._log,
                    fps=settings.app.fps,
                    animation_speed=settings.app.animation_speed,
                    theme_name=settings.theme.name,
                    theme_favorites=settings.theme.favorites,
                    app=settings.app,
                    visuals=settings.visuals,
                    language=settings.language,
                    preferences=None if self._args.private else self._args.preferences,
                    policy=self._policy,
                    demo=self._args.demo,
                    theme_accent=settings.theme.accent,
                    no_artwork=self._args.no_artwork or not settings.artwork.show,
                    reload_config=self.reload_config,
                    hidden=self._hidden,
                    idle_close=self._args.idle_close,
                    spectrum=self._spectrum,
                    commands=self._commands,
                ).run,
            ),
            ("lyrics", LyricsService(self._lyrics_wrapper, self._bus, self._log).run),
            (
                "artwork",
                ArtworkService(
                    self._image_wrapper,
                    self._theme_wrapper,
                    self._bus,
                    self._log,
                    theme=self._theme,
                    enabled=settings.artwork.show
                    and not self._args.no_artwork
                    and self._kitty.supports_graphics(),
                    size=settings.artwork.size,
                    adaptive=settings.artwork.adaptive,
                    motion=settings.visuals.motion,
                    transparency=settings.app.transparency,
                    blur_radius=settings.artwork.blur_radius,
                    gradient=settings.artwork.gradient,
                ).run,
            ),
            ("animation", AnimationService(self._engine, self._log, fps=settings.app.fps).run),
        ]
        if self._args.demo:
            services = [s for s in services if s[0] in ("render", "animation", "artwork")]
            start = 0
            if self._args.languages_demo and self._args.language:
                start = max(0, tuple(LANGUAGES).index(self._args.language) - 1)
            services.append(
                (
                    "preview",
                    partial(
                        preview,
                        self._bus,
                        self._commands,
                        lyrics=self._args.local,
                        start_index=start,
                    ),
                )
            )
        else:
            poller = PollingService(self._spotify, self._bus, self._log, commands=self._commands)
            backend = (
                poller
                if self._args.playerctl
                else MprisService(poller, self._commands, self._log, player=settings.app.player)
            )
            services.append(("playback", backend.run))
            services.append(("spectrum", self._spectrum.run))
        return services

    def reload_config(self) -> Settings:
        """Reload settings from disk (key ``r``)."""
        settings = self._loader.reload()
        if self._args.language:
            settings = _with_language(settings, self._args.language)
        if self._args.theme:
            settings = _with_theme(settings, self._args.theme)
        self._settings = _with_visuals(settings, self._args)
        return self._settings

    def run(self, listener: socket.socket | None = None) -> int:
        """Start all service threads and wait for shutdown."""
        services = self.build_services()
        threads: list[threading.Thread] = []
        failures: list[Exception] = []

        def worker(run: Callable[[threading.Event], None]) -> None:
            try:
                run(self._stop)
            except Exception as exc:
                failures.append(exc)
                self._stop.set()

        for name, run in services:
            thread = threading.Thread(target=worker, args=(run,), name=f"ma-{name}", daemon=True)
            thread.start()
            threads.append(thread)

        def _signal_handler(_signum: int, _frame: object) -> None:
            self._stop.set()

        signal.signal(signal.SIGINT, _signal_handler)
        signal.signal(signal.SIGTERM, _signal_handler)

        try:
            if listener is None:
                self._stop.wait()
            else:
                next_probe = 0.0
                while not self._stop.wait(0.1):
                    if self._args.detached_widget and time.monotonic() >= next_probe:
                        from wrappers.hyprland import display_state

                        next_probe = time.monotonic() + 2
                        state = display_state()
                        if state == "fullscreen" and not self._args.allow_fullscreen:
                            self._stop.set()
                            break
                        if state == "hidden":
                            self._hidden.set()
                        else:
                            self._hidden.clear()
                    try:
                        action = listener.recv(16)
                        if action == b"spectrum":
                            self._spectrum.toggle()
                        elif action == b"quit":
                            self._stop.set()
                    except BlockingIOError:
                        continue
        finally:
            for thread in threads:
                thread.join(timeout=2.0)
            self._lyrics_wrapper.close()
            self._spotify.close()
        if failures:
            raise failures[0]
        return 0

    def cleanup(self) -> None:
        """Release resources (idempotent)."""
        self._lyrics_wrapper.close()
        self._spotify.close()


def _check(settings: Settings, args: argparse.Namespace) -> int:
    """Validate the environment and exit with 0 (ok) or 1 (failures)."""

    def _has_module(name: str) -> bool:
        try:
            __import__(name)
            return True
        except ImportError:
            return False

    access = _policy(settings, args).current
    checks: list[tuple[str, bool, str]] = [
        ("config", True, "loaded and valid"),
        ("interface", True, INTERFACES[settings.app.ui_language]),
        ("python", sys.version_info >= (3, 12), sys.version.split()[0]),
    ]
    optional: set[str] = set()
    for name, module in (
        ("PyYAML", "yaml"),
        ("requests", "requests"),
        ("Pillow", "PIL"),
        ("dbus-fast", "dbus_fast"),
        ("wcwidth", "wcwidth"),
    ):
        found = _has_module(module)
        checks.append((name, found, "ready" if found else "reinstall the Python package"))
    for name, required, feature in (
        ("playerctl", args.playerctl or args.waybar, "Waybar and fallback playback"),
        ("kitty", args.toggle or args.toggle_spectrum, "graphics and widget launcher"),
        ("cava", False, "audio spectrum"),
        ("fc-match", False, "font discovery"),
    ):
        if not required:
            optional.add(name)
        path = shutil.which(name)
        checks.append((name, bool(path), path or f"missing, needed for {feature}"))
    assets = (
        "after-hours.png",
        "languages.lrc",
        "tamil.lrc",
        "tamil.romanized.lrc",
        "tamil.translation.lrc",
    )
    absent = [file for file in assets if not (ROOT / "services" / file).is_file()]
    checks.append(
        ("Demo assets", not absent, "missing " + ", ".join(absent) if absent else "ready")
    )
    checks.extend(
        [
            ("player", True, settings.app.player),
            ("contrast", True, settings.visuals.contrast),
            ("background", True, settings.visuals.background),
            (
                "Tamil fallback",
                True,
                font_path() or "Unicode fallback (install fontconfig, Noto Tamil and RAQM)",
            ),
            ("language", True, LANGUAGES[settings.language.preference].name),
            ("theme", True, settings.theme.name),
            (
                "visuals",
                True,
                " · ".join(
                    (settings.visuals.view, settings.visuals.spectrum, settings.visuals.motion)
                ),
            ),
            (
                "mode",
                True,
                "private" if args.private else "offline" if access.offline else "online",
            ),
            ("providers", True, ",".join(access.providers) or "disabled"),
            (
                "remote covers",
                True,
                "enabled"
                if access.covers and settings.artwork.show and not args.no_artwork
                else "disabled",
            ),
            ("lyric cache", True, "enabled" if access.cache else "disabled"),
        ]
    )
    optional.update(("Pango", "Lyric fonts"))
    checks.append(("Pango", available(), "ready" if available() else "unavailable, using fallback"))
    missing: list[str] = []
    if available():
        missing = [
            info.name
            for name, info in LANGUAGES.items()
            if name != "original" and not supported(name, settings.language.font)
        ]
        checks.append(
            (
                "Lyric fonts",
                not missing,
                "missing glyphs for " + ", ".join(missing)
                if missing
                else f"all {len(LANGUAGES) - 1} samples covered",
            )
        )
    width = max(len(name) for name, _, _ in checks)
    failed = warnings = 0
    for name, ok, detail in checks:
        status = "PASS" if ok else "FAIL"
        if not ok and name in optional:
            status = "WARN"
            warnings += 1
        print(f"  [{status}] {name:<{width}}  {detail}")
        failed += int(status == "FAIL")
    summary = f"{failed} check(s) failed" if failed else "All checks passed"
    if warnings:
        summary = f"{failed} failure(s), {warnings} warning(s)"
    print(f"\n{summary}")
    return 0 if failed == 0 else 1


def main(argv: list[str] | None = None) -> int:
    """Application entry point."""
    raw_args = argv if argv is not None else sys.argv[1:]
    if raw_args and raw_args[0] in {"doctor", "integrate", "uninstall", "menu", "placement"}:
        from integrations.commands import desktop_command

        return desktop_command(raw_args)
    args = _parse_args(raw_args)
    if args.list_themes or args.import_theme or args.export_theme:
        themes = ThemeWrapper(
            ThemeFactory(), ASSETS_DIR / "themes", LogManager(CACHE_DIR / "logs", enabled=False)
        )
        try:
            if args.list_themes:
                print("\n".join(themes.names()))
            elif args.import_theme:
                path = args.import_theme.expanduser()
                name = args.theme_alias if args.theme_alias is not None else path.stem
                themes.import_file(path, name)
                print(f"Imported {name}. Try isai --demo --theme {name}")
            else:
                if args.theme:
                    theme = themes.load(args.theme)
                else:
                    selected = (
                        ConfigLoader(
                            CONFIG_DIR, user_config=args.config, preferences=args.preferences
                        )
                        .load()
                        .theme
                    )
                    theme = themes.load(selected.name, selected.accent)
                write_theme(theme, args.export_theme.expanduser())
                print(f"Exported {theme.name} to {args.export_theme}")
        except (OSError, ConfigError) as exc:
            print(f"Theme operation failed: {exc}", file=sys.stderr)
            return 1
        return 0
    if args.export_desktop:
        try:
            export_desktop(args.export_desktop, args.player or "auto")
        except OSError as exc:
            print(f"Desktop export failed: {exc}", file=sys.stderr)
            return 1
        print(f"Created desktop snippets in {args.export_desktop}")
        return 0
    if args.waybar and not args.check:
        try:
            return follow(
                lambda line: print(line, flush=True),
                sys.stdout.fileno(),
                player=args.player or "auto",
            )
        except (KeyboardInterrupt, BrokenPipeError):
            return 0
        except OSError as exc:
            print(f"Waybar player unavailable: {exc}", file=sys.stderr)
            return 1
    if args.lrc:
        try:
            args.local = load_local(args.lrc.expanduser())
        except (OSError, ValueError) as exc:
            print(f"Cannot load LRC file {args.lrc}: {exc}", file=sys.stderr)
            return 1
    if (args.toggle or args.toggle_spectrum) and not args.check:
        try:
            toggle(
                [a for a in raw_args if a not in ("--open", "--toggle", "--toggle-spectrum")],
                spectrum=args.toggle_spectrum,
                open_only=args.open,
            )
            return 0
        except (OSError, subprocess.CalledProcessError) as exc:
            print(f"Widget failed: {exc}", file=sys.stderr)
            return 1
    try:
        settings = ConfigLoader(
            CONFIG_DIR, user_config=args.config, preferences=args.preferences
        ).load()
    except ConfigError as exc:
        print(f"config error: {exc}", file=sys.stderr)
        return 1

    if args.cache_action:
        return manage_cache(
            CACHE_DIR, settings.cache.ttl_days, args.cache_action, args.language, args.yes
        )
    if args.list_providers:
        print("Available:", ", ".join(sorted(available_names())))
        print("Active:", ", ".join(_policy(settings, args).current.providers) or "disabled")
        return 0

    # Own one endpoint throughout onboarding and normal playback.
    if args.widget and not args.check:
        try:
            listener = listen()
        except OSError as exc:
            if exc.errno == errno.EADDRINUSE:
                return 0
            print(f"Widget failed: {exc}", file=sys.stderr)
            return 1
        with listener:
            return _session(args, settings, listener)
    return _session(args, settings, None)


def _session(args: argparse.Namespace, settings: Settings, listener: socket.socket | None) -> int:
    fresh = (
        args.preferences is not None and not args.preferences.exists() and not args.config.exists()
    )
    wallust = fresh and args.widget and not args.theme and palette_path().is_file()
    if args.setup or (
        fresh
        and not (args.check or args.demo or args.private or args.skip_setup)
        and sys.stdin.isatty()
        and sys.stdout.isatty()
    ):
        if not (sys.stdin.isatty() and sys.stdout.isatty()):
            print("Setup requires an interactive terminal", file=sys.stderr)
            return 1
        assert args.preferences is not None
        draft = Welcome.from_settings(settings, fresh=fresh, ui_language=args.ui_language)
        draft.wallust = wallust
        if args.language:
            draft.language = _with_language(settings, args.language).language
        if args.offline:
            draft.online = False
            draft.locked |= {2}
        if args.visualizer is not None:
            draft.visualizer = args.visualizer
            draft.locked |= {3}
        screen = Screen(KittyWrapper(sys.stdout), LogManager(CACHE_DIR / "logs", enabled=False))
        if listener is None:
            accepted = run_setup(screen, draft, args.preferences, standalone=args.setup)
        else:
            accepted = run_setup(
                screen, draft, args.preferences, standalone=args.setup, listener=listener
            )
        if not accepted or args.setup:
            return 0
        # The choices made in setup take precedence over its initial suggestion.
        args.ui_language = None
        args.language = None
        try:
            settings = ConfigLoader(
                CONFIG_DIR, user_config=args.config, preferences=args.preferences
            ).load()
        except ConfigError as exc:
            print(f"config error: {exc}", file=sys.stderr)
            return 1
    log = LogManager(
        CACHE_DIR / "logs",
        level="DEBUG" if args.verbose else "INFO",
        console=False,
        enabled=not args.private and not args.check,
    )

    if (
        (args.widget or args.toggle)
        and not args.theme
        and not args.config.exists()
        and not (args.preferences and args.preferences.exists())
        and palette_path().is_file()
    ):
        args.theme = "wallust"
    if args.theme:
        settings = _with_theme(settings, args.theme)
    if args.language:
        settings = _with_language(settings, args.language)
    settings = _with_visuals(settings, args)
    if args.player:
        from dataclasses import replace

        settings = replace(settings, app=replace(settings.app, player=args.player))
    if args.fps is not None:
        settings = _with_fps(settings, args.fps)

    try:
        validate_settings(settings)
        ThemeWrapper(ThemeFactory(), ASSETS_DIR / "themes", log).load(
            settings.theme.name, settings.theme.accent
        )
    except (ValueError, ConfigError) as exc:
        print(f"config error: {exc}", file=sys.stderr)
        return 1

    if args.check:
        return _check(settings, args)

    try:
        if not sys.stdout.isatty() or not sys.stdin.isatty():
            print("Run inside an interactive terminal.", file=sys.stderr)
            return 1
        root = CompositionRoot(settings, log, args)
        return root.run(listener) if listener is not None else root.run()
    except MusicAestheticError as exc:
        log.error("fatal error", error=str(exc))
        print(f"fatal: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:  # pragma: no cover - last-resort crash report
        log.exception("unhandled exception", exc)
        if args.private:
            print("Private session ended unexpectedly", file=sys.stderr)
            return 1
        report = log.crash_report(exc)
        print(f"crash report written to {report}", file=sys.stderr)
        return 1


def _with_visuals(settings: Settings, args: argparse.Namespace) -> Settings:
    from dataclasses import replace

    v = settings.visuals
    return replace(
        settings,
        app=replace(settings.app, ui_language=args.ui_language or settings.app.ui_language),
        visuals=replace(
            v,
            view=args.view or v.view,
            spectrum=args.spectrum_style or v.spectrum,
            motion=args.motion or v.motion,
            contrast=args.contrast or v.contrast,
            background=args.background or v.background,
        ),
    )


def _with_language(settings: Settings, name: str) -> Settings:
    from dataclasses import replace

    return replace(settings, language=replace(settings.language, preference=name))


def _with_theme(settings: Settings, name: str) -> Settings:
    from dataclasses import replace

    return replace(settings, theme=replace(settings.theme, name=name))


def _with_fps(settings: Settings, fps: int) -> Settings:
    from dataclasses import replace

    return replace(settings, app=replace(settings.app, fps=fps))


if __name__ == "__main__":
    os.environ.setdefault("PYTHONUNBUFFERED", "1")
    sys.exit(main())
