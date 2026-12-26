# django-calendar

Django integration for [js-calendar](https://github.com/octolo/js-calendar).
The library mounts the calendar widget, exposes REST sources compatible with
js-calendar, and manages personal connectors plus public feeds through
ProviderKit.

Full documentation is in [docs/README.md](docs/README.md).

## Installation

```bash
pip install django-calendar
```

```python
INSTALLED_APPS = [
    ...
    "django_boosted",
    "django_providerkit",
    "django_calendar",
]

Add `django_boosted.middleware.CurrentUserMiddleware` after
`AuthenticationMiddleware` so persisted models record `created_by` and
`updated_by`.

urlpatterns = [
    path("calendar/", include("django_calendar.urls")),
]
```

The default owner is `AUTH_USER_MODEL`. Override it with
`DJANGO_CALENDAR["OWNER_MODEL"]` and `DJANGO_CALENDAR["GET_OWNER"]`.

## Personal connectors

Each owner can attach several connections:

- ICS URL
- CalDAV
- Apple iCloud
- Google Calendar
- Microsoft Outlook

OAuth client credentials are read from `PROVIDERKIT_PROVIDERS_CONFIG`.
Set `DJANGO_CALENDAR["ENCRYPTION_KEY"]` to a Fernet key before storing
connections. Do not reuse Django `SECRET_KEY`.

## Public enrichments

Public enrichments are not attached to an owner. Configure them in
`DJANGO_CALENDAR["PUBLIC_CONNECTORS"]` or in `PublicCalendarSource`:

- `global/holidays`
- `europe/fr/holidays`
- `europe/fr/saints` (`display: info`)
- `europe/fr/school_holidays`

## Platform events

```python
DJANGO_CALENDAR = {
    "PLATFORM_EVENT_PROCESSORS": [
        "myapp.calendar.platform_events",
    ],
}

def platform_events(*, request, owner, start, end, profile, search=None):
    return Meeting.objects.filter(...)
```

The processor must return a Django manager, queryset, or iterable of events.
Each host app can filter its own models, then a grouping processor can merge
those results into the platform source that shows every calendar event.
Pagination follows the owner calendar profile (`paginate_events`, `page_size`).

## ICS service

`django_calendar.ics` parses inbound feeds and generates iCalendar files:

```python
from django_calendar.ics import generate_ics, parse_ics_events

payload = generate_ics(
    uid="meeting-uid",
    title="Réunion Projet",
    date=start,
    end=end,
    location="Paris",
    organizer={"name": "Jean Martin", "email": "jean@example.com"},
    attendees=[{"name": "Alice", "email": "alice@example.com"}],
)
events = parse_ics_events(payload.decode("utf-8"))
```

Authenticated downloads:

- `GET /calendar/ics/?from=&to=`
- `GET /calendar/sources/<source_id>/ics/?from=&to=`

See [docs/ics.md](docs/ics.md) for the generate and parse API.

## Documentation

- [docs/settings.md](docs/settings.md)
- [docs/connectors.md](docs/connectors.md)
- [docs/http.md](docs/http.md)
- [docs/platform.md](docs/platform.md)
- [docs/compatibility.md](docs/compatibility.md)

## License

MIT
