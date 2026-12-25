"""Exercise the transport against a private bus with a synthetic player."""

import asyncio
import queue
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import pytest
from dbus_fast import Message, MessageType, Variant
from dbus_fast.aio import MessageBus

from services.mpris import MprisService
from services.polling import PollingService
from utils.events import Event, EventBus, EventType
from utils.log import LogManager
from wrappers.spotify import SpotifyWrapper


@pytest.mark.skipif(not shutil.which("dbus-run-session"), reason="requires dbus-run-session")
@pytest.mark.parametrize("target", ["auto", "Mock"])
def test_private_player(tmp_path: Path, target: str) -> None:
    subprocess.run(
        ["dbus-run-session", "--", sys.executable, "-m", "tests.test_mpris", str(tmp_path), target],
        timeout=10,
        check=True,
    )


async def exercise(folder: Path, target: str) -> None:
    server = await MessageBus().connect()
    other = await MessageBus().connect()
    unexpected: list[str] = []

    def record(msg: Message) -> Message | None:
        if msg.message_type == MessageType.METHOD_CALL:
            unexpected.append(str(msg.member))
            return Message.new_method_return(msg)
        return None

    other.add_message_handler(record)
    if target != "auto":
        await other.request_name("org.mpris.MediaPlayer2.MockMovie")
    metadata = {
        "mpris:trackid": Variant("o", "/test/1"),
        "mpris:length": Variant("x", 180000000),
        "xesam:title": Variant("s", "First"),
        "xesam:artist": Variant("as", ["Alpha", "Beta"]),
    }
    props = {
        "PlaybackStatus": Variant("s", "Playing"),
        "Position": Variant("x", 2000000),
        "Metadata": Variant("a{sv}", metadata),
    }

    def dispatch(msg: Message) -> Message | None:
        if msg.message_type != MessageType.METHOD_CALL or msg.path != "/org/mpris/MediaPlayer2":
            return None
        if msg.member == "GetAll":
            return Message.new_method_return(msg, "a{sv}", [props])
        if msg.member == "SetPosition":
            assert msg.body == ["/test/1", 90000000]
            props["Position"] = Variant("x", msg.body[1])
        elif msg.member == "PlayPause":
            props["PlaybackStatus"] = Variant("s", "Paused")
        elif msg.member in ("Next", "Previous"):
            metadata["xesam:title"] = Variant("s", "Second" if msg.member == "Next" else "First")
        return Message.new_method_return(msg)

    server.add_message_handler(dispatch)
    events = EventBus()
    received: asyncio.Queue[Event] = asyncio.Queue()
    for kind in EventType:
        events.subscribe(kind, received.put_nowait)
    log = LogManager(folder, console=False)
    commands: queue.Queue[str] = queue.Queue()
    poll = PollingService(SpotifyWrapper(log), events, log, commands=commands)
    native = MprisService(poll, commands, log, player=target)
    stop = threading.Event()
    task = asyncio.create_task(native._serve(stop))

    async def expect(kind: EventType) -> Event:
        async with asyncio.timeout(1.8):
            while True:
                event = await received.get()
                if event.type == kind:
                    return event

    try:
        await asyncio.sleep(0.12)
        assert not unexpected
        await server.request_name("org.mpris.MediaPlayer2.Mock.instance1")
        track = (await expect(EventType.TRACK_CHANGED)).payload
        assert track.duration_ms == 180000 and track.artist == "Alpha, Beta"
        native._seeked = False
        native._refresh = False
        for sender in (":999.999", native._owner):
            native._signal(
                Message(
                    message_type=MessageType.SIGNAL,
                    sender=sender,
                    path="/org/mpris/MediaPlayer2",
                    interface="org.mpris.MediaPlayer2.Player",
                    member="Seeked",
                    signature="x",
                    body=[2000000],
                )
            )
            assert native._seeked == native._refresh == (sender == native._owner)
        await expect(EventType.SEEKED)
        commands.put("play-pause")
        await expect(EventType.PLAYBACK_PAUSED)
        commands.put("seek:90000")
        assert (await expect(EventType.SEEKED)).payload.position_ms == 90000
        commands.put("next")
        assert (await expect(EventType.TRACK_CHANGED)).payload.title == "Second"
        commands.put("previous")
        assert (await expect(EventType.TRACK_CHANGED)).payload.title == "First"
        server.disconnect()
        await expect(EventType.PLAYER_UNAVAILABLE)
        commands.put("next")
        await asyncio.sleep(0.10)
        assert not unexpected
        assert not native._owner and not native._path
        server = await MessageBus().connect()
        server.add_message_handler(dispatch)
        props["Position"] = Variant("x", 12000000)
        await server.request_name("org.mpris.MediaPlayer2.Mock.instance1")
        assert (await expect(EventType.TRACK_CHANGED)).payload.title == "First"
        assert (await expect(EventType.PLAYBACK_PAUSED)).payload.position_ms == 12000
        assert not unexpected
    finally:
        stop.set()
        await task
        other.disconnect()
        if server.connected:
            server.disconnect()


if __name__ == "__main__":
    asyncio.run(exercise(Path(sys.argv[1]), sys.argv[2]))
