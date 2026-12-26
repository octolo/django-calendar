from __future__ import annotations

from typing import Any
from urllib.parse import quote, urlencode, urlparse

from django_calendar.events import normalize_event
from django_calendar.oauth import (
    fetch_authorized_json,
    refresh_access_token,
    token_expired,
)
from django_calendar.providers.base import CalendarProvider

GRAPH = "https://graph.microsoft.com/v1.0"


class MicrosoftOutlookProvider(CalendarProvider):
    name = "microsoft_outlook"
    display_name = "Microsoft Outlook"
    description = "Microsoft Outlook calendar via OAuth"
    kind = "personal"
    family = "calendar"
    auth = "oauth"
    config_keys = ["CLIENT_ID", "CLIENT_SECRET"]
    documentation_url = "https://learn.microsoft.com/graph/api/calendar-list-calendarview"

    def list_calendars(
        self,
        *,
        connection: Any | None = None,
        config: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        if connection is None:
            raise ValueError("Outlook requires a user connection")
        access_token = self._access_token(connection)
        calendars = []
        url = f"{GRAPH}/me/calendars"
        while url:
            payload = self._graph_page(url, access_token)
            for item in payload.get("value") or []:
                calendars.append(
                    {
                        "id": str(item.get("id")),
                        "label": str(item.get("name") or item.get("id")),
                        "primary": bool(item.get("isDefaultCalendar")),
                    }
                )
            url = str(payload.get("@odata.nextLink") or "")
        return calendars

    def list_events(
        self,
        *,
        start: str,
        end: str,
        connection: Any | None = None,
        config: dict[str, Any] | None = None,
        search: str | None = None,
    ) -> list[dict[str, Any]]:
        if connection is None:
            raise ValueError("Outlook requires a user connection")
        access_token = self._access_token(connection)
        events = []
        for calendar in self.list_calendars(connection=connection):
            events.extend(
                self._calendar_events(access_token, calendar["id"], start, end, search)
            )
        return events

    def refresh_credentials(self, connection: Any) -> dict[str, Any]:
        self._access_token(connection)
        return connection.get_credentials()

    def _calendar_events(
        self,
        access_token: str,
        calendar_id: str,
        start: str,
        end: str,
        search: str | None,
    ) -> list[dict[str, Any]]:
        query = urlencode(
            {
                "startDateTime": f"{start}T00:00:00Z",
                "endDateTime": f"{end}T00:00:00Z",
            }
        )
        url = f"{GRAPH}/me/calendars/{quote(calendar_id, safe='')}/calendarView?{query}"
        events = []
        while url:
            payload = self._graph_page(url, access_token)
            for item in payload.get("value") or []:
                start_info = item.get("start") or {}
                end_info = item.get("end") or {}
                all_day = bool(item.get("isAllDay"))
                start_value = str(start_info.get("dateTime") or "")
                end_value = str(end_info.get("dateTime") or "")
                if all_day:
                    start_value = start_value[:10]
                    end_value = end_value[:10]
                elif start_value and not start_value.endswith("Z") and "+" not in start_value:
                    start_value = f"{start_value}Z"
                    if end_value:
                        end_value = f"{end_value}Z"
                title = str(item.get("subject") or "(untitled)")
                if search and search.casefold() not in title.casefold():
                    continue
                events.append(
                    normalize_event(
                        event_id=f"{calendar_id}:{item.get('id')}",
                        title=title,
                        start=start_value,
                        end=end_value or None,
                        all_day=all_day,
                        description=(item.get("bodyPreview") or None),
                        location=((item.get("location") or {}).get("displayName") or None),
                    )
                )
            url = str(payload.get("@odata.nextLink") or "")
        return events

    def _graph_page(self, url: str, access_token: str) -> dict[str, Any]:
        host = urlparse(url).hostname or ""
        if host != "graph.microsoft.com":
            raise ValueError("Outlook pagination URL is not allowed")
        payload = fetch_authorized_json(url, access_token)
        if not isinstance(payload, dict):
            raise TypeError("Invalid Outlook response")
        return payload

    def _access_token(self, connection: Any) -> str:
        credentials = connection.get_credentials()
        if credentials.get("access_token") and not token_expired(credentials):
            return str(credentials["access_token"])
        refresh_token = credentials.get("refresh_token")
        if not refresh_token:
            raise ValueError("Outlook connection is missing a refresh token")
        refreshed = refresh_access_token(
            provider_name=self.name,
            client_id=str(self._get_config_or_env("CLIENT_ID") or ""),
            client_secret=str(self._get_config_or_env("CLIENT_SECRET") or ""),
            refresh_token=str(refresh_token),
        )
        credentials.update(refreshed)
        connection.set_credentials(credentials)
        connection.save(update_fields=["credentials"])
        return str(credentials["access_token"])
