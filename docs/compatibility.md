# Compatibility

This document is the contract for supported versions and the public API.
`pyproject.toml`, CI, and this file describe the same support.

## Versions

| Component | Supported now | Where it is declared |
| --- | --- | --- |
| Python | 3.11, 3.12 | `requires-python`, classifiers, CI matrix |
| Django | 5.2 | `Django>=5.2,<6.0`, classifiers, CI matrix |
| django-boosted | 1.4+ | `django-boosted>=1.4.0` |
| Database | SQLite | `tests/settings.py` and the test suite |
| js-calendar assets | 0.1.0 | vendored static files |

CI installs each Python version with Django 5.2 and runs the suite on SQLite.

## Public imports

| Import | Role |
| --- | --- |
| `django_calendar` | Package version |
| `django_calendar.ics` | ICS parse and generate service |
| `django_calendar.models` | `CalendarProfile`, `CalendarConnection`, `PublicCalendarSource`, `CalendarProviderModel` |
| `django_calendar.urls` | URL include, namespace `django_calendar` |

## Runtime contract

- js-calendar loads each source through REST query params `from` and `to`. The end date is exclusive.
- Timed events use ISO timestamps. All-day events use civil dates.
- Sources are read-only in 0.1.0: `editable` and `creatable` are false.
- Platform pagination, when enabled, returns `{results, count}` and js-calendar keeps requesting pages.

## Out of scope for 0.1.0

- Remote event create, update, or delete
- Bidirectional sync and Google webhooks
- Vue or React packages
- Automatic migrations
