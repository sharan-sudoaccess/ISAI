"""A cancellable, explicit search or selection tied to one track."""

from dataclasses import dataclass, field
from threading import Event

from lyrics.model import Track
from providers.base import SearchResult


@dataclass(frozen=True, slots=True, eq=False)
class MatchRequest:
    track: Track
    selection: SearchResult | None = None
    cancelled: Event = field(default_factory=Event)
