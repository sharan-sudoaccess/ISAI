import json
import os
from pathlib import Path
from unittest.mock import patch

import pytest

from renderer.widget import widget_frame
from theme.factory import ThemeFactory
from theme.wallust import apply_wallust
from utils.errors import ConfigError
from wrappers.widget import listen, toggle


def test_preview_uses_managed_window_class(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("WAYLAND_DISPLAY", tmp_path.name)
    monkeypatch.delenv("HYPRLAND_INSTANCE_SIGNATURE", raising=False)
    monkeypatch.setattr("sys.prefix", str(tmp_path / ".venv"))

    def launched_class() -> str:
        with patch("wrappers.widget.subprocess.run") as launch:
            toggle(["--demo"])
        command: list[str] = launch.call_args.args[0]
        return command[command.index("--class") + 1]

    assert launched_class() == "isai"
    for name in ("music-aesthetic", "isai"):
        record = tmp_path / ".local" / "state" / name / "installed.json"
        record.parent.mkdir(parents=True)
        record.write_text('"backup"')
        if name == "music-aesthetic":
            assert launched_class() == "isai"  # Standalone install without rules
        rule = tmp_path / ".local" / "share" / name / "desktop" / f"{name}.lua"
        rule.parent.mkdir(parents=True)
        rule.touch()
        assert launched_class() == name


def test_toggle_only_closes_own_widget(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("HYPRLAND_INSTANCE_SIGNATURE", raising=False)
    monkeypatch.setenv("WAYLAND_DISPLAY", f"test-{os.getpid()}")
    with patch("wrappers.widget.subprocess.run") as launch:
        toggle(["--demo"])
        assert launch.call_args.args[0][-2:] == ["--widget", "--demo"]
        with listen() as listener:
            toggle([])
            assert listener.recv(16) == b"quit"
        launch.assert_called_once()


@pytest.mark.parametrize("width,height", [(1, 1), (26, 8), (28, 12), (56, 24), (100, 30)])
def test_widget_layout(width: int, height: int) -> None:
    frame = widget_frame(
        width,
        height,
        ThemeFactory().default(),
        "Title",
        "Artist",
        ["First", "Current", "Last"],
        1,
        False,
        34000,
        90000,
        "",
        b"png",
        None,
    )
    rows = ["".join(c.char for c in row if c) for row in frame.cells]
    assert len(rows) == height and all(len(row) == width for row in rows)
    if height > 1:
        assert "Current" in "".join(rows)
    if height >= 12:
        assert "PAUSED" in rows[1]
        assert "00:34" in rows[-4] and "01:30" in rows[-4]
    assert (frame.artwork_placement is not None) == (width >= 40 and height >= 18)


def test_palette(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "palette.conf"
    monkeypatch.setenv("ISAI_PALETTE", str(path))
    path.write_text("background #101010\nforeground #aaaaaa\ncolor14 #ff7755\n")
    theme = ThemeFactory().default()
    assert apply_wallust(theme, None).palette.accent == "#ff7755"
    assert apply_wallust(theme, "#112233").palette.glow == "#112233"
    path.write_text("incomplete")
    with pytest.raises(ConfigError):
        apply_wallust(theme, None)


def test_waybar_toggle() -> None:
    config = json.loads(Path("integrations/waybar.json").read_text())
    assert config["custom/isai"]["on-click"] == "isai --toggle"


def test_motion_preserves_line_order_and_color() -> None:
    theme = ThemeFactory().default()
    lines = ["alpha", "bravo", "charlie", "delta", "echo"]

    def sample(slide: float) -> tuple[int, str | None]:
        frame = widget_frame(
            62,
            28,
            theme,
            "Title",
            "Artist",
            lines,
            2,
            True,
            4000,
            20000,
            "",
            b"cover",
            None,
            accent="#ff9966",
            slide=slide,
        )
        rows = ["".join(c.char for c in row if c) for row in frame.cells]
        row = next(i for i, text in enumerate(rows) if "charlie" in text)
        assert "bravo" in rows[row - 2]
        cell = frame.cells[row][rows[row].index("charlie")]
        assert cell
        return row, cell.style.fg

    first, mid, last = (sample(t) for t in (0.0, 0.5, 1.0))
    assert first[0] == mid[0] + 1 == last[0] + 2
    assert len({first[1], mid[1], last[1]}) == 3
    assert last[1] == "#ff9966"


@pytest.mark.parametrize("dimensions", [(40, 18), (62, 28), (86, 22), (120, 36), (180, 54)])
def test_cover_and_text_never_overlap(dimensions: tuple[int, int]) -> None:
    width, height = dimensions
    for ratio in (1.4, 2.0, 2.5):
        frame = widget_frame(
            width,
            height,
            ThemeFactory().default(),
            "Long title " * 6,
            "Artist",
            ["Lyric " * 22] * 20,
            10,
            True,
            100,
            200,
            "",
            b"cover",
            None,
            album="Album",
            slide=0.5,
            cell_ratio=ratio,
        )
        cover = frame.artwork_placement
        assert cover
        assert abs(cover.width_cells - cover.height_cells * ratio) <= 0.5
        if width >= 62 and height >= 28:
            assert cover.width_cells > 10
        for row in frame.cells[cover.y : cover.y + cover.height_cells]:
            assert all(c and c.char == " " for c in row[cover.x : cover.x + cover.width_cells])
        assert "PLAYING" in "".join(c.char for c in frame.cells[1] if c)


def test_spectrum_and_transport_hints_fit_compact_view() -> None:
    for width in range(28, 90):
        frame = widget_frame(
            width,
            28,
            ThemeFactory().default(),
            "Test",
            "Artist",
            ["Caption"],
            0,
            True,
            100,
            200,
            "",
            b"png",
            None,
            album="Album",
            levels=(100,) * 32,
        )
        rows = ["".join(c.char for c in row if c) for row in frame.cells]
        assert "PLAYING" in rows[1]
        assert "Caption" in "".join(rows)
        assert "█" in "".join(rows)
        assert "space pause" in rows[-2] and "v" in rows[-2] and "q" in rows[-2]
