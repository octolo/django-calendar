from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any

from django_calendar.events import normalize_event
from django_calendar.http import fetch_json
from django_calendar.providers.base import CalendarProvider

TAG_RE = re.compile(r"<[^>]+>")


def _plain_text(value: str) -> str:
    return TAG_RE.sub(" ", value).replace("  ", " ").strip()


class FranceSaintsProvider(CalendarProvider):
    name = "europe/fr/saints"
    display_name = "French saints"
    description = "French saint of the day from Nominis"
    kind = "public"
    family = "enrichment"
    region = "europe/fr"
    auth = "none"
    documentation_url = "https://nominis.cef.fr"

    def list_events(
        self,
        *,
        start: str,
        end: str,
        connection: Any | None = None,
        config: dict[str, Any] | None = None,
        search: str | None = None,
    ) -> list[dict[str, Any]]:
        current = date.fromisoformat(start)
        last = date.fromisoformat(end)
        if (last - current).days > 62:
            raise ValueError("Saints are loaded for at most two months")
        events = []
        while current < last:
            payload = fetch_json(
                "https://nominis.cef.fr/json/saintdujour.php"
                f"?jour={current.day}&mois={current.month}&annee={current.year}"
            )
            saint = ((payload or {}).get("response") or {}).get("saintdujour") or {}
            name = saint.get("nom")
            if isinstance(name, str) and name.strip():
                description = saint.get("description")
                link = saint.get("lien")
                events.append(
                    normalize_event(
                        event_id=f"nominis:{current.isoformat()}",
                        title=name,
                        start=current.isoformat(),
                        all_day=True,
                        event_type="saint",
                        display="info",
                        description=_plain_text(description) if isinstance(description, str) else None,
                        metadata={"url": link.replace("http://", "https://")}
                        if isinstance(link, str)
                        else None,
                    )
                )
            current += timedelta(days=1)
        if search:
            events = [event for event in events if search.casefold() in event["title"].casefold()]
        return events
