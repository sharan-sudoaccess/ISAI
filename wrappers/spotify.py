"""SpotifyWrapper: MPRIS playback source backed by ``playerctl``.

Runs ``playerctl`` as a subprocess. Never uses the Spotify Web API. A single
metadata call returns title/artist/album/length/art-url; playback state comes
from ``status`` + ``position``.
"""

from __future__ import annotations

import subprocess
from collections.abc import Sequence

from lyrics.model import PlaybackState, Track
from utils.errors import PlayerError, PlayerUnavailableError
from utils.log import LogManager
from utils.mpris import (
    build_playback,
    build_track,
    parse_metadata_line,
    parse_position,
    parse_status,
    player_args,
)
from wrappers.base import SpotifySource

_METADATA_FORMAT = "{{title}}\t{{artist}}\t{{album}}\t{{mpris:length}}\t{{mpris:artUrl}}"


class SpotifyWrapper(SpotifySource):
    """Adapter around the ``playerctl`` CLI (MPRIS over D-Bus)."""

    def __init__(
        self,
        log: LogManager,
        playerctl_bin: str = "playerctl",
        timeout_seconds: float = 1.5,
        player: str = "auto",
    ) -> None:
        self._log = log.child("spotify")
        self._playerctl = playerctl_bin
        self._timeout = timeout_seconds
        self._selection = player_args(player)

    def get_track(self) -> Track:
        """Return the currently loaded track metadata."""
        output = self._run(["metadata", "--format", _METADATA_FORMAT])
        line = output.rstrip("\r\n")
        if not line.strip():
            raise PlayerUnavailableError("no track metadata from player")
        fields = parse_metadata_line(line)
        try:
            micros = float(fields.get("duration_ms", "0"))
            fields["duration_ms"] = str(micros / 1_000_000)  # mpris:length is microseconds
        except (ValueError, OverflowError):
            fields["duration_ms"] = "0"
        return build_track(fields)

    def get_playback(self) -> PlaybackState:
        """Return the current playback state and position (milliseconds)."""
        status = parse_status(self._run(["status"]))
        try:
            position_ms = parse_position(self._run(["position"]))
        except (ValueError, OverflowError) as exc:
            raise PlayerError("invalid player position") from exc
        return build_playback(status, position_ms, None)

    def control(self, command: str) -> None:
        if command.startswith("seek:"):
            self._run(["position", f"{int(command[5:]) / 1000:.3f}"])
            return
        if command not in ("play-pause", "next", "previous"):
            raise ValueError("unsupported transport command")
        self._run([command])

    def player_available(self) -> bool:
        """True when ``playerctl`` is installed and a player is reachable."""
        try:
            self._run(["status"])
            return True
        except (PlayerUnavailableError, PlayerError):
            return False

    def close(self) -> None:
        """No persistent resources to release."""

    # -- internals -------------------------------------------------------------

    def _run(self, args: Sequence[str]) -> str:
        try:
            result = subprocess.run(
                [self._playerctl, *self._selection, *args],
                capture_output=True,
                text=True,
                timeout=self._timeout,
                check=False,
            )
        except FileNotFoundError as exc:
            raise PlayerUnavailableError(
                "playerctl not found; install it with: sudo apt install playerctl"
            ) from exc
        except subprocess.TimeoutExpired as exc:
            raise PlayerError(f"playerctl timed out after {self._timeout}s") from exc
        if result.returncode != 0:
            raise PlayerUnavailableError(
                result.stderr.strip() or f"playerctl exited with code {result.returncode}"
            )
        return result.stdout
