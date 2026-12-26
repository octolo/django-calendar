"""Load calendar providers from the local ProviderKit catalog."""

from __future__ import annotations

from functools import lru_cache

from providerkit.helpers import get_providers

from django_calendar.conf import get_calendar_setting
from django_calendar.providers.base import CalendarProvider

PROVIDER_ALIASES = {
    "nager_holidays": "global/holidays",
    "french_holidays": "europe/fr/holidays",
    "french_school_holidays": "europe/fr/school_holidays",
    "nominis_saints": "europe/fr/saints",
}

_REGISTERED: dict[str, CalendarProvider] = {}


def register_calendar_provider(provider: CalendarProvider | type[CalendarProvider]) -> None:
    instance = provider() if isinstance(provider, type) else provider
    if not isinstance(instance, CalendarProvider):
        raise TypeError("Calendar providers must subclass CalendarProvider")
    _REGISTERED[instance.name] = instance
    list_calendar_providers.cache_clear()


@lru_cache(maxsize=1)
def list_calendar_providers() -> tuple[CalendarProvider, ...]:
    discovered: dict[str, CalendarProvider] = {}
    packages = ["django_calendar", *(get_calendar_setting("PROVIDER_PACKAGES") or [])]
    for package in packages:
        for provider in get_providers(lib_name=str(package)):
            if isinstance(provider, CalendarProvider):
                discovered[provider.name] = provider
    discovered.update(_REGISTERED)
    return tuple(discovered.values())


def resolve_provider_name(name: str) -> str:
    return PROVIDER_ALIASES.get(name, name)


def get_calendar_provider(name: str) -> CalendarProvider:
    resolved = resolve_provider_name(name)
    for provider in list_calendar_providers():
        if provider.name == resolved:
            return provider
    raise LookupError(f"Unknown calendar provider: {name}")


def clear_provider_cache() -> None:
    list_calendar_providers.cache_clear()
