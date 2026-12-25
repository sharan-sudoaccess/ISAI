"""Music Aesthetic - lyrics providers package."""

from providers.base import Provider, SearchResult
from providers.factory import ProviderFactory

__all__ = ["Provider", "ProviderFactory", "SearchResult"]
