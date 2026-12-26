from __future__ import annotations

from typing import Any
from urllib.parse import quote, urlencode

from django_calendar.events import normalize_event
from django_calendar.oauth import (
    fetch_authorized_json,
    refresh_access_token,
    revoke_oauth_token,
    token_expired,
)
from django_calendar.providers.base import CalendarProvider

GOOGLE_API = "https://www.googleapis.com/calendar/v3"


class GoogleCalendarProvider(CalendarProvider):
    name = "google_calendar"
    display_name = "Google Calendar"
    description = "Google Calendar via OAuth"
    kind = "personal"
    family = "calendar"
    auth = "oauth"
    config_keys = ["CLIENT_ID", "CLIENT_SECRET"]
    documentation_url = "https://developers.google.com/calendar/api"

    def list_calendars(
        self,
        *,
        connection: Any | None = None,
        config: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        if connection is None:
            raise ValueError("Google Calendar requires a user connection")
        access_token = self._access_token(connection)
        calendars = []
        page_token = ""
        while True:
            query = {"maxResults": "250"}
            if page_token:
                query["pageToken"] = page_token
            payload = fetch_authorized_json(
                f"{GOOGLE_API}/users/me/calendarList?{urlencode(query)}",
                access_token,
            )
            for item in payload.get("items") or []:
                calendars.append(
                    {
                        "id": str(item.get("id")),
                        "label": str(item.get("summary") or item.get("id")),
                        "primary": bool(item.get("primary")),
                    }
                )
            page_token = str(payload.get("nextPageToken") or "")
            if not page_token:
                break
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
            raise ValueError("Google Calendar requires a user connection")
        access_token = self._access_token(connection)
        events = []
        for calendar in self.list_calendars(connection=connection):
            events.extend(
                self._calendar_events(
                    access_token,
                    calendar["id"],
                    start,
                    end,
                    search,
                )
            )
        return events

    def refresh_credentials(self, connection: Any) -> dict[str, Any]:
        self._access_token(connection)
        return connection.get_credentials()

    def revoke(self, connection: Any) -> bool:
        return revoke_oauth_token(self.name, connection.get_credentials())

    def _calendar_events(
        self,
        access_token: str,
        calendar_id: str,
        start: str,
        end: str,
        search: str | None,
    ) -> list[dict[str, Any]]:
        query = {
            "singleEvents": "true",
            "orderBy": "startTime",
            "timeMin": f"{start}T00:00:00Z",
            "timeMax": f"{end}T00:00:00Z",
            "maxResults": "250",
        }
        if search:
            query["q"] = search
        events = []
        page_token = ""
        encoded_id = quote(calendar_id, safe="")
        while True:
            page_query = dict(query)
            if page_token:
                page_query["pageToken"] = page_token
            payload = fetch_authorized_json(
                f"{GOOGLE_API}/calendars/{encoded_id}/events?{urlencode(page_query)}",
                access_token,
            )
            for item in payload.get("items") or []:
                start_info = item.get("start") or {}
                end_info = item.get("end") or {}
                all_day = "date" in start_info
                events.append(
                    normalize_event(
                        event_id=f"{calendar_id}:{item.get('id')}",
                        title=str(item.get("summary") or "(untitled)"),
                        start=str(start_info.get("date") or start_info.get("dateTime")),
                        end=str(end_info.get("date") or end_info.get("dateTime") or "") or None,
                        all_day=all_day,
                        description=item.get("description"),
                        location=item.get("location"),
                    )
                )
            page_token = str(payload.get("nextPageToken") or "")
            if not page_token:
                break
        return events

    def _access_token(self, connection: Any) -> str:
        credentials = connection.get_credentials()
        if credentials.get("access_token") and not token_expired(credentials):
            return str(credentials["access_token"])
        refresh_token = credentials.get("refresh_token")
        if not refresh_token:
            raise ValueError("Google Calendar connection is missing a refresh token")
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
