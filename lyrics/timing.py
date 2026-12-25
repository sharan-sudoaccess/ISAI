"""Per-song delay and countdowns based on caption timing."""

from pathlib import Path
from tempfile import NamedTemporaryFile

from cache.keys import KeyBuilder
from lyrics.model import LyricLine, Track


class SongTiming:
    def __init__(self, directory: Path | None) -> None:
        self.directory = directory
        self._session: dict[str, int] = {}

    def get(self, track: Track | None, default: int) -> int:
        if not track:
            return default
        key = KeyBuilder().lyrics(track.track_id, str(track.duration_ms))
        if not self.directory:
            return self._session.get(key, default)
        try:
            value = int((self.directory / key).read_text())
        except (OSError, ValueError):
            return default
        return value if -10000 <= value <= 10000 else default

    def set(self, track: Track, value: int | None) -> None:
        key = KeyBuilder().lyrics(track.track_id, str(track.duration_ms))
        if not self.directory:
            if value is None:
                self._session.pop(key, None)
            else:
                self._session[key] = value
            return
        path = self.directory / key
        if value is None:
            path.unlink(missing_ok=True)
            return
        self.directory.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(mode="w", dir=self.directory, delete=False) as handle:
            temp = Path(handle.name)
            try:
                handle.write(str(value))
                handle.flush()
                temp.replace(path)
            finally:
                temp.unlink(missing_ok=True)


def countdown(
    lines: tuple[LyricLine, ...], index: int, position: int, *, animate: bool = True
) -> str:
    """Keep timed words visible for at least four seconds before a long gap."""
    if not lines or index + 1 >= len(lines):
        return ""
    target = lines[index + 1]
    remaining = target.time_ms - position
    if not target.text.strip() or remaining <= 0:
        return ""
    if index < 0:
        if target.time_ms < 4000:
            return ""
    else:
        line = lines[index]
        if line.text.strip():
            last = line.spans[-1][0] if line.spans else line.time_ms
            if target.time_ms - line.time_ms < 10000 or position < last + 4000 or remaining > 5000:
                return ""
        elif target.time_ms - line.time_ms < 3000:
            return ""
    dots = 1 + (position // 350) % 3 if animate else 3
    return "●" * dots + "○" * (3 - dots) + f"  {(remaining + 999) // 1000}s"
