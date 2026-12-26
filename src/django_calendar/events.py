"""Normalize calendar payloads to the js-calendar event contract."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

READONLY = {"view": True, "edit": False, "move": False, "resize": False, "delete": False}


def as_civil_date(value: date | datetime | str) -> str:
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    text = str(value)
    return text[:10]


def as_instant(value: datetime | str) -> str:
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.isoformat() + "Z"
        return value.isoformat()
    return str(value)


def add_day(day: str) -> str:
    current = date.fromisoformat(day)
    return (current + timedelta(days=1)).isoformat()


def overlaps(event: dict[str, Any], start: str, end: str) -> bool:
    event_start = str(event["start"])
    event_end = str(event.get("end") or "")
    if event.get("allDay") or (len(event_start) == 10 and "T" not in event_start):
        start_day = event_start[:10]
        end_day = event_end[:10] if event_end else add_day(start_day)
        return start_day < end and end_day > start
    return event_start < f"{end}T00:00:00" and (event_end or event_start) > f"{start}T00:00:00"


def normalize_event(
    *,
    event_id: str,
    title: str,
    start: str,
    end: str | None = None,
    all_day: bool | None = None,
    description: str | None = None,
    location: str | None = None,
    event_type: str | None = None,
    display: str | None = None,
    metadata: dict[str, Any] | None = None,
    color: str | None = None,
) -> dict[str, Any]:
    is_all_day = bool(all_day) if all_day is not None else len(start) == 10 and "T" not in start
    payload: dict[str, Any] = {
        "id": str(event_id),
        "title": title or "(untitled)",
        "start": start,
        "allDay": is_all_day,
        "permissions": dict(READONLY),
    }
    if end:
        payload["end"] = end
    elif is_all_day:
        payload["end"] = add_day(start[:10])
    if description:
        payload["description"] = description
    if location:
        payload["location"] = location
    if event_type:
        payload["type"] = event_type
    if display:
        payload["display"] = display
    if metadata:
        payload["metadata"] = metadata
    if color:
        payload["color"] = color
    return payload


def filter_range(events: list[dict[str, Any]], start: str, end: str) -> list[dict[str, Any]]:
    return [event for event in events if overlaps(event, start, end)]


def filter_search(events: list[dict[str, Any]], search: str | None) -> list[dict[str, Any]]:
    if not search:
        return events
    needle = search.casefold()
    matched = []
    for event in events:
        haystack = " ".join(
            str(event.get(field) or "") for field in ("title", "description", "location")
        )
        if needle in haystack.casefold():
            matched.append(event)
    return matched
