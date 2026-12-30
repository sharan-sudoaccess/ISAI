"""Exercise setup transactions with private paths and no desktop or network access."""

import json
import shutil
import subprocess
from pathlib import Path
from unittest.mock import Mock

import pytest

import integrations.desktop_setup as setup
from main import main
from wrappers.desktop import export_desktop


@pytest.fixture()
def app(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> setup.Installation:
    target = setup.Installation(tmp_path / "test prefix")
    monkeypatch.setattr(setup, "check_tools", Mock())
    monkeypatch.setattr(setup, "verify", Mock())
    monkeypatch.setattr(setup, "reload_desktop", Mock())

    def make_env(env: Path, package: Path) -> None:
        assert env == target.env and package == setup.ROOT
        target.binary.parent.mkdir()
        target.binary.write_text("mock launcher")

    def launch(args: list[str], *, check: bool) -> None:
        assert check and args[0] == str(target.binary)
        if args[1] == "--export-desktop":
            export_desktop(Path(args[2]))
        else:
            assert args[1:] == ["--check"]

    monkeypatch.setattr(setup, "create_env", make_env)
    monkeypatch.setattr(subprocess, "run", launch)
    return target


@pytest.fixture()
def configs(tmp_path: Path) -> list[Path]:
    files = [tmp_path / name for name in ("host.lua", "bar.jsonc", "style.css")]
    files[0].write_text("-- original\n")
    files[1].write_text('{/* comment */ "modules-right":["clock",],}')
    files[2].write_text("/* custom css */\n")
    files[2].chmod(0o640)
    link = tmp_path / "style-link"
    link.symlink_to(files[2])
    return [files[0], files[1], link]


def test_portable_install_keeps_personal_lyrics(app: setup.Installation) -> None:
    lyrics = app.base / "lyrics" / "example.lrc"
    lyrics.parent.mkdir(parents=True)
    lyrics.write_bytes(b"personal")
    app.install([], setup.ROOT, check=True, reload=True)
    assert not app.state.exists() and not app.command.exists()
    for _ in range(2):
        app.install([], setup.ROOT, check=False, reload=True)
        assert app.command.is_symlink() and not app.snippets.exists()
        with pytest.raises(ValueError, match="Already exists"):
            app.install([], setup.ROOT, check=False, reload=True)
        app.uninstall(check=True, reload=True)
        assert app.command.exists()
        app.uninstall(check=False, reload=True)
        assert lyrics.read_bytes() == b"personal"
        assert not app.active.exists() and not app.env.exists() and not app.command.is_symlink()
    assert isinstance(setup.verify, Mock) and not setup.verify.called
    assert isinstance(setup.reload_desktop, Mock) and not setup.reload_desktop.called


def test_preflight_rejects_incompatible_layout(
    app: setup.Installation, configs: list[Path]
) -> None:
    configs[1].write_text("{}")
    with pytest.raises(ValueError, match="modules-right"):
        app.install(configs, setup.ROOT, check=True, reload=False)
    assert not app.state.exists() and not app.env.exists()


def test_desktop_preserves_links_edits_and_originals(
    app: setup.Installation, configs: list[Path]
) -> None:
    originals = [p.read_bytes() for p in configs]
    app.install(configs, setup.ROOT, check=False, reload=False)
    assert configs[-1].is_symlink() and configs[-1].stat().st_mode & 0o777 == 0o640
    with pytest.raises(ValueError, match="includes desktop"):
        app.uninstall(check=False, reload=False, standalone=True)
    for path in (*configs, app.snippets / "waybar.json"):
        saved = path.read_bytes()
        path.write_bytes(saved + b"edited")
        with pytest.raises(ValueError, match="changed|Edited"):
            app.uninstall(check=False, reload=False)
        assert path.read_bytes() == saved + b"edited"
        assert app.command.exists() and app.active.exists()
        path.write_bytes(saved)
    app.uninstall(check=False, reload=False)
    assert configs[-1].is_symlink() and configs[-1].stat().st_mode & 0o777 == 0o640
    assert [p.read_bytes() for p in configs] == originals
    assert isinstance(setup.reload_desktop, Mock) and not setup.reload_desktop.called


def test_failure_after_edits_rolls_back(
    app: setup.Installation, configs: list[Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    originals = [p.read_bytes() for p in configs]
    monkeypatch.setattr(setup, "verify", Mock(side_effect=[None, ValueError("validation")]))
    with pytest.raises(ValueError, match="validation"):
        app.install(configs, setup.ROOT, check=False, reload=True)
    assert [p.read_bytes() for p in configs] == originals
    assert not app.command.is_symlink() and not app.active.exists() and not app.base.exists()


def test_failed_uninstall_preserves_installation(
    app: setup.Installation, configs: list[Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    app.install(configs, setup.ROOT, check=False, reload=False)
    installed = [p.read_bytes() for p in configs]
    monkeypatch.setattr(setup, "verify", Mock(side_effect=ValueError("validation")))
    with pytest.raises(ValueError, match="validation"):
        app.uninstall(check=False, reload=True)
    assert [p.read_bytes() for p in configs] == installed
    assert app.command.exists() and app.active.exists()


def test_legacy_install_record(app: setup.Installation, configs: list[Path]) -> None:
    originals = [p.read_bytes() for p in configs]
    app.install(configs, setup.ROOT, check=False, reload=False)
    backup = Path(json.loads(app.active.read_text()))
    shutil.rmtree(backup / "export")
    app.uninstall(check=False, reload=False)
    assert [p.read_bytes() for p in configs] == originals


def test_partial_install_refuses_concurrent_edits(
    app: setup.Installation, configs: list[Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    original = configs[0].read_bytes()
    write = setup.write

    def edit_after_first(path: Path, data: bytes) -> None:
        write(path, data)
        if path == configs[0]:
            configs[1].write_text("edited elsewhere")

    monkeypatch.setattr(setup, "write", edit_after_first)
    with pytest.raises(ValueError, match="changed during setup"):
        app.install(configs, setup.ROOT, check=False, reload=False)
    assert configs[0].read_bytes() == original and configs[1].read_text() == "edited elsewhere"
    assert not app.active.exists() and not app.command.is_symlink()


def test_failed_env_does_not_remove_existing_data(
    app: setup.Installation, monkeypatch: pytest.MonkeyPatch
) -> None:
    app.base.mkdir(parents=True)
    marker = app.base / "user-file"
    marker.write_text("keep")
    monkeypatch.setattr(setup, "create_env", Mock(side_effect=OSError("no space")))
    with pytest.raises(OSError, match="no space"):
        app.install([], setup.ROOT, check=False, reload=False)
    assert marker.read_text() == "keep" and not app.env.exists() and not app.active.exists()


def test_check_distinguishes_optional_and_required_binaries(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("main.CACHE_DIR", tmp_path)
    monkeypatch.setenv("PATH", str(tmp_path))
    args = ["--config", str(tmp_path / "missing.yaml"), "--check"]
    assert main(args) == 0
    assert "[WARN] playerctl" in capsys.readouterr().out
    assert main([*args, "--playerctl"]) == 1
    assert "[FAIL] playerctl" in capsys.readouterr().out
    assert main([*args, "--toggle"]) == 1
    assert "[FAIL] kitty" in capsys.readouterr().out


@pytest.mark.parametrize("legacy", [True, False], ids=["jakoolit", "kooldots"])
@pytest.mark.parametrize("bar", [True, False])
def test_dotfile_integration(
    app: setup.Installation, tmp_path: Path, legacy: bool, bar: bool
) -> None:
    config = tmp_path / "Other user's settings"
    hypr = config / "hypr"
    user = hypr / "UserConfigs"
    user.mkdir(parents=True)
    if legacy:
        root = hypr / "hyprland.conf"
        root.write_text("source= $UserConfigs/UserKeybinds.conf # persistent\n")
        host = user / "UserKeybinds.conf"
        host.write_text("# my keys\n")
        waybar = config / "waybar"
    else:
        root = hypr / "hyprland.lua"
        root.write_text('load_module("user_overrides")\n')
        (hypr / "lua").mkdir()
        (hypr / "lua/user_overrides.lua").write_text('local list={"user_keybinds.lua"}\n')
        host = user / "user_keybinds.lua"
        host.write_text("-- my keys\n")
        waybar = hypr / "waybar"
    original = root.read_bytes()
    layout = waybar / "config"
    style = waybar / "style.css"
    if bar:
        (waybar / "configs").mkdir(parents=True)
        active = waybar / "configs/TOP-Default"
        active.write_text('/* Test */ {"include":["UserModules",],"modules-right":["clock",],}')
        layout.symlink_to(Path("configs/TOP-Default"))
        style.write_text("/* personal */")
    selected, paths = setup.desktop_paths(config, waybar=bar)
    assert selected == root and paths == ([host, layout, style] if bar else [host])
    before = [p.read_bytes() for p in paths]
    app.root = selected
    app.install(paths, setup.ROOT, check=True, reload=False)
    assert before == [p.read_bytes() for p in paths]
    app.install(paths, setup.ROOT, check=False, reload=False)
    assert root.read_bytes() == original
    assert ("isai.conf" if legacy else "isai.lua") in host.read_text()
    if not legacy:
        assert "window.pin" not in (app.snippets / "isai.lua").read_text()
    if bar:
        assert layout.is_symlink() and setup.MODULE in layout.read_text()
    else:
        assert not waybar.exists()
    app.root = tmp_path / "wrong.lua"
    app.uninstall(check=False, reload=False)
    assert isinstance(setup.verify, Mock)
    assert all(c.args == (selected,) for c in setup.verify.call_args_list)
    assert before == [p.read_bytes() for p in paths]
    assert not app.snippets.exists()


def test_ambiguous_and_custom_paths(tmp_path: Path) -> None:
    folder = tmp_path / "hypr"
    folder.mkdir()
    with pytest.raises(ValueError, match="standalone"):
        setup.desktop_paths(tmp_path)
    lua = folder / "hyprland.lua"
    lua.touch()
    (folder / "hyprland.conf").touch()
    with pytest.raises(ValueError, match="--hypr-config"):
        setup.desktop_paths(tmp_path)
    with pytest.raises(ValueError, match="no-waybar"):
        setup.desktop_paths(tmp_path, root=lua)
    waybar = tmp_path / "waybar"
    waybar.mkdir()
    layout = waybar / "config.jsonc"
    layout.touch()
    host = folder / "local.lua"
    assert setup.desktop_paths(tmp_path, root=lua, lua_host=host) == (
        lua,
        [host, layout, waybar / "style.css"],
    )
    assert setup.desktop_paths(tmp_path, root=lua, waybar=False) == (lua, [lua])


@pytest.mark.parametrize(
    ("os_id", "family", "manager"),
    [
        ("arch", "arch", "pacman"),
        ("fedora", "fedora", "dnf"),
        ("ubuntu", "ubuntu", "apt"),
        ("derivative", "arch", "pacman"),
        ("derivative", "ubuntu", "apt"),
        ("derivative", "fedora", "dnf"),
    ],
)
def test_package_hints(tmp_path: Path, os_id: str, family: str, manager: str) -> None:
    path = tmp_path / "os-release"
    path.write_text(f'ID={os_id}\nID_LIKE="other {family}"\n')
    assert setup.distro(path) == family
    assert setup.PACKAGES[family].startswith(manager + " ")
    assert "kitty" in setup.PACKAGES[family] and "playerctl" in setup.PACKAGES[family]


def test_no_waybar_never_signals_bar(monkeypatch: pytest.MonkeyPatch) -> None:
    launch = Mock()
    monkeypatch.setattr(subprocess, "run", launch)
    monkeypatch.setenv("HYPRLAND_INSTANCE_SIGNATURE", "test")
    setup.reload_desktop(False)
    launch.assert_called_once_with(["hyprctl", "reload"], check=True, timeout=10)


def test_unsupported_validator_never_launches_compositor(monkeypatch: pytest.MonkeyPatch) -> None:
    launch = Mock(return_value=Mock(stdout="Hyprland", stderr=""))
    monkeypatch.setattr(subprocess, "run", launch)
    with pytest.raises(ValueError, match="standalone"):
        setup.verify(Path("test.conf"))
    assert launch.call_count == 1 and launch.call_args.args[0] == ["Hyprland", "--help"]


def test_xdg_paths_and_palettes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from config.paths import config_home, user_dir
    from lyrics.local import track_path
    from tests.test_lyrics_wrapper import TRACK
    from theme.wallust import palette_path

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", "relative")
    monkeypatch.delenv("ISAI_PALETTE", raising=False)
    monkeypatch.delenv("MUSIC_AESTHETIC_PALETTE", raising=False)
    assert config_home() == tmp_path / ".config"
    for key in ("CONFIG", "CACHE", "DATA"):
        monkeypatch.setenv("XDG_" + key + "_HOME", str(tmp_path / key))
    assert setup.config_root() == config_home() == tmp_path / "CONFIG"
    assert track_path(TRACK).parent == tmp_path / "DATA/isai/lyrics"
    assert user_dir("XDG_CACHE_HOME", ".cache") == tmp_path / "CACHE"
    current = config_home() / "hypr/UserConfigs/kitty-themes/01-Wallust.conf"
    current.parent.mkdir(parents=True)
    current.touch()
    assert palette_path() == current
    monkeypatch.setenv("ISAI_PALETTE", str(tmp_path / "manual.conf"))
    assert palette_path() == tmp_path / "manual.conf"


def test_isai_prefers_new_files_and_reads_previous_profile(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from config.paths import app_dir
    from lyrics.local import track_path
    from tests.test_lyrics_wrapper import TRACK
    from theme.wallust import palette_path

    assert app_dir(tmp_path) == tmp_path / "isai"
    previous = tmp_path / "music-aesthetic"
    previous.mkdir()
    assert app_dir(tmp_path) == previous
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    current = track_path(TRACK, "tamil")
    old = previous / "lyrics" / current.name
    old.parent.mkdir()
    old.touch()
    current.parent.mkdir(parents=True)
    assert app_dir(tmp_path) == tmp_path / "isai"
    assert track_path(TRACK, "tamil") == old
    current.touch()
    assert track_path(TRACK, "tamil") == current
    monkeypatch.delenv("ISAI_PALETTE", raising=False)
    monkeypatch.setenv("MUSIC_AESTHETIC_PALETTE", str(previous / "colors"))
    assert palette_path() == previous / "colors"
    monkeypatch.setenv("ISAI_PALETTE", str(tmp_path / "new"))
    assert palette_path() == tmp_path / "new"


def test_isai_recognizes_previous_install_and_protects_unrelated_command(tmp_path: Path) -> None:
    state = tmp_path / "state/music-aesthetic"
    backup = state / "test"
    backup.mkdir(parents=True)
    (backup / "paths.json").write_text("[]")
    (state / "installed.json").write_text(json.dumps(str(backup)))
    app = setup.Installation(tmp_path)
    assert app.binary == tmp_path / "share/music-aesthetic/venv/bin/music-aesthetic"
    app.command.parent.mkdir()
    app.binary.parent.mkdir(parents=True)
    app.binary.touch()
    app.command.symlink_to(app.binary)
    other = tmp_path / "bin/isai"
    other.symlink_to(tmp_path / "unrelated")
    with pytest.raises(ValueError, match="already installed"):
        app.install([], setup.ROOT, check=True, reload=False)
    app.uninstall(check=True, reload=False)
    assert app.command.exists()
    app.uninstall(check=False, reload=False)
    assert other.is_symlink() and not app.command.is_symlink()
    assert setup.Installation(tmp_path).command == other


def test_isai_refuses_duplicate_widget() -> None:
    with pytest.raises(ValueError, match="already references"):
        setup.waybar_config(
            '{"modules-right":["custom/music-aesthetic"]}',
            (setup.ROOT / "integrations/waybar.json").read_text(),
        )


def test_attach_rollback_keeps_standalone_install(
    app: setup.Installation, configs: list[Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(setup, "PREFIX", app.command.parent.parent)
    app.install([], setup.ROOT, check=False, reload=False)
    before = [p.read_bytes() for p in configs]
    record = app.active.read_bytes()
    monkeypatch.setattr(setup, "verify", Mock(side_effect=[None, ValueError("bad rule")]))
    with pytest.raises(ValueError, match="bad rule"):
        app.install(configs, setup.ROOT, check=False, reload=False, attach=True)
    assert app.active.read_bytes() == record
    assert [p.read_bytes() for p in configs] == before
    assert app.command.read_text() == "mock launcher" and not app.snippets.exists()
    app.uninstall(check=False, reload=False, standalone=True)
