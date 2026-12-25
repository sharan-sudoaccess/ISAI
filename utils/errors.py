"""Exception hierarchy for Music Aesthetic."""

from __future__ import annotations


class MusicAestheticError(Exception):
    """Base exception for all application errors."""


class ConfigError(MusicAestheticError):
    """Raised when configuration is invalid or unreadable."""


class PlayerUnavailableError(MusicAestheticError):
    """Raised when no MPRIS player is reachable."""


class PlayerError(MusicAestheticError):
    """Raised when a player returns malformed data."""


class ProviderError(MusicAestheticError):
    """Raised when a lyrics provider fails at transport level."""


class NoLyricsError(MusicAestheticError):
    """Raised when no provider returned usable lyrics."""


class CacheError(MusicAestheticError):
    """Raised when the cache cannot be read or written."""


class RenderError(MusicAestheticError):
    """Raised when a frame cannot be composed or emitted."""
