"""Shared HTTP client for lyrics providers.

Wraps ``requests`` so every provider gets consistent timeouts, headers, and
error translation to ``ProviderError``. Providers may inject a stub client for
tests.
"""

from __future__ import annotations

from typing import Any

import requests

from utils.errors import ProviderError
from utils.log import LogManager

_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)


def as_dict(value: Any) -> dict[str, Any]:
    """Return ``value`` when it is a mapping, else an empty dict.

    Geo-blocked or throttled APIs sometimes answer with a plain string or a
    list; every nested lookup in a provider goes through this guard so a bad
    shape degrades to "no results" instead of an AttributeError.
    """
    return value if isinstance(value, dict) else {}


class HttpClient:
    """A small requests wrapper with JSON/text helpers."""

    def __init__(
        self,
        log: LogManager,
        default_timeout: float = 8.0,
        referer: str | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> None:
        self._log = log.child("http")
        self._default_timeout = default_timeout
        self._session = requests.Session()
        self._session.headers.update({"User-Agent": _USER_AGENT})
        if referer:
            self._session.headers["Referer"] = referer
        if extra_headers:
            self._session.headers.update(extra_headers)

    def get(
        self, url: str, params: dict[str, Any] | None = None, timeout: float | None = None
    ) -> requests.Response:
        """Perform a GET request; raise ProviderError on any failure."""
        try:
            response = self._session.get(
                url, params=params, timeout=timeout or self._default_timeout
            )
            response.raise_for_status()
            return response
        except requests.RequestException as exc:
            raise ProviderError(f"GET {url} failed: {type(exc).__name__}") from exc

    def get_json(
        self, url: str, params: dict[str, Any] | None = None, timeout: float | None = None
    ) -> dict[str, Any]:
        """GET and decode a JSON object; raise ProviderError on failure."""
        data = self.get_json_any(url, params=params, timeout=timeout)
        if not isinstance(data, dict):
            raise ProviderError(f"expected JSON object from {url}")
        return data

    def get_json_any(
        self, url: str, params: dict[str, Any] | None = None, timeout: float | None = None
    ) -> Any:
        """GET and decode arbitrary JSON (object or array); ProviderError on failure."""
        response = self.get(url, params=params, timeout=timeout)
        try:
            return response.json()
        except ValueError as exc:
            raise ProviderError(f"invalid JSON from {url}") from exc

    def get_text(
        self, url: str, params: dict[str, Any] | None = None, timeout: float | None = None
    ) -> str:
        """GET and return the body as text."""
        return self.get(url, params=params, timeout=timeout).text

    def close(self) -> None:
        self._session.close()
