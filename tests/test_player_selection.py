"""Player isolation, late metadata and desktop snippets without live players."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from config.loader import ConfigLoader
from lyrics.model import LyricLine, Lyrics
from main import _parse_args, main
from services.artwork import ArtworkService
from services.polling import PollingService
from tests.test_artwork import _FakeImage, _theme
from tests.test_services import _FakeSource, _log, _make_render_service, _playback, _track
from utils.errors import ConfigError
from utils.events import EventType
from wrappers.spotify import SpotifyWrapper
from wrappers.waybar import follow


@pytest.mark.parametrize("bad", ["", "spotify,vlc", "%any", "spotify.*", "foo..bar", "a b"])
def test_player_requires_one_name(tmp_path: Path, bad: str) -> None:
    with pytest.raises(SystemExit):
        _parse_args(["--player", bad])
    config = tmp_path / "config.yaml"
    config.write_text(f"app: {{player: '{bad}'}}")
    with pytest.raises(ConfigError, match="app.player"):
        ConfigLoader(Path("config"), config).load()


def test_config_target_and_override(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    config = tmp_path / "config.yaml"
    config.write_text("app: {player: vlc.instance123}")
    assert ConfigLoader(Path("config"), config).load().app.player == "vlc.instance123"
    monkeypatch.setattr("main.CACHE_DIR", tmp_path)
    main(["--config", str(config), "--check", "--player", "spotify"])
    output = capsys.readouterr().out
    assert any("player " in line and "spotify" in line for line in output.splitlines())
    assert "vlc.instance123" not in output


def test_targeted_desktop_export(tmp_path: Path) -> None:
    target = tmp_path / "desktop"
    assert main(["--export-desktop", str(target), "--player", "spotify"]) == 0
    module = json.loads((target / "waybar.json").read_text())["custom/music-aesthetic"]
    for key in (
        "exec",
        "on-click",
        "on-click-middle",
        "on-click-right",
        "on-scroll-up",
        "on-scroll-down",
    ):
        assert "--player spotify " in module[key]
    assert "--player spotify --toggle" in (target / "music-aesthetic.lua").read_text()
    assert "--player spotify --toggle" in (target / "music-aesthetic.conf").read_text()


def test_targeted_fallback_and_waybar(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    binary = tmp_path / "playerctl"
    binary.write_text("""#!/bin/sh
[ "$1" = "--player" ] && [ "$2" = "spotify" ] || exit 1
shift 2
echo "$1 $2" >> "$calls"
case "$1" in
metadata) printf 'Sample\\tTest\\tAlbum\\t180000000\\t\\n';;
status) echo "Paused";;
position) echo "12.5";;
--follow) printf 'Paused\\tTest\\tSample\\tAlbum\\n';;
esac
""")
    binary.chmod(0o700)
    calls = tmp_path / "calls"
    monkeypatch.setenv("calls", str(calls))
    monkeypatch.setenv("PATH", str(tmp_path))
    source = SpotifyWrapper(_log(), player="spotify")
    assert source.get_track().title == "Sample"
    assert source.get_playback().position_ms == 12500
    for command in ("play-pause", "next", "previous", "seek:23450"):
        source.control(command)
    records: list[str] = []
    assert follow(records.append, player="spotify") == 0
    assert json.loads(records[-1])["class"] == "paused"
    assert calls.read_text().splitlines() == [
        "metadata --format",
        "status ",
        "position ",
        "play-pause ",
        "next ",
        "previous ",
        "position 23.450",
        "--follow metadata",
    ]


def test_late_art_and_duration_keep_selected_lyrics_and_clock() -> None:
    render = _make_render_service()
    bus = render._bus
    service = ArtworkService(
        _FakeImage(),  # type: ignore[arg-type]
        render._theme_wrapper,
        bus,
        _log(),
        _theme(),
        motion="off",
    )
    poll = PollingService(_FakeSource(), bus, _log())
    original = replace(_track(), duration_ms=0)
    paused = _playback(False, 9500)
    poll.accept(original, paused)
    lyrics = Lyrics((LyricLine(1000, "தமிழ்"),), "local")
    bus.publish(EventType.LYRICS_LOADED, (original, lyrics))
    render._drain_events()
    sync = render._sync
    updated = replace(original, duration_ms=20000, album="Album", art_url="mock-cover")
    render._timing.set(updated, 200)
    poll.accept(updated, paused)
    service._process(service._queue.get_nowait())
    poll.accept(updated, paused)
    poll.accept(replace(updated, album="Corrected"), paused)
    render._drain_events()
    assert render._track and render._track.album == "Corrected"
    assert render._delay == 200 and render._clock.position_ms() == 9500
    assert render._lyrics is lyrics and render._sync is sync and sync
    assert render._box_png == b"PNG" and service._queue.empty()
    assert "seek:19999" in render._widget_frame().clicks.values()
    poll.set_unavailable()
    render._drain_events()
    assert not render._track and not render._box_png
