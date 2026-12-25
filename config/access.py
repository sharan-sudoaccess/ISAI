"""Immutable lookup settings shared by the renderer and background workers."""

from dataclasses import dataclass, replace

from config.settings import ProviderConfig, Settings


@dataclass(frozen=True, slots=True)
class Access:
    offline: bool = False
    remote_artwork: bool = True
    cache: bool = True
    order: tuple[str, ...] = ProviderConfig().order

    @property
    def providers(self) -> tuple[str, ...]:
        return () if self.offline else self.order

    @property
    def covers(self) -> bool:
        return self.remote_artwork and not self.offline

    @property
    def lyric_sources(self) -> tuple[bool, tuple[str, ...]]:
        return self.cache, self.providers

    @property
    def miss(self) -> str:
        return "No local or cached lyrics" if self.cache else "No local lyrics"


class AccessPolicy:
    """CLI restrictions survive menu changes and config reloads."""

    def __init__(
        self,
        settings: Settings,
        *,
        offline: bool = False,
        no_cache: bool = False,
        providers: tuple[str, ...] | None = None,
    ) -> None:
        self._offline = offline
        self._no_cache = no_cache
        self._providers = providers
        self.locks = frozenset(
            name
            for name, locked in (
                ("offline", offline),
                ("cache", no_cache),
                ("order", providers is not None),
            )
            if locked
        )
        self.current = Access()
        self.reload(settings)

    def reload(self, settings: Settings) -> None:
        self.apply(
            Access(
                settings.privacy.offline,
                settings.privacy.remote_artwork,
                settings.cache.enabled,
                settings.providers.order,
            )
        )

    def apply(self, draft: Access) -> None:
        updated = replace(
            draft,
            offline=self._offline or draft.offline,
            cache=draft.cache and not self._no_cache,
            order=self._providers if self._providers is not None else draft.order,
        )
        if updated != self.current:
            self.current = updated
