"""Private calendar cache keys and invalidation."""

from __future__ import annotations

from typing import Any

from django.core.cache import cache

GENERATION_PREFIX = "django_calendar:generation:"


def generation_key(owner: Any, source_id: str) -> str:
    owner_key = getattr(owner, "pk", "anon")
    return f"{GENERATION_PREFIX}{owner_key}:{source_id}"


def source_generation(owner: Any, source_id: str) -> int:
    return int(cache.get(generation_key(owner, source_id)) or 0)


def bump_source_generation(owner: Any, source_id: str) -> None:
    key = generation_key(owner, source_id)
    cache.set(key, source_generation(owner, source_id) + 1, None)


def event_cache_key(
    *,
    owner: Any,
    source_id: str,
    start: str,
    end: str,
    search: str | None,
    page: int | None,
    paginate: bool | None,
) -> str:
    owner_key = getattr(owner, "pk", "anon")
    generation = source_generation(owner, source_id)
    return (
        f"django_calendar:{owner_key}:{source_id}:{generation}:{start}:{end}:"
        f"{search or ''}:{page or ''}:{paginate}"
    )
