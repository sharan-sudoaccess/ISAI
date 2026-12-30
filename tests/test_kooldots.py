"""Offline desktop checks. Never query the user's compositor or start a player."""

import json
from pathlib import Path
from unittest.mock import Mock

import pytest

import integrations.desktop_setup as setup
from main import main
from wrappers import hyprland, widget


@pytest.mark.parametrize(
    "binding",
    [
        'bind("ALT SUPER", "m", exec_cmd("other"))',
        'hl.bind("SUPER + ALT + M", action)',
        "bindd = SUPER ALT, M, Other action, exec, other",
    ],
)
def test_binding_detection(tmp_path: Path, binding: str) -> None:
    host = tmp_path / "user_keybinds.lua"
    root = tmp_path / "hyprland.lua"
    root.write_text("-- " + binding + "\n")
    host.write_text('bind("SUPER ALT", "P", other)')
    setup.check_bindings(root, host, True)
    with pytest.raises(ValueError, match="already bound"):
        setup.check_bindings(root, host, False)
    host.write_text(binding)
    with pytest.raises(ValueError, match="already bound"):
        setup.check_bindings(root, host, True)


@pytest.mark.parametrize("existing", ["mpris", "custom/playerctl", "mpris#spotify"])
def test_existing_title_keeps_only_lyrics_button(existing: str) -> None:
    original = {"modules-left": [existing], "modules-right": ["clock"]}
    module = (setup.ROOT / "integrations/waybar.json").read_text()
    bar = json.loads(setup.waybar_config(json.dumps(original), module))
    assert bar["modules-left"] == [existing]
    assert bar["modules-right"] == [setup.MODULE, "clock"]
    assert bar[setup.MODULE]["on-click"].endswith("--toggle")
    assert "exec" not in bar[setup.MODULE]


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("debian", "debian"),
        ("linuxmint", "ubuntu"),
        ("zorin", "ubuntu"),
        ("opensuse-tumbleweed", "opensuse"),
        ("endeavouros", "arch"),
    ],
)
def test_package_hints(tmp_path: Path, name: str, expected: str) -> None:
    os_release = tmp_path / "os-release"
    os_release.write_text(f'ID={name}\nID_LIKE="arch"')
    assert setup.distro(os_release) == expected


def test_visible_output_and_fullscreen() -> None:
    screens = [
        dict(id=0, name="HDMI-1", focused=True, activeWorkspace={"id": 1}),
        dict(id=1, name="DP-1", focused=False, activeWorkspace={"id": 2}),
    ]
    movie = {"monitor": 0, "workspace": {"id": 1}, "fullscreen": 2}
    assert hyprland.visibility(screens, [movie]) == "fullscreen"
    assert hyprland.visibility(screens, [movie], "DP-1") == "visible"
    assert hyprland.visibility(screens, [movie], "disconnected") == "fullscreen"
    assert hyprland.visibility(screens, [dict(movie, fullscreen=1)]) == "visible"
    window = {"class": "isai", "mapped": True, "monitor": 1, "workspace": {"id": 3}}
    assert hyprland.visibility(screens, [movie, window]) == "hidden"
    assert hyprland.visibility(screens, [movie, dict(window, pinned=True)]) == "visible"


def test_save_rotated_scaled_monitor(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    screen = dict(id=1, name="DP-1", width=2400, height=1200, x=-800, y=10, scale=1.5, transform=1)
    window = {
        "class": "isai",
        "mapped": True,
        "monitor": 1,
        "floating": True,
        "size": [400, 800],
        "at": [-720, 170],
    }
    monkeypatch.setattr(
        hyprland, "_read", lambda source: [screen if source == "monitors" else window]
    )
    assert main(["placement", "--pin", "--opacity", "85"]) == 0
    assert hyprland.placement_file().read_text().split() == [
        "DP-1",
        "0.10000",
        "0.10000",
        "0.50000",
        "0.50000",
        "1",
        "85",
    ]
    window["at"] = [-110, 170]
    assert main(["placement"]) == 1
    assert hyprland.monitor_name() == "DP-1"
    assert main(["placement", "--reset"]) == 0
    assert not hyprland.placement_file().exists()


@pytest.mark.parametrize("state", ["fullscreen", "unknown"])
def test_no_unexpected_window(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, state: str) -> None:
    monkeypatch.setenv("WAYLAND_DISPLAY", tmp_path.name)
    monkeypatch.setattr(hyprland, "display_state", lambda: state)
    launch = Mock()
    monkeypatch.setattr("wrappers.widget.subprocess.run", launch)
    with pytest.raises(OSError, match="blocked"):
        widget.toggle([])
    launch.assert_not_called()
    with widget.listen() as listener:
        widget.toggle([], open_only=True)
        assert listener.recv(16) == b"ping"
        widget.toggle([])
        assert listener.recv(16) == b"quit"
    assert main(["--open", "--demo", "--allow-fullscreen", "--idle-close", "10"]) == 0
    args = launch.call_args.args[0]
    assert "--open" not in args and "--widget" in args and "--idle-close" in args
