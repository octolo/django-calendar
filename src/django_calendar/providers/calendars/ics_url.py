from __future__ import annotations

from typing import Any

from django_calendar.events import filter_range, filter_search
from django_calendar.http import fetch_text
from django_calendar.ics import parse_ics_events
from django_calendar.providers.base import CalendarProvider


class IcsUrlProvider(CalendarProvider):
    name = "ics_url"
    display_name = "ICS URL"
    description = "Read-only iCalendar feed"
    kind = "personal"
    family = "calendar"
    auth = "url"
    documentation_url = "https://datatracker.ietf.org/doc/html/rfc5545"

    def list_events(
        self,
        *,
        start: str,
        end: str,
        connection: Any | None = None,
        config: dict[str, Any] | None = None,
        search: str | None = None,
    ) -> list[dict[str, Any]]:
        credentials = connection.get_credentials() if connection is not None else {}
        url = credentials.get("url") or (config or {}).get("url")
        if not url:
            raise ValueError("ICS URL is required")
        events = parse_ics_events(fetch_text(str(url)), start=start, end=end)
        return filter_search(filter_range(events, start, end), search)
