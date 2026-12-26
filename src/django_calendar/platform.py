"""Platform event processors and EventInput mapping."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from django.core.paginator import Paginator
from django.db.models import Manager, QuerySet
from django.http import HttpRequest

from django_calendar.conf import get_calendar_setting, load_callable
from django_calendar.events import as_civil_date, as_instant, normalize_event
from django_calendar.models.profile import CalendarProfile


def iter_processors() -> list[tuple[str, Any]]:
    processors = []
    for index, item in enumerate(get_calendar_setting("PLATFORM_EVENT_PROCESSORS") or []):
        if isinstance(item, dict):
            path = item.get("processor") or item.get("path")
            source_id = item.get("id") or f"platform-{index + 1}"
            label = item.get("label") or source_id
        else:
            path = item
            source_id = "platform" if index == 0 else f"platform-{index + 1}"
            label = "Platform"
        processors.append((source_id, {"path": path, "label": label, "kwargs": item.get("kwargs", {}) if isinstance(item, dict) else {}}))
    return processors


def get_processor(source_id: str) -> dict[str, Any] | None:
    for current_id, spec in iter_processors():
        if current_id == source_id:
            return spec
    return None


def resolve_manager(result: Any) -> QuerySet[Any]:
    if isinstance(result, QuerySet):
        return result
    if isinstance(result, Manager):
        return result.all()
    if hasattr(result, "all") and callable(result.all):
        queryset = result.all()
        if isinstance(queryset, QuerySet):
            return queryset
    raise TypeError("Platform processor must return a Django manager or queryset")


def iter_platform_objects(result: Any) -> list[Any] | QuerySet[Any]:
    try:
        return resolve_manager(result)
    except TypeError:
        pass
    if isinstance(result, (str, bytes, dict)) or result is None:
        raise TypeError(
            "Platform processor must return a Django manager, queryset, or iterable of events"
        )
    try:
        return list(result)
    except TypeError as exc:
        raise TypeError(
            "Platform processor must return a Django manager, queryset, or iterable of events"
        ) from exc


def _read_field(obj: Any, path: str) -> Any:
    current = obj
    for part in path.split("."):
        current = getattr(current, part, None)
        if current is None:
            return None
    return current


def map_platform_event(obj: Any) -> dict[str, Any]:
    mapper = load_callable(get_calendar_setting("PLATFORM_EVENT_MAPPER"))
    if mapper is not None:
        return mapper(obj)
    fields = get_calendar_setting("PLATFORM_EVENT_FIELDS")
    start_value = _read_field(obj, fields["start"])
    end_value = _read_field(obj, fields.get("end") or "end")
    all_day_value = _read_field(obj, fields.get("all_day") or "all_day")
    all_day = bool(all_day_value) if all_day_value is not None else isinstance(start_value, date) and not isinstance(start_value, datetime)
    if all_day:
        start = as_civil_date(start_value)
        end = as_civil_date(end_value) if end_value else None
    else:
        start = as_instant(start_value)
        end = as_instant(end_value) if end_value else None
    return normalize_event(
        event_id=str(_read_field(obj, fields["id"])),
        title=str(_read_field(obj, fields["title"]) or "(untitled)"),
        start=start,
        end=end,
        all_day=all_day,
        description=_read_field(obj, fields.get("description") or "description"),
        location=_read_field(obj, fields.get("location") or "location"),
    )


def load_platform_events(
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
    spec = get_processor(source_id)
    if spec is None:
        raise LookupError(f"Unknown platform source: {source_id}")
    processor = load_callable(spec["path"])
    result = processor(
        request=request,
        owner=owner,
        start=start,
        end=end,
        profile=profile,
        search=search,
        **spec["kwargs"],
    )
    objects = iter_platform_objects(result)
    events = [map_platform_event(obj) for obj in objects]
    use_pagination = profile.paginate_events if paginate is None else paginate
    if not use_pagination:
        return events
    paginator = Paginator(events, profile.page_size or 100)
    current = paginator.get_page(page or 1)
    return {
        "results": list(current.object_list),
        "count": paginator.count,
        "page": current.number,
        "pages": paginator.num_pages,
    }
