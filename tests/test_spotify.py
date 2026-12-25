"""Tests for the SpotifyWrapper using a fake ``playerctl`` binary."""

import stat
import textwrap
from pathlib import Path

import pytest

from utils.errors import PlayerUnavailableError
from utils.log import LogManager
from wrappers.spotify import SpotifyWrapper


@pytest.fixture()
def fake_playerctl(tmp_path: Path) -> str:
    script = tmp_path / "playerctl"
    script.write_text(
        textwrap.dedent(
            """\
            #!/usr/bin/env bash
            case "$1" in
              metadata)
                printf 'Song Title\\tArtist Name\\tAlbum X\\t180000000\\thttps://art.example/x.jpg\\n';;
              status)
                echo "Playing";;
              position)
                echo "42.5";;
              *)
                echo "no player found" >&2
                exit 1;;
            esac
            """
        ),
        encoding="utf-8",
    )
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return str(script)


@pytest.fixture()
def broken_playerctl(tmp_path: Path) -> str:
    script = tmp_path / "playerctl-broken"
    script.write_text("#!/usr/bin/env bash\nexit 1\n", encoding="utf-8")
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return str(script)


def _log() -> LogManager:
    return LogManager(Path("/tmp/ma_test_logs"), console=False)


def test_get_track(fake_playerctl: str) -> None:
    wrapper = SpotifyWrapper(_log(), playerctl_bin=fake_playerctl)
    track = wrapper.get_track()
    assert track.title == "Song Title"
    assert track.artist == "Artist Name"
    assert track.album == "Album X"
    assert track.duration_ms == 180_000
    assert track.art_url == "https://art.example/x.jpg"


def test_get_playback(fake_playerctl: str) -> None:
    wrapper = SpotifyWrapper(_log(), playerctl_bin=fake_playerctl)
    state = wrapper.get_playback()
    assert state.playing is True
    assert state.position_ms == 42_500


def test_player_available(fake_playerctl: str, broken_playerctl: str) -> None:
    assert SpotifyWrapper(_log(), playerctl_bin=fake_playerctl).player_available() is True
    assert SpotifyWrapper(_log(), playerctl_bin=broken_playerctl).player_available() is False


def test_missing_binary_raises(tmp_path: Path) -> None:
    wrapper = SpotifyWrapper(_log(), playerctl_bin=str(tmp_path / "nope"))
    with pytest.raises(PlayerUnavailableError):
        wrapper.get_track()


def test_player_not_playing_raises(broken_playerctl: str) -> None:
    wrapper = SpotifyWrapper(_log(), playerctl_bin=broken_playerctl)
    with pytest.raises(PlayerUnavailableError):
        wrapper.get_playback()
