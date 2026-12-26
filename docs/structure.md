## Project Structure

django-calendar is a single Django app. ProviderKit catalogs connector types.
Persisted models store profiles, personal connections, and public sources.

### General Structure

```
django-calendar/
├── src/
│   └── django_calendar/
│       ├── __init__.py
│       ├── apps.py
│       ├── conf.py              # DJANGO_CALENDAR defaults
│       ├── owners.py            # Owner resolution
│       ├── events.py            # js-calendar event contract
│       ├── sources.py           # REST source descriptors and loading
│       ├── platform.py          # Platform processors and mapping
│       ├── ics.py               # Parse, generate, and export ICS
│       ├── http.py              # urllib helpers
│       ├── oauth.py             # Google and Microsoft OAuth
│       ├── registry.py          # Provider discovery
│       ├── urls.py
│       ├── models/
│       │   ├── profile.py
│       │   ├── connection.py
│       │   ├── public.py
│       │   └── provider.py      # Virtual ProviderKit model
│       ├── providers/
│       │   ├── base.py
│       │   ├── calendars/           # user event providers
│       │   │   ├── ics_url.py
│       │   │   ├── caldav.py
│       │   │   ├── apple_icloud.py
│       │   │   ├── google_calendar.py
│       │   │   └── microsoft_outlook.py
│       │   └── enrichments/
│       │       ├── worldwide/       # global/holidays
│       │       │   └── holidays.py
│       │       └── europe/
│       │           └── fr/          # europe/fr/...
│       │               ├── holidays.py
│       │               ├── school_holidays.py
│       │               └── saints.py
│       ├── views/
│       ├── admin/
│       ├── templatetags/calendar.py
│       ├── templates/django_calendar/
│       └── static/django_calendar/
├── tests/
│   ├── meetings/            # Meeting events and processor
│   ├── tasks/               # Task events and processor
│   └── platform.py          # Groups both processors
├── docs/
├── pyproject.toml
└── README.md
```

### Key Modules

- **conf.py**: merges `DJANGO_CALENDAR` with defaults
- **owners.py**: resolves the calendar owner from the request
- **sources.py**: builds js-calendar REST sources and loads events
- **platform.py**: calls processors and maps objects to events
- **ics.py**: RFC 5545 parse and generate helpers
- **providers/calendars/**: user event connectors
- **providers/enrichments/**: global and regional public overlays
- **models/provider.py**: virtual `CalendarProviderModel` for admin

### Package data

Templates and static files ship with the wheel:

- `templates/django_calendar/`
- `static/django_calendar/js/js-calendar-web-component.js`
- `static/django_calendar/css/full.css`

The vendored web component is pinned to `@octolo/js-calendar` 0.1.0.
