# Release 0.1.0

django-calendar 0.1.0 is the first js-calendar integration release.

## Supported set

- Python 3.11 and 3.12
- Django 5.2
- SQLite in the test suite
- Vendored js-calendar 0.1.0 web component and CSS

## Public surface

- Calendar page and `{% calendar %}`
- REST config, providers, and source events
- Personal connections and OAuth start/callback
- Public sources from settings or `PublicCalendarSource`
- Platform processors
- ICS parse, generate, and download

## Limitations

- Sources are read-only
- Live fetch of the visible range; optional cache is off by default
- No remote create, update, or delete
- No bidirectional sync
- Models are updated in code; migrations are left to the host project
