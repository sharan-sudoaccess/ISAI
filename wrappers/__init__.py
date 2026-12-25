"""Music Aesthetic - wrappers package (external dependency adapters)."""

from wrappers.base import (
    CacheRepository,
    ImageSource,
    LyricsProvider,
    SpotifySource,
)
from wrappers.cache import CacheWrapper
from wrappers.image import ImageWrapper
from wrappers.kitty import KittyWrapper
from wrappers.lyrics import LyricsWrapper
from wrappers.spotify import SpotifyWrapper
from wrappers.theme import ThemeWrapper

__all__ = [
    "CacheRepository",
    "CacheWrapper",
    "ImageSource",
    "ImageWrapper",
    "KittyWrapper",
    "LyricsProvider",
    "LyricsWrapper",
    "SpotifySource",
    "SpotifyWrapper",
    "ThemeWrapper",
]
