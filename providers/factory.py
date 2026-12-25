"""Factory creating lyrics provider strategies by name."""

from __future__ import annotations

from collections.abc import Callable

from providers.base import Provider
from providers.kugou import KugouProvider
from providers.lrclib import LRCLIBProvider
from providers.musixmatch import MusixmatchProvider
from providers.netease import NeteaseProvider
from providers.qq import QQProvider
from utils.log import LogManager

_ProviderFactory = Callable[[LogManager, float], Provider]

_REGISTRY: dict[str, _ProviderFactory] = {
    "lrclib": LRCLIBProvider,
    "kugou": KugouProvider,
    "netease": NeteaseProvider,
    "qq": QQProvider,
    "musixmatch": MusixmatchProvider,
}


class ProviderFactory:
    """Create providers in configured priority order."""

    def __init__(
        self,
        log: LogManager,
        order: list[str] | tuple[str, ...],
        timeout_seconds: float = 8.0,
        api_keys: dict[str, str] | None = None,
    ) -> None:
        self._log = log.child("providers")
        self._order = [name for name in order if name in _REGISTRY]
        self._timeout = timeout_seconds
        self._api_keys = api_keys or {}

    def create(self, name: str) -> Provider:
        """Instantiate a single provider by name."""
        if name not in _REGISTRY:
            raise ValueError(f"unknown provider {name!r}; available: {', '.join(_REGISTRY)}")
        if name == "musixmatch":
            return MusixmatchProvider(
                self._log, self._timeout, api_key=self._api_keys.get("musixmatch")
            )
        return _REGISTRY[name](self._log, self._timeout)

    def chain(self) -> list[Provider]:
        """Return provider instances in configured priority order."""
        return [self.create(name) for name in self._order]

    def names(self) -> list[str]:
        """All configured provider names (valid ones only)."""
        return list(self._order)


def available_names() -> set[str]:
    return set(_REGISTRY)
