"""Music Aesthetic - runtime services package.

Each service owns one runtime responsibility. Polling, lyrics, artwork, and
animation run on their own threads; the render loop drives the screen. All
coordination happens through the EventBus.
"""

from services.animation import AnimationService
from services.artwork import ArtworkService
from services.lyrics import LyricsService
from services.polling import PollingService
from services.render import RenderService

__all__ = [
    "AnimationService",
    "ArtworkService",
    "LyricsService",
    "PollingService",
    "RenderService",
]
