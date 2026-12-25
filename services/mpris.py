"""Use one session bus connection for MPRIS status, position and transport."""

from __future__ import annotations

import asyncio
import queue
import threading
from typing import Any

from dbus_fast import Message, MessageType
from dbus_fast.aio import MessageBus

from lyrics.model import PlaybackState, Track
from services.polling import PollingService
from utils.errors import PlayerError
from utils.log import LogManager
from utils.mpris import build_playback, make_track_id

_DBUS = "org.freedesktop.DBus"
_PLAYER = "org.mpris.MediaPlayer2.Player"
_PREFIX = "org.mpris.MediaPlayer2."
_PATH = "/org/mpris/MediaPlayer2"
_PROPS = "org.freedesktop.DBus.Properties"
_CONTROLS = {"play-pause": "PlayPause", "next": "Next", "previous": "Previous"}


def snapshot(props: dict[str, Any]) -> tuple[Track, PlaybackState, str]:
    """Convert MPRIS properties with unwrapped metadata to local units."""
    meta = props.get("Metadata", {})
    title = str(meta.get("xesam:title", "")).strip()
    artists = meta.get("xesam:artist", [])
    artist = ", ".join(artists) if isinstance(artists, list) else str(artists)
    track = Track(
        make_track_id(title, artist),
        title,
        artist,
        str(meta.get("xesam:album", "")),
        max(0, int(meta.get("mpris:length", 0)) // 1000),
        meta.get("mpris:artUrl") or None,
    )
    position = max(0, int(props.get("Position", 0)) // 1000)
    state = build_playback(str(props.get("PlaybackStatus", "Stopped")), position, track.track_id)
    return track, state, str(meta.get("mpris:trackid", ""))


class MprisService:
    def __init__(
        self,
        poller: PollingService,
        commands: queue.Queue[str],
        log: LogManager,
        *,
        player: str = "auto",
    ) -> None:
        self._poller = poller
        self._commands = commands
        self._log = log.child("mpris")
        self._target = "" if player == "auto" else _PREFIX + player
        self._owner = ""
        self._player = ""
        self._path = ""
        self._seeked = False
        self._refresh = True
        self._discover = True

    def run(self, stop: threading.Event) -> None:
        try:
            asyncio.run(self._serve(stop))
        except Exception as exc:
            self._log.warning("D-Bus unavailable, using playerctl", error=str(exc))
            self._poller.run(stop)

    async def _call(
        self,
        destination: str,
        interface: str,
        member: str,
        signature: str = "",
        body: list[Any] | None = None,
    ) -> list[Any]:
        path = "/org/freedesktop/DBus" if destination == _DBUS else _PATH
        message = Message(
            destination=destination,
            path=path,
            interface=interface,
            member=member,
            signature=signature,
            body=body or [],
        )
        reply = await asyncio.wait_for(self._bus.call(message), 1.5)
        if reply.message_type == MessageType.ERROR:
            raise PlayerError(f"{member} failed ({reply.error_name})")
        return reply.body

    def _signal(self, message: Message) -> None:
        if message.message_type != MessageType.SIGNAL:
            return
        if message.sender == _DBUS and message.member == "NameOwnerChanged":
            if self._matches(message.body[0]):
                self._discover = True
            return
        if not self._owner or message.sender != self._owner or message.path != _PATH:
            return
        if message.interface == _PLAYER and message.member == "Seeked":
            self._seeked = True
            self._refresh = True
        elif message.interface == _PROPS and message.member == "PropertiesChanged":
            self._refresh = True

    def _matches(self, name: str) -> bool:
        if not self._target:
            return name.startswith(_PREFIX)
        return name == self._target or name.startswith(self._target + ".")

    async def _select(self) -> None:
        self._discover = False
        names = (await self._call(_DBUS, _DBUS, "ListNames"))[0]
        players = [name for name in names if self._matches(name)]
        player = self._player if self._player in players else next(iter(players), "")
        if self._target in players:
            player = self._target
        owner = ""
        if player:
            try:
                owner = (await self._call(_DBUS, _DBUS, "GetNameOwner", "s", [player]))[0]
            except PlayerError:
                # The player exited between ListNames and GetNameOwner.
                self._discover = True
                player = ""
        if (self._player, self._owner) != (player, owner):
            # Use the unique bus name for reads, commands and signal filtering.
            # A replacement process may acquire the same public name immediately.
            self._player, self._owner = player, owner
            self._path = ""
            self._seeked = False
            self._refresh = True
            self._poller.set_unavailable()
            while True:
                try:
                    self._commands.get_nowait()
                except queue.Empty:
                    break

    async def _read(self) -> None:
        self._refresh = False
        seeked, self._seeked = self._seeked, False
        raw = (await self._call(self._owner, _PROPS, "GetAll", "s", [_PLAYER]))[0]
        props = {k: v.value for k, v in raw.items()}
        props["Metadata"] = {k: v.value for k, v in props.get("Metadata", {}).items()}
        track, playback, self._path = snapshot(props)
        if track.title or track.artist:
            self._poller.accept(track, playback, seeked=seeked)
        else:
            self._poller.set_unavailable()

    async def _control(self, command: str) -> None:
        if command.startswith("seek:"):
            if not self._path.startswith("/"):
                raise PlayerError("Player has no track path for seeking")
            await self._call(
                self._owner, _PLAYER, "SetPosition", "ox", [self._path, int(command[5:]) * 1000]
            )
            self._seeked = True
        else:
            await self._call(self._owner, _PLAYER, _CONTROLS[command])
        self._refresh = True

    async def _serve(self, stop: threading.Event) -> None:
        self._bus = await asyncio.wait_for(MessageBus().connect(), 1.5)
        try:
            self._bus.add_message_handler(self._signal)
            for rule in (
                "interface='org.freedesktop.DBus',member='NameOwnerChanged'",
                f"path='{_PATH}',interface='{_PROPS}',member='PropertiesChanged'",
                f"path='{_PATH}',interface='{_PLAYER}',member='Seeked'",
            ):
                await self._call(_DBUS, _DBUS, "AddMatch", "s", ["type='signal'," + rule])
            loop = asyncio.get_running_loop()
            deadline = 0.0
            while not stop.is_set():
                if not self._bus.connected:
                    raise ConnectionError("session bus disconnected")
                if self._discover:
                    await self._select()
                if self._player and (self._refresh or loop.time() >= deadline):
                    try:
                        await self._read()
                    except (PlayerError, TimeoutError):
                        self._path = ""
                        self._poller.set_unavailable()
                        self._discover = True
                    deadline = loop.time() + 1
                try:
                    command = self._commands.get_nowait()
                    if self._owner and not self._discover:
                        await self._control(command)
                except queue.Empty:
                    pass
                except (PlayerError, TimeoutError) as exc:
                    self._log.warning("control failed", error=str(exc))
                await asyncio.sleep(0.04)
        finally:
            self._bus.disconnect()
