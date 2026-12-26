from __future__ import annotations

from typing import Any

from django_calendar.events import filter_range, normalize_event
from django_calendar.http import fetch_json
from django_calendar.providers.base import CalendarProvider


class GlobalHolidaysProvider(CalendarProvider):
    name = "global/holidays"
    display_name = "Public holidays"
    description = "Public holidays from date.nager.at"
    kind = "public"
    family = "enrichment"
    region = "global"
    auth = "none"
    config_keys = ["COUNTRY"]
    config_defaults = {"COUNTRY": "FR"}
    documentation_url = "https://date.nager.at"

    def list_events(
        self,
        *,
        start: str,
        end: str,
        connection: Any | None = None,
        config: dict[str, Any] | None = None,
        search: str | None = None,
    ) -> list[dict[str, Any]]:
        country = str((config or {}).get("COUNTRY") or self._get_config_or_env("COUNTRY") or "FR")
        years = range(int(start[:4]), int(end[:4]) + 1)
        events = []
        for year in years:
            rows = fetch_json(f"https://date.nager.at/api/v3/PublicHolidays/{year}/{country}")
            if not isinstance(rows, list):
                raise TypeError("Invalid holiday response")
            for row in rows:
                day = row.get("date")
                title = row.get("localName") or row.get("name")
                if not day or not title:
                    continue
                events.append(
                    normalize_event(
                        event_id=f"{country}:{day}:{row.get('name') or title}",
                        title=str(title),
                        start=str(day),
                        all_day=True,
                        event_type="holiday",
                        location=country,
                    )
                )
        if search:
            events = [event for event in events if search.casefold() in event["title"].casefold()]
        return filter_range(events, start, end)
