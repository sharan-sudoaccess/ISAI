"""Lyrics processing pipeline.

Order: decode (encoding detection) -> parse (LRC) -> validate -> normalize ->
dedupe -> merge. The result is always sorted, duplicate-free, and valid for
the SyncEngine.
"""

from __future__ import annotations

from dataclasses import replace

from lyrics.lrc import decode as lrc_decode
from lyrics.model import LyricLine, Lyrics

_ENCODINGS = ("utf-8-sig", "utf-8", "gbk", "big5", "latin-1")


class LyricsPipeline:
    """Transform raw provider bytes into a validated ``Lyrics`` object."""

    def decode(self, raw: bytes) -> str:
        """Detect and decode raw bytes into text.

        Tries common encodings in order; always falls back to latin-1 (which
        never fails) so the pipeline can never raise on undecodable input.
        """
        for encoding in _ENCODINGS:
            try:
                return raw.decode(encoding)
            except (UnicodeDecodeError, LookupError):
                continue
        return raw.decode("latin-1", errors="replace")

    def parse(self, text: str) -> Lyrics:
        """Parse LRC text into a ``Lyrics`` object."""
        return lrc_decode(text)

    def validate(self, lyrics: Lyrics) -> bool:
        """Return True when ``lyrics`` is usable for synchronized playback."""
        if not lyrics.lines:
            return False
        if not any(line.text for line in lyrics.lines):
            return False
        return True

    def normalize(self, lyrics: Lyrics) -> Lyrics:
        """Strip whitespace and collapse runs of spaces in every line."""
        cleaned: list[LyricLine] = []
        for line in lyrics.lines:
            # Enhanced LRC spans are indexed into the exact original spacing.
            cleaned.append(line if line.spans else replace(line, text=" ".join(line.text.split())))
        return Lyrics(
            lines=tuple(cleaned),
            source_provider=lyrics.source_provider,
            synced=lyrics.synced,
            language=lyrics.language,
            duration_ms=lyrics.duration_ms,
            meta=lyrics.meta,
        )

    def dedupe(self, lines: list[LyricLine]) -> list[LyricLine]:
        """Drop adjacent lines with the same time and text."""
        result: list[LyricLine] = []
        for line in lines:
            if result and result[-1].text == line.text and result[-1].time_ms == line.time_ms:
                continue
            result.append(line)
        return result

    def merge(self, lines: list[LyricLine]) -> list[LyricLine]:
        """Sort by timestamp and guarantee strictly increasing times."""
        ordered = sorted(lines, key=lambda line: line.time_ms)
        merged: list[LyricLine] = []
        previous = -1
        for line in ordered:
            time_ms = line.time_ms
            if time_ms <= previous:
                time_ms = previous + 1
            previous = time_ms
            merged.append(replace(line, time_ms=time_ms))
        return merged

    def run(self, raw: bytes, provider: str) -> Lyrics:
        """Run the full pipeline over raw provider bytes."""
        text = self.decode(raw)
        lyrics = self.parse(text)
        if not self.validate(lyrics):
            raise ValueError(f"invalid lyrics payload from {provider}")
        lyrics = self.normalize(lyrics)
        lines = self.dedupe(list(lyrics.lines))
        lines = self.merge(lines)
        lines = [replace(line, index=index) for index, line in enumerate(lines)]
        synced = any(line.time_ms > 0 for line in lines)
        duration_ms = lines[-1].time_ms if lines else 0
        return Lyrics(
            lines=tuple(lines),
            source_provider=provider,
            synced=synced,
            language=lyrics.language,
            duration_ms=duration_ms,
            meta=lyrics.meta,
        )
