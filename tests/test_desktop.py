import json
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from wrappers.desktop import export_desktop
from wrappers.waybar import follow, status_record
from wrappers.widget import listen, toggle


def test_follow_player_changes(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    binary = tmp_path / "playerctl"
    binary.write_text("""#!/bin/sh
printf 'Playing\\tTest & Co\\tTitle <1>\\tAlbum\\nPaused\\tExample\\tTitle\\t\\n\\n'
""")
    binary.chmod(0o700)
    monkeypatch.setenv("PATH", str(tmp_path))
    output: list[str] = []
    assert follow(output.append) == 0
    records = [json.loads(line) for line in output]
    assert [r["class"] for r in records] == ["idle", "playing", "paused", "idle"]
    assert "Test &amp; Co — Title &lt;1&gt;" in records[1]["text"]
    assert "Album" in records[1]["tooltip"]


def test_invalid_metadata_is_idle() -> None:
    assert status_record("invalid")["class"] == "idle"
    assert status_record("Stopped\tTest\tSong\tAlbum")["class"] == "idle"


def test_export_keeps_existing_files(tmp_path: Path) -> None:
    target = tmp_path / "snippets"
    export_desktop(target)
    config = json.loads((target / "waybar.json").read_text())["custom/isai"]
    assert config["exec"].endswith("--waybar")
    assert sys.executable in config["on-click"]
    assert config["on-click-middle"].endswith("--toggle-spectrum")
    assert "window.pin" in (target / "isai.lua").read_text()
    with pytest.raises(FileExistsError):
        export_desktop(target)


def test_spectrum_command(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("HYPRLAND_INSTANCE_SIGNATURE", raising=False)
    monkeypatch.setenv("WAYLAND_DISPLAY", tmp_path.name)
    with patch("wrappers.widget.subprocess.run") as launch:
        with listen() as listener:
            toggle([], spectrum=True)
            assert listener.recv(16) == b"spectrum"
            launch.assert_not_called()
        toggle([], spectrum=True)
        assert "--visualizer" in launch.call_args.args[0]


def test_waybar_disconnect_while_idle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import os

    binary = tmp_path / "playerctl"
    binary.write_text("#!/bin/sh\nexec /bin/sleep 4\n")
    binary.chmod(0o700)
    monkeypatch.setenv("PATH", str(tmp_path))
    reader, writer = os.pipe()
    os.close(reader)
    try:
        import time

        start = time.monotonic()
        assert follow(lambda line: None, writer) == 0
        assert time.monotonic() - start < 2
    finally:
        os.close(writer)
