# Connectors

ProviderKit discovers `CalendarProvider` subclasses under
`django_calendar.providers`. Each provider declares `kind`, `family`,
`region`, `auth`, and `list_events`.

The virtual admin model is `CalendarProviderModel`. It lists connector types.
It does not store user accounts.

## Tree

```
providers/
    calendars/                      # user event providers
        ics_url.py
        caldav.py
        apple_icloud.py
        google_calendar.py
        microsoft_outlook.py
    enrichments/
        worldwide/                  # global overlays
            holidays.py             # global/holidays
        europe/
            fr/                     # europe/fr/...
                holidays.py
                school_holidays.py
                saints.py
```

Another country follows the same pattern, for example
`enrichments/europe/de/school_holidays.py` named `europe/de/school_holidays`.
Election periods or other civic overlays belong next to the country holidays,
such as `europe/fr/elections`.

## Personal calendars

Personal connectors attach to an owner through `CalendarConnection`. One owner
can create several connections of the same type.

| Name | Auth | Notes |
| --- | --- | --- |
| `ics_url` | URL | Read-only iCalendar feed |
| `caldav` | CalDAV | URL, username, password |
| `apple_icloud` | CalDAV | Preset `https://caldav.icloud.com` |
| `google_calendar` | OAuth | Read-only Calendar API |
| `microsoft_outlook` | OAuth | Read-only Graph calendar view |

Connection source ids are `connection-<pk>`.

## Public enrichments

Public sources have no owner. They overlay the calendar with holidays, saints,
school vacations, or similar civic dates.

| Name | Region | Config | Notes |
| --- | --- | --- | --- |
| `global/holidays` | `global` | `COUNTRY` | date.nager.at |
| `europe/fr/holidays` | `europe/fr` | `ZONE` | calendrier.api.gouv.fr |
| `europe/fr/saints` | `europe/fr` | none | `display: info`, at most 62 days |
| `europe/fr/school_holidays` | `europe/fr` | `ACADEMY` | data.education.gouv.fr |

Older names still resolve: `nager_holidays`, `french_holidays`,
`nominis_saints`, and `french_school_holidays`.

Configure defaults in settings:

```python
DJANGO_CALENDAR = {
    "PUBLIC_CONNECTORS": [
        {
            "provider": "global/holidays",
            "slug": "holidays-fr",
            "label": "Jours fériés",
            "config": {"COUNTRY": "FR"},
        },
        {
            "provider": "europe/fr/school_holidays",
            "slug": "school-holidays-paris",
            "label": "Vacances scolaires",
            "config": {"ACADEMY": "Paris"},
        },
    ],
}
```

`PublicCalendarSource` can enable or override a source without a redeploy.
A database slug wins over a settings slug with the same name. Public source
ids are `public-<slug>`.

Google and Outlook discover calendars with `list_calendars`, follow
provider pagination, and expose `revoke` on disconnect.

## Adding a connector

1. Place a user calendar under `providers/calendars/`.
2. Place a public overlay under `providers/enrichments/<region>/`.
3. Subclass `CalendarProvider`.
4. Set `name` to the path-like identifier, plus `kind`, `family`, `region`, and `auth`.
5. Implement `list_events`. Optionally implement `list_calendars`,
   `refresh_credentials`, and `revoke`.
6. Return js-calendar events from `django_calendar.events.normalize_event`.
7. Keep the class name containing `Provider` so ProviderKit discovery finds it.

A host application can add connectors without editing this package:

```python
DJANGO_CALENDAR = {
    "PROVIDER_PACKAGES": ["myapp"],
}
```

`myapp/providers/` is then scanned like `django_calendar.providers`. A
connector can also be registered at startup:

```python
from django_calendar.registry import register_calendar_provider

register_calendar_provider(MyCalendarProvider)
```
