"""Build js-calendar REST source descriptors and load their events."""

from __future__ import annotations

from typing import Any

from django.core.cache import cache
from django.http import HttpRequest
from django.urls import reverse

from django_calendar.cache import event_cache_key
from django_calendar.conf import get_calendar_setting
from django_calendar.models.connection import CalendarConnection
from django_calendar.models.profile import CalendarProfile
from django_calendar.models.public import PublicCalendarSource
from django_calendar.platform import get_processor, iter_processors, load_platform_events
from django_calendar.registry import get_calendar_provider


def event_url(source_id: str) -> str:
    return reverse("django_calendar:source_events", kwargs={"source_id": source_id})


def rest_source(
    *,
    source_id: str,
    label: str,
    color: str = "",
    enabled: bool = True,
    display: str | None = None,
    paginate: bool = False,
    page_size: int = 100,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "id": source_id,
        "label": label,
        "url": event_url(source_id),
        "enabled": enabled,
        "editable": False,
        "creatable": False,
        "range": {"startParam": "from", "endParam": "to", "format": "day"},
        "searchParam": "search",
    }
    if color:
        payload["color"] = color
    if display:
        payload["display"] = display
    if paginate:
        payload["pagination"] = {
            "type": "page",
            "pageParam": "page",
            "limitParam": "limit",
            "pageSize": page_size,
            "itemsPath": "results",
            "totalPath": "count",
        }
        payload["itemsPath"] = "results"
    return payload


def configured_public_sources() -> list[dict[str, Any]]:
    sources: list[dict[str, Any]] = []
    seen: set[str] = set()
    for row in PublicCalendarSource.objects.filter(enabled=True):
        sources.append(
            {
                "source_id": row.source_id,
                "provider_name": row.provider_name,
                "label": row.label,
                "color": row.color,
                "display": row.display,
                "config": row.config or {},
            }
        )
        seen.add(row.slug)
    for index, item in enumerate(get_calendar_setting("PUBLIC_CONNECTORS") or []):
        slug = item.get("slug") or item.get("provider") or f"public-{index + 1}"
        if slug in seen:
            continue
        sources.append(
            {
                "source_id": f"public-{slug}",
                "provider_name": item.get("provider") or item.get("provider_name"),
                "label": item.get("label") or slug,
                "color": item.get("color") or "",
                "display": item.get("display") or "event",
                "config": item.get("config") or {},
            }
        )
    return sources


def build_calendar_sources(owner: Any, profile: CalendarProfile) -> list[dict[str, Any]]:
    sources: list[dict[str, Any]] = []
    if owner is not None:
        for connection in CalendarConnection.objects.filter(owner=owner, enabled=True):
            sources.append(
                rest_source(
                    source_id=connection.source_id,
                    label=connection.label,
                    color=connection.color,
                    enabled=connection.enabled,
                )
            )
    for public in configured_public_sources():
        sources.append(
            rest_source(
                source_id=public["source_id"],
                label=public["label"],
                color=public["color"],
                display=None if public["display"] == "event" else public["display"],
            )
        )
    for source_id, spec in iter_processors():
        sources.append(
            rest_source(
                source_id=source_id,
                label=spec["label"],
                paginate=profile.paginate_events,
                page_size=profile.page_size,
            )
        )
    return sources


def load_source_events(
    *,
    request: HttpRequest,
    owner: Any,
    profile: CalendarProfile,
    source_id: str,
    start: str,
    end: str,
    search: str | None,
    page: int | None,
    paginate: bool | None = None,
) -> list[dict[str, Any]] | dict[str, Any]:
    ttl = int(get_calendar_setting("CACHE_SECONDS") or 0)
    cache_key = event_cache_key(
        owner=owner,
        source_id=source_id,
        start=start,
        end=end,
        search=search,
        page=page,
        paginate=paginate,
    )
    if ttl > 0:
        cached = cache.get(cache_key)
        if cached is not None:
            return cached
    payload = _load_source_events(
        request=request,
        owner=owner,
        profile=profile,
        source_id=source_id,
        start=start,
        end=end,
        search=search,
        page=page,
        paginate=paginate,
    )
    if ttl > 0:
        cache.set(cache_key, payload, ttl)
    return payload


def event_list(payload: list[dict[str, Any]] | dict[str, Any]) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return payload
    results = payload.get("results")
    if isinstance(results, list):
        return results
    raise TypeError("Calendar source payload must be a list or a paginated object")


def _load_source_events(
    *,
    request: HttpRequest,
    owner: Any,
    profile: CalendarProfile,
    source_id: str,
    start: str,
    end: str,
    search: str | None,
    page: int | None,
    paginate: bool | None,
) -> list[dict[str, Any]] | dict[str, Any]:
    if source_id.startswith("connection-"):
        if owner is None:
            raise PermissionError("Authentication required")
        connection_id = int(source_id.split("-", 1)[1])
        try:
            connection = CalendarConnection.objects.get(
                pk=connection_id,
                owner=owner,
                enabled=True,
            )
        except CalendarConnection.DoesNotExist as exc:
            raise LookupError("Unknown calendar connection") from exc
        provider = get_calendar_provider(connection.provider_name)
        return provider.list_events(
            start=start,
            end=end,
            connection=connection,
            search=search,
        )
    if source_id.startswith("public-"):
        public = next(
            (item for item in configured_public_sources() if item["source_id"] == source_id),
            None,
        )
        if public is None:
            raise LookupError(f"Unknown public source: {source_id}")
        provider = get_calendar_provider(public["provider_name"])
        return provider.list_events(
            start=start,
            end=end,
            config=public["config"],
            search=search,
        )
    if get_processor(source_id) is not None:
        return load_platform_events(
            request=request,
            owner=owner,
            profile=profile,
            source_id=source_id,
            start=start,
            end=end,
            search=search,
            page=page,
            paginate=paginate,
        )
    raise LookupError(f"Unknown calendar source: {source_id}")
