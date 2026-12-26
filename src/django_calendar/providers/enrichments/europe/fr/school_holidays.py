from __future__ import annotations

from datetime import datetime
from typing import Any
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from django_calendar.events import filter_range, normalize_event
from django_calendar.http import fetch_json
from django_calendar.providers.base import CalendarProvider

PARIS = ZoneInfo("Europe/Paris")


def _paris_day(value: str) -> str:
    instant = datetime.fromisoformat(value)
    return instant.astimezone(PARIS).date().isoformat()


class FranceSchoolHolidaysProvider(CalendarProvider):
    name = "europe/fr/school_holidays"
    display_name = "French school holidays"
    description = "French school vacations by academy"
    kind = "public"
    family = "enrichment"
    region = "europe/fr"
    auth = "none"
    config_keys = ["ACADEMY"]
    config_defaults = {"ACADEMY": "Paris"}
    documentation_url = "https://data.education.gouv.fr"

    def list_events(
        self,
        *,
        start: str,
        end: str,
        connection: Any | None = None,
        config: dict[str, Any] | None = None,
        search: str | None = None,
    ) -> list[dict[str, Any]]:
        academy = str((config or {}).get("ACADEMY") or self._get_config_or_env("ACADEMY") or "Paris")
        where = " and ".join(
            [
                f'location="{academy.replace(chr(34), "")}"',
                f'start_date < "{end}"',
                f'end_date > "{start}"',
                'population != "Enseignants"',
            ]
        )
        query = urlencode({"limit": "100", "where": where})
        payload = fetch_json(
            "https://data.education.gouv.fr/api/explore/v2.1/catalog/datasets/"
            f"fr-en-calendrier-scolaire/records?{query}"
        )
        events = []
        for row in payload.get("results") or []:
            if not row.get("description") or not row.get("start_date") or not row.get("end_date"):
                continue
            start_day = _paris_day(str(row["start_date"]))
            end_day = _paris_day(str(row["end_date"]))
            if end_day <= start_day:
                continue
            events.append(
                normalize_event(
                    event_id=f"{academy}:{row.get('annee_scolaire') or ''}:{row['description']}:{start_day}",
                    title=str(row["description"]),
                    start=start_day,
                    end=end_day,
                    all_day=True,
                    event_type="vacation",
                    location=academy,
                    description=row.get("zones") if isinstance(row.get("zones"), str) else None,
                )
            )
        if search:
            events = [event for event in events if search.casefold() in event["title"].casefold()]
        return filter_range(events, start, end)
