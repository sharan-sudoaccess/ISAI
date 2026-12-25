"""Exponential backoff with jitter for retryable operations."""

from __future__ import annotations

import random
import time
from collections.abc import Callable
from functools import wraps
from typing import ParamSpec, TypeVar, cast

from utils.errors import ProviderError

P = ParamSpec("P")
T = TypeVar("T")


def retry(
    max_attempts: int = 3,
    base_delay: float = 0.25,
    max_delay: float = 2.0,
    exceptions: tuple[type[BaseException], ...] = (ProviderError,),
    on_retry: Callable[[int, BaseException], None] | None = None,
) -> Callable[[Callable[P, T]], Callable[P, T]]:
    """Retry ``fn`` with exponential backoff + jitter on the given exceptions.

    Delays follow ``base_delay * 2 ** (attempt - 1)`` capped at ``max_delay``,
    plus uniform jitter. Raises the last exception once attempts are exhausted.
    """

    def decorator(fn: Callable[P, T]) -> Callable[P, T]:
        @wraps(fn)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> T:
            attempt = 0
            while True:
                try:
                    return fn(*args, **kwargs)
                except exceptions as exc:
                    attempt += 1
                    if attempt >= max_attempts:
                        raise
                    delay = min(base_delay * (2 ** (attempt - 1)), max_delay)
                    delay += random.uniform(0.0, base_delay)
                    if on_retry is not None:
                        on_retry(attempt, exc)
                    time.sleep(delay)

        return cast(Callable[P, T], wrapper)

    return decorator
