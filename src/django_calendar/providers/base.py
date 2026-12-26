"""Base calendar connector discovered by ProviderKit."""

from __future__ import annotations

from typing import Any

from providerkit import ProviderBase

EVENT_FIELDS = {
    "id": {"label": "ID", "description": "Event identifier", "format": "str"},
    "title": {"label": "Title", "description": "Event title", "format": "str"},
    "start": {"label": "Start", "description": "Event start", "format": "str"},
    "end": {"label": "End", "description": "Event end", "format": "str"},
    "allDay": {"label": "All day", "description": "All-day flag", "format": "bool"},
}


class CalendarProvider(ProviderBase):
    """Common contract for personal calendars and public enrichments."""

    abstract = True
    name = "calendar"
    display_name = "Calendar"
    description = "Calendar connector"
    required_packages: list[str] = []
    config_prefix = "DJANGO_CALENDAR"
    kind = "personal"
    family = "calendar"
    region = ""
    auth = "none"
    readable = True
    writable = False
    _default_services_cfg = {
        "list_events": {
            "label": "List events",
            "description": "List calendar events overlapping a date range",
            "fields": EVENT_FIELDS,
        }
    }

    def list_calendars(
        self,
        *,
        connection: Any | None = None,
        config: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        calendar_id = getattr(connection, "remote_calendar_id", None) or "default"
        return [{"id": str(calendar_id), "label": self.display_name, "primary": True}]

    def list_events(
        self,
        *,
        start: str,
        end: str,
        connection: Any | None = None,
        config: dict[str, Any] | None = None,
        search: str | None = None,
    ) -> list[dict[str, Any]]:
        raise NotImplementedError(f"{self.name} does not implement list_events")

    def refresh_credentials(self, connection: Any) -> dict[str, Any]:
        return connection.get_credentials()

    def revoke(self, connection: Any) -> bool:
        return True
