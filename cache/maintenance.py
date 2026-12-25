"""Inspect or remove only Music Aesthetic lyric entries, without printing track keys."""

import json
import math
import re
import time
from pathlib import Path

from config.languages import LANGUAGES

_ENTRY = re.compile(r"lyrics_[0-9a-f]{64}\.json")


def _expired(path: Path, cutoff: float) -> bool | None:
    try:
        entry = json.loads(path.read_text(encoding="utf-8"))
        ts = entry["ts"]
        if (
            type(ts) not in (int, float)
            or not math.isfinite(ts)
            or not isinstance(entry["data"], str)
        ):
            return None
        return bool(ts < cutoff)
    except (OSError, ValueError, KeyError, TypeError, OverflowError, RecursionError):
        return None


def manage_cache(
    root: Path, ttl_days: int, action: str, language: str | None, confirm: bool
) -> int:
    """Use the same TTL as JsonCache without evicting anything during inspection."""
    if root.is_symlink():
        print("Skipping linked cache root.")
        return 1
    cutoff = time.time() - ttl_days * 86400
    total = size = selected = removed = errors = 0
    for name in LANGUAGES:
        if language and name != language:
            continue
        folder = root / name
        if folder.is_symlink() or not folder.is_dir():
            continue
        count = expired = unreadable = used = 0
        try:
            for path in folder.iterdir():
                if not _ENTRY.fullmatch(path.name) or path.is_symlink() or not path.is_file():
                    continue
                try:
                    used += path.stat().st_size
                    count += 1
                    stale = _expired(path, cutoff)
                    expired += int(stale is True)
                    unreadable += int(stale is None)
                    if action == "clear" or (action == "prune" and stale):
                        selected += 1
                        if confirm:
                            path.unlink()
                            removed += 1
                except OSError:
                    errors += 1
        except OSError:
            errors += 1
        if count:
            print(
                f"{name}  {count} entries  {used} bytes  {expired} expired  {unreadable} unreadable"
            )
        total += count
        size += used
    print(f"Scanned {total} lyric entries ({size} bytes).")
    if action != "info":
        if confirm:
            print(f"Removed {removed} of {selected} selected entries.")
        else:
            print(f"Dry run. Would remove {selected} entries. Add --yes to proceed.")
    if errors:
        print(f"{errors} filesystem errors.")
    return int(bool(errors))
