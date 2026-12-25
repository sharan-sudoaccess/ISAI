"""Offline privacy regressions. All files and requests are synthetic."""

import json
from pathlib import Path
from unittest.mock import Mock

import pytest

from cache.keys import KeyBuilder
from config.access import Access, AccessPolicy
from config.loader import ConfigLoader
from config.settings import CacheConfig, Settings, validate_settings
from lyrics.local import load_local, track_path
from main import CompositionRoot, _parse_args, main
from providers.base import SearchResult
from tests.test_accessibility import _text
from tests.test_language_picker import _send
from tests.test_lyrics_wrapper import LRC_BYTES, TRACK, _stub_provider
from tests.test_services import _make_render_service
from utils.errors import ConfigError, NoLyricsError
from utils.log import LogManager


@pytest.fixture(autouse=True)
def isolated(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Mock:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    monkeypatch.setattr("main.CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr("main.USER_CONFIG", tmp_path / "config.yaml")
    monkeypatch.setattr("main.ASSETS_DIR", tmp_path / "config")
    network = Mock(side_effect=AssertionError("Unexpected HTTP request"))
    monkeypatch.setattr("requests.Session.get", network)
    return network


def _app(*flags: str, settings: Settings = Settings()) -> CompositionRoot:
    return CompositionRoot(
        settings, LogManager(Path.home() / "logs", enabled=False), _parse_args(list(flags))
    )


@pytest.mark.parametrize("flag", ["--offline", "--private", "--demo"])
def test_offline_paths(flag: str, isolated: Mock) -> None:
    app = _app(flag)
    wrapper = app._lyrics_wrapper
    with pytest.raises(NoLyricsError):
        wrapper.fetch_lyrics(TRACK)
    assert not list(wrapper.matches(TRACK, lambda: False))
    with pytest.raises(NoLyricsError):
        wrapper.select_match(TRACK, SearchResult("lrclib", "1", "Song", "Artist"), lambda: False)
    assert app._image_wrapper.fetch("https://example.invalid/art") is None
    assert app._image_wrapper.fetch(Path("services/after-hours.png").absolute().as_uri())
    isolated.assert_not_called()
    path = track_path(TRACK)
    path.parent.mkdir(parents=True)
    path.write_bytes(LRC_BYTES)
    assert wrapper.fetch_lyrics(TRACK).source_provider == "local"
    app.cleanup()


def test_private_locks(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    app = _app("--private", "--widget", "--visualizer")
    app._log.child("test").exception("quiet", ValueError())
    app._spectrum.toggle()
    assert not app._spectrum.enabled
    app._policy.apply(Access())
    app._policy.reload(Settings())
    assert app._policy.current.offline and not app._policy.current.cache
    service = _make_render_service()
    service._policy = app._policy
    service._reload_config = lambda: Settings()
    _send(service, monkeypatch, "ol")
    assert service._menu and "Locked" in service._menu.error
    _send(service, monkeypatch, "jjl\rr")
    assert service._policy.current.offline and not service._policy.current.cache
    assert not (tmp_path / "cache").exists() and not (tmp_path / "logs").exists()
    app.cleanup()


def test_cache_flags(tmp_path: Path, isolated: Mock, monkeypatch: pytest.MonkeyPatch) -> None:
    app = _app("--offline")
    app._cache.put_lyrics(TRACK, load_local(Path("services/tamil.lrc")))
    assert app._lyrics_wrapper.fetch_lyrics(TRACK).source_provider == "local"
    app.cleanup()
    (file,) = (tmp_path / "cache/original").glob("*.json")
    before = file.read_bytes()
    app = _app("--private")
    with pytest.raises(NoLyricsError):
        app._lyrics_wrapper.fetch_lyrics(TRACK)
    app.cleanup()
    _stub_provider(monkeypatch, "lrclib")
    app = _app("--no-cache")
    assert app._lyrics_wrapper.fetch_lyrics(TRACK).source_provider == "lrclib"
    assert file.read_bytes() == before
    isolated.assert_not_called()
    app.cleanup()


def test_live_gate_and_priority(monkeypatch: pytest.MonkeyPatch, isolated: Mock) -> None:
    app = _app(settings=Settings(cache=CacheConfig(enabled=False)))
    _stub_provider(monkeypatch, "lrclib")
    _stub_provider(monkeypatch, "kugou")
    wrapper = app._lyrics_wrapper
    app._policy.apply(Access(remote_artwork=False, order=("kugou", "lrclib")))
    assert app._image_wrapper.fetch("https://example.invalid/art") is None
    matches = list(wrapper.matches(TRACK, lambda: False))
    assert [m.provider for m in matches] == ["kugou", "lrclib"]
    assert wrapper.fetch_lyrics(TRACK).source_provider == "kugou"
    assert app._cache.get_lyrics(TRACK)
    app._policy.apply(Access(order=(), cache=False))
    with pytest.raises(NoLyricsError):
        wrapper.select_match(TRACK, matches[0], lambda: False)
    with pytest.raises(NoLyricsError):
        wrapper.fetch_lyrics(TRACK)
    isolated.assert_not_called()
    app.cleanup()


def test_policy_switch_during_download(monkeypatch: pytest.MonkeyPatch) -> None:
    app = _app("--providers", "lrclib")
    _stub_provider(monkeypatch, "lrclib")

    def finish(*args: object) -> bytes:
        app._policy.apply(Access(offline=True))
        return LRC_BYTES

    monkeypatch.setattr("providers.lrclib.LRCLIBProvider.download", finish)
    with pytest.raises(NoLyricsError):
        app._lyrics_wrapper.fetch_lyrics(TRACK)
    assert app._cache.get_lyrics(TRACK) is None
    app.cleanup()


def test_menu_save_cancel_reload(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    service = _make_render_service()
    prefs = tmp_path / "prefs.yaml"
    service._preferences = prefs
    loader = ConfigLoader(Path("config"), None, prefs)
    service._reload_config = loader.load
    _send(service, monkeypatch, "ol")
    assert service._menu and "Paused" in _text(service._build_frame(0))
    _send(service, monkeypatch, "q")
    assert not prefs.exists() and not service._policy.current.offline
    _send(service, monkeypatch, "oljljljj+\r")
    access = service._policy.current
    assert access.offline and not access.cache and not access.remote_artwork
    assert access.order[:2] == ("kugou", "lrclib")
    _send(service, monkeypatch, "s\r/tamil\rr")
    assert service._policy.current == access and loader.load().language.preference == "tamil"
    service._track = TRACK
    _send(service, monkeypatch, "m")
    assert service._matches and "Search providers" not in _text(service._build_frame(0))


def test_session_overrides_stay_temporary(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    service = _make_render_service()
    service._preferences = tmp_path / "prefs.yaml"
    service._policy = AccessPolicy(Settings(), providers=("qq",), no_cache=True, offline=True)
    _send(service, monkeypatch, "ojjjl\r")
    assert service._policy.current.order == ("qq",)
    saved = ConfigLoader(Path("config"), None, service._preferences).load()
    assert (
        saved.cache.enabled
        and not saved.privacy.offline
        and saved.providers == Settings().providers
    )


@pytest.mark.parametrize("order", ["lrclib,lrclib", "unknown", "lrclib,"])
def test_bad_providers(order: str) -> None:
    with pytest.raises(SystemExit):
        _parse_args(["--providers", order])
    with pytest.raises(ConfigError):
        validate_settings(Settings.from_dict({"providers": {"order": order.split(",")}}))


def test_provider_list_and_private_check(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    validate_settings(Settings.from_dict({"providers": {"order": []}}))
    assert main(["--list-providers", "--providers", "QQ,lrclib"]) == 0
    assert "Active: qq, lrclib" in capsys.readouterr().out
    assert main(["--list-providers", "--providers", "none"]) == 0
    assert "Active: disabled" in capsys.readouterr().out
    assert main(["--private", "--check"]) == 0
    output = capsys.readouterr().out
    assert "private" in output and output.count("disabled") >= 3
    assert not (tmp_path / "cache").exists()


def test_cleanup_is_scoped_and_dry_by_default(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "cache"
    folder = root / "tamil"
    folder.mkdir(parents=True)

    def entry(name: str) -> Path:
        return folder / (KeyBuilder().lyrics(name, "0") + ".json")

    old, new, bad = (entry(k) for k in ("old", "new", "bad"))
    old.write_text(json.dumps({"ts": 0, "data": "test"}))
    new.write_text(json.dumps({"ts": 9999999999, "data": "test"}))
    bad.write_text("broken")
    extra = folder / "lyrics_other.json"
    extra.write_text("other")
    original = root / "original"
    original.mkdir()
    other = original / old.name
    other.write_bytes(old.read_bytes())
    link = entry("link")
    link.symlink_to(other)
    (root / "english").symlink_to(original, target_is_directory=True)
    assert main(["--cache-info"]) == 0
    info = capsys.readouterr().out
    assert "Scanned 4" in info and "1 unreadable" in info and old.name not in info
    assert main(["--clear-cache"]) == 0 and "Dry run" in capsys.readouterr().out
    assert main(["--prune-cache", "--language", "tamil"]) == 0 and old.exists()
    assert main(["--prune-cache", "--language", "tamil", "--yes"]) == 0
    assert not old.exists() and new.exists() and bad.exists()
    assert main(["--clear-cache", "--language", "english", "--yes"]) == 0
    assert main(["--clear-cache", "--language", "tamil", "--yes"]) == 0
    assert not new.exists() and not bad.exists()
    assert extra.exists() and other.exists() and link.is_symlink()


@pytest.mark.parametrize(
    "args",
    [
        ["--yes"],
        ["--clear-cache", "--yes", "--check"],
        ["--private", "--clear-cache", "--yes"],
        ["--cache-info", "--yes"],
    ],
)
def test_cleanup_rejects_ambiguous_actions(args: list[str]) -> None:
    with pytest.raises(SystemExit):
        main(args)
