"""Tolerant LRC parser and encoder.

Supports ``[mm:ss.xx]``, ``[mm:ss.xxx]``, ``[mm:ss]`` timestamps, multiple
timestamps per line, and the metadata tags ``ti/ar/al/by/offset``. Malformed
lines are skipped rather than raising.
"""

from __future__ import annotations

import re

from wcwidth import iter_graphemes

from lyrics.model import LyricLine, Lyrics

_TIMESTAMP_RE = re.compile(r"\[(\d{1,2}):(\d{1,2})(?:[.:](\d{1,3}))?\]")
_WORD_RE = re.compile(r"<(\d{1,2}):(\d{1,2})(?:[.:](\d{1,3}))?>")
_META_TAG_RE = re.compile(r"^\[(\w+):([^\]]*)\]$")
_KNOWN_META = {"ti", "ar", "al", "by", "offset", "re", "ve", "length", "language", "lang"}


def _ms(match: re.Match[str]) -> int:
    return int(match[1]) * 60000 + int(match[2]) * 1000 + int((match[3] or "").ljust(3, "0"))


def _line(index: int, start: int, text: str, shift: int) -> LyricLine:
    """Keep markers outside combining clusters, including malformed syllable splits."""
    time = max(0, start)
    if not _WORD_RE.search(text):
        return LyricLine(time, text, index)
    pieces = []
    markers = []
    pos = length = 0
    stamp = time
    for marker in _WORD_RE.finditer(text):
        part = text[pos : marker.start()]
        if part:
            pieces.append(part)
            length += len(part)
            markers.append((stamp, length))
        stamp = max(stamp, _ms(marker) + shift)
        pos = marker.end()
    if text[pos:]:
        pieces.append(text[pos:])
        markers.append((stamp, length + len(text[pos:])))
    plain = "".join(pieces).rstrip()
    spans = []
    boundary = 0
    clusters = iter(iter_graphemes(plain))
    for stamp, end in markers:
        last = boundary
        while boundary < min(end, len(plain)):
            boundary += len(next(clusters))
        if boundary > last:
            spans.append((stamp, boundary))
    return LyricLine(time, plain, index, tuple(spans))


def decode(text: str) -> Lyrics:
    """Parse LRC ``text`` into a ``Lyrics`` object.

    Lines without a timestamp are dropped unless they carry metadata.
    Times are absolute; any ``[offset:..]`` tag is applied to every line.
    """
    meta: dict[str, str] = {}
    offset_ms = 0
    raw_lines: list[tuple[int, str, int]] = []

    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue

        meta_match = _META_TAG_RE.match(stripped)
        if meta_match and meta_match.group(1) in _KNOWN_META:
            key, value = meta_match.group(1), meta_match.group(2)
            meta[key] = value
            if key == "offset":
                try:
                    offset_ms = int(value)
                except ValueError:
                    offset_ms = 0
            continue

        timestamps = list(_TIMESTAMP_RE.finditer(stripped))
        if not timestamps:
            continue
        lyric_text = _TIMESTAMP_RE.sub("", stripped).strip()
        for match in timestamps:
            time_ms = _ms(match)
            raw_lines.append((time_ms, lyric_text, time_ms - _ms(timestamps[0])))

    raw_lines.sort(key=lambda item: item[0])
    lines = tuple(
        _line(index, time_ms + offset_ms, lyric_text, shift + offset_ms)
        for index, (time_ms, lyric_text, shift) in enumerate(raw_lines)
    )
    synced = any(line.time_ms > 0 for line in lines)
    duration_ms = lines[-1].time_ms if lines else 0
    language = meta.get("language", meta.get("lang", "unknown"))
    return Lyrics(
        lines=lines,
        source_provider=meta.get("by", ""),
        synced=synced,
        language=language,
        duration_ms=duration_ms,
        meta=meta,
    )


def _stamp(time: int) -> str:
    minutes, remainder = divmod(time, 60000)
    seconds, ms = divmod(remainder, 1000)
    return f"{minutes:02d}:{seconds:02d}.{ms:03d}"


def encode(lyrics: Lyrics) -> str:
    """Serialize ``Lyrics`` back to LRC text with ``[mm:ss.xx]`` timestamps."""
    parts: list[str] = []
    if lyrics.source_provider:
        parts.append(f"[by:{lyrics.source_provider}]")
    for key, value in lyrics.meta.items():
        if key not in {"by", "offset"}:
            parts.append(f"[{key}:{value}]")
    for line in lyrics.lines:
        payload = f"[{_stamp(line.time_ms)}]"
        pos = 0
        for start, end in line.spans:
            payload += f"<{_stamp(start)}>" + line.text[pos:end]
            pos = end
        parts.append(payload + line.text[pos:])
    return "\n".join(parts) + "\n"
