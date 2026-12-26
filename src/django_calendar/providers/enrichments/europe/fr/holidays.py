from __future__ import annotations

from typing import Any

from django_calendar.events import filter_range, normalize_event
from django_calendar.http import fetch_json
from django_calendar.providers.base import CalendarProvider


class FranceHolidaysProvider(CalendarProvider):
    name = "europe/fr/holidays"
    display_name = "French holidays"
    description = "Official French public holidays"
    kind = "public"
    family = "enrichment"
    region = "europe/fr"
    auth = "none"
    config_keys = ["ZONE"]
    config_defaults = {"ZONE": "metropole"}
    documentation_url = "https://calendrier.api.gouv.fr"

    def list_events(
        self,
        *,
        start: str,
        end: str,
        connection: Any | None = None,
        config: dict[str, Any] | None = None,
        search: str | None = None,
    ) -> list[dict[str, Any]]:
        zone = str((config or {}).get("ZONE") or self._get_config_or_env("ZONE") or "metropole")
        rows = fetch_json(f"https://calendrier.api.gouv.fr/jours-feries/{zone}.json")
        if not isinstance(rows, dict):
            raise TypeError("Invalid holiday response")
        events = []
        for day, title in rows.items():
            if not isinstance(title, str):
                continue
            events.append(
                normalize_event(
                    event_id=f"{zone}:{day}",
                    title=title,
                    start=str(day),
                    all_day=True,
                    event_type="holiday",
                    location=zone,
                )
            )
        if search:
            events = [event for event in events if search.casefold() in event["title"].casefold()]
        return filter_range(events, start, end)
