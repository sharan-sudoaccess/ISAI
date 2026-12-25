"""Structured JSON logging and crash reporting.

The LogManager is created exactly once by the composition root and injected
into every component. Logs are emitted as JSON lines to ``logs/app.log`` and,
optionally, as plain text to the console. Fatal exceptions produce a timestamped
crash report in ``logs/crash/``.
"""

from __future__ import annotations

import json
import logging
import sys
import threading
import traceback
from datetime import UTC, datetime
from pathlib import Path
from typing import TextIO

_LEVELS = {
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARNING": logging.WARNING,
    "ERROR": logging.ERROR,
}


class JsonFormatter(logging.Formatter):
    """Log record -> one JSON line."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, str | list[str]] = {
            "ts": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        if record.exc_info:
            payload["exc"] = traceback.format_exception(*record.exc_info)
        return json.dumps(payload, ensure_ascii=False)


class LogManager:
    """Structured logger facade with a thread-safe crash reporter."""

    def __init__(
        self,
        log_dir: Path,
        level: str = "INFO",
        console: bool = True,
        console_out: TextIO = sys.stderr,
        *,
        enabled: bool = True,
    ) -> None:
        self.log_dir = Path(log_dir)
        self._enabled = enabled
        if not enabled:
            return
        self.log_dir.mkdir(parents=True, exist_ok=True)
        (self.log_dir / "crash").mkdir(parents=True, exist_ok=True)

        self._logger = logging.getLogger("music_aesthetic")
        for handler in self._logger.handlers[:]:
            self._logger.removeHandler(handler)
            handler.close()
        self._logger.setLevel(_LEVELS.get(level.upper(), logging.INFO))
        self._logger.propagate = False
        self._lock = threading.Lock()

        file_handler = logging.FileHandler(self.log_dir / "app.log", encoding="utf-8")
        file_handler.setFormatter(JsonFormatter())
        self._logger.addHandler(file_handler)

        if console:
            console_handler = logging.StreamHandler(console_out)
            console_handler.setFormatter(
                logging.Formatter("%(asctime)s %(levelname)-7s %(name)s - %(message)s")
            )
            self._logger.addHandler(console_handler)

    def child(self, name: str) -> LogManager:
        """Return a lightweight child logger for a sub-component."""
        if not self._enabled:
            return self
        child = LogManager.__new__(LogManager)
        child._logger = self._logger.getChild(name)
        child._enabled = True
        child.log_dir = self.log_dir
        child._lock = self._lock
        return child

    def debug(self, message: str, **context: object) -> None:
        self._log(logging.DEBUG, message, context)

    def info(self, message: str, **context: object) -> None:
        self._log(logging.INFO, message, context)

    def warning(self, message: str, **context: object) -> None:
        self._log(logging.WARNING, message, context)

    def error(self, message: str, **context: object) -> None:
        self._log(logging.ERROR, message, context)

    def exception(self, message: str, exc: BaseException, **context: object) -> None:
        """Log an error together with a stack trace for ``exc``."""
        if not self._enabled:
            return
        self._logger.error(
            "%s | %r | %s",
            message,
            exc,
            _encode(context),
            exc_info=(type(exc), exc, exc.__traceback__),
        )

    def crash_report(self, exc: BaseException) -> Path:
        """Persist a timestamped crash report and return its path."""
        if not self._enabled:
            raise RuntimeError("Crash reporting disabled")
        stamp = datetime.now(tz=UTC).strftime("%Y%m%dT%H%M%S")
        path = self.log_dir / "crash" / f"crash_{stamp}_{threading.get_ident()}.txt"
        body = traceback.format_exception(type(exc), exc, exc.__traceback__)
        with self._lock:
            with path.open("w", encoding="utf-8") as handle:
                handle.writelines(body)
        return path

    def _log(self, level: int, message: str, context: dict[str, object]) -> None:
        if not self._enabled:
            return
        text = message if not context else f"{message} | {_encode(context)}"
        self._logger.log(level, text)


def _encode(context: dict[str, object]) -> str:
    try:
        return json.dumps(context, ensure_ascii=False, default=str)
    except (TypeError, ValueError):
        return str(context)
