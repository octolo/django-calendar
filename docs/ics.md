# ICS service

`django_calendar.ics` parses inbound iCalendar feeds and generates RFC 5545
payloads. The API follows the Octolo `helpers.ics` service: one event or a
full calendar, with timezone, organizer, attendees, contact, and URLs.

## Generate one event

```python
from datetime import datetime
from zoneinfo import ZoneInfo

from django_calendar.ics import generate_ics

payload = generate_ics(
    uid="meeting-uid",
    title="Réunion Projet",
    date=datetime(2026, 6, 20, 14, 0, tzinfo=ZoneInfo("Europe/Paris")),
    end=datetime(2026, 6, 20, 15, 0, tzinfo=ZoneInfo("Europe/Paris")),
    location="Paris",
    description="Réunion d'équipe",
    url="https://meet.example.test/abc",
    contact={"name": "Jean Martin", "email": "contact@example.com"},
    organizer={"name": "Jean Martin", "email": "jean.martin@example.com"},
    attendees=[{"name": "Alice Dupont", "email": "alice@example.com"}],
)
```

Defaults:

- timezone `Europe/Paris`
- end time two hours after start when `end` is omitted
- UID suffix `@django-calendar` unless the UID already contains `@`
- `METHOD:PUBLISH`

`generate_ics_file` writes the same payload to a temporary `.ics` file.

## Generate a calendar

```python
from django_calendar.ics import generate_calendar_ics

payload = generate_calendar_ics(
    [
        {
            "id": "meet-1",
            "title": "Séance",
            "start": "2026-06-20T14:00:00+02:00",
            "end": "2026-06-20T16:00:00+02:00",
        },
        {
            "id": "vote-1",
            "title": "Période de vote",
            "start": "2026-06-13",
            "end": "2026-06-21",
            "allDay": True,
        },
    ],
    name="Assemblée",
)
```

Timed events emit `TZID` and a `VTIMEZONE` built from `zoneinfo`. UTC events
use the `Z` suffix. All-day `DTEND` is exclusive, matching js-calendar.

## Parse

```python
from django_calendar.ics import parse_ics, parse_ics_events

events = parse_ics_events(payload, start="2026-02-01", end="2026-03-01")
calendar = parse_ics(payload)
```

The parser unfolds lines, reads `DTSTART` / `DTEND` / `DURATION`, converts
`TZID` values, expands `RRULE` / `EXDATE` on the requested range, and skips
`STATUS:CANCELLED` events.

## HTTP export

Authenticated users can download:

- `/calendar/ics/?from=2026-01-01&to=2027-01-01`
- `/calendar/sources/platform/ics/?from=2026-02-01&to=2026-03-01`

Export settings: `ICS_PRODID`, `ICS_TZID`, `ICS_UID_DOMAIN`. The owner profile
timezone is used when it is set.
