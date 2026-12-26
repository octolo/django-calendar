from __future__ import annotations

import base64
from typing import Any

from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException

from django_calendar.events import filter_range, filter_search
from django_calendar.http import CalendarHttpError, request
from django_calendar.ics import parse_ics_events
from django_calendar.providers.base import CalendarProvider

DAV_NS = {"d": "DAV:", "c": "urn:ietf:params:xml:ns:caldav"}


def _caldav_stamp(day: str) -> str:
    return day.replace("-", "") + "T000000Z"


class CaldavProvider(CalendarProvider):
    name = "caldav"
    display_name = "CalDAV"
    description = "CalDAV calendar"
    kind = "personal"
    family = "calendar"
    auth = "caldav"
    documentation_url = "https://datatracker.ietf.org/doc/html/rfc4791"
    default_url = ""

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
        url = credentials.get("url") or (config or {}).get("url") or self.default_url
        username = credentials.get("username") or ""
        password = credentials.get("password") or ""
        if not url:
            raise ValueError("CalDAV URL is required")
        body = f"""<?xml version="1.0" encoding="utf-8" ?>
<c:calendar-query xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav">
  <d:prop>
    <d:getetag/>
    <c:calendar-data/>
  </d:prop>
  <c:filter>
    <c:comp-filter name="VCALENDAR">
      <c:comp-filter name="VEVENT">
        <c:time-range start="{_caldav_stamp(start)}" end="{_caldav_stamp(end)}"/>
      </c:comp-filter>
    </c:comp-filter>
  </c:filter>
</c:calendar-query>
"""
        headers = {
            "Depth": "1",
            "Content-Type": "application/xml; charset=utf-8",
        }
        if username or password:
            token = base64.b64encode(f"{username}:{password}".encode()).decode("ascii")
            headers["Authorization"] = f"Basic {token}"
        _status, payload, _headers = request(
            str(url),
            method="REPORT",
            headers=headers,
            data=body.encode("utf-8"),
        )
        events: list[dict[str, Any]] = []
        try:
            root = ElementTree.fromstring(payload)
        except (ElementTree.ParseError, DefusedXmlException) as exc:
            raise CalendarHttpError("Invalid CalDAV response") from exc
        for node in root.findall(".//c:calendar-data", DAV_NS):
            if node.text:
                events.extend(parse_ics_events(node.text, start=start, end=end))
        return filter_search(filter_range(events, start, end), search)
