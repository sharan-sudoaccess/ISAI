"""JSON-backed cache repository with TTL and atomic writes.

Each entry is stored as ``{key}.json`` in a flat directory; a sidecar timestamp
records insertion time so entries expire after the configured TTL. Writes go to
a temporary file then ``os.replace`` to stay atomic under concurrent readers.
"""

from __future__ import annotations

import json
import os
import tempfile
import threading
import time
from pathlib import Path

from cache.repository import CacheRepository
from utils.errors import CacheError


class JsonCache(CacheRepository):
    """Flat-file JSON cache with per-key expiry."""

    def __init__(self, cache_dir: Path, ttl_days: int = 30) -> None:
        self._dir = Path(cache_dir)
        self._ttl_seconds = ttl_days * 86400
        self._lock = threading.RLock()

    def get(self, key: str) -> bytes | None:
        path = self._path(key)
        with self._lock:
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except FileNotFoundError:
                return None
            except (OSError, ValueError) as exc:
                raise CacheError(f"corrupt cache entry {key}: {exc}") from exc
        if time.time() - data.get("ts", 0) > self._ttl_seconds:
            self.delete(key)
            return None
        return str(data["data"]).encode("latin-1")

    def put(self, key: str, value: bytes) -> None:
        path = self._path(key)
        payload = json.dumps(
            {"ts": time.time(), "data": value.decode("latin-1")}, ensure_ascii=False
        )
        with self._lock:
            self._atomic_write(path, payload)

    def delete(self, key: str) -> None:
        with self._lock:
            try:
                self._path(key).unlink()
            except FileNotFoundError:
                pass

    def has(self, key: str) -> bool:
        return self.get(key) is not None

    def flush(self) -> None:
        with self._lock:
            for path in self._dir.glob("*.json"):
                path.unlink()

    def _path(self, key: str) -> Path:
        return self._dir / f"{key}.json"

    @staticmethod
    def _atomic_write(path: Path, payload: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(payload)
            os.replace(tmp_path, path)
        except OSError as exc:
            raise CacheError(f"cannot write cache entry {path}: {exc}") from exc
