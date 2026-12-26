# AI Assistant Contract — django-calendar

**Single source of truth for AI-generated work in this repository.**

---

## Project Overview

**django-calendar** is the Django integration for js-calendar. It mounts the
widget, exposes REST sources, catalogs ProviderKit connectors, stores owner
connections, proxies public feeds, maps platform events, and generates ICS.

### Core Functionality

1. **Widget and HTTP** (`views/`, `templates/`, `static/`, `urls.py`)
   - Calendar page, config, events, connections, OAuth, ICS downloads

2. **Providers** (`providers/`)
   - `CalendarProvider.list_events`
   - `calendars/`: ICS, CalDAV, iCloud, Google, Outlook
   - `enrichments/worldwide/`: `global/holidays`
   - `enrichments/europe/fr/`: holidays, school holidays, saints

3. **Models** (`models/`)
   - `CalendarProfile`, `CalendarConnection`, `PublicCalendarSource` use `AuditMixin`
   - Virtual `CalendarProviderModel`

4. **Platform** (`platform.py`)
   - Processors return a manager, queryset, or iterable of events
   - App processors can be grouped into the platform source
   - Pagination follows the owner profile

5. **ICS** (`ics.py`)
   - Parse feeds and generate calendars or invites

---

## Required Rules

- **Language**: English for code, comments, docstrings, docs
- **Simplicity**: Write the simplest solution that works
- **Minimal dependencies**: Prefer Django ORM and standard library
- **Type hints**: All public APIs must have type hints
- **Docstrings**: Google-style for public classes, methods, functions
- **Testing**: pytest with pytest-django
- **Migrations**: Do not create or run migrations unless explicitly asked
- **Secrets**: Never send OAuth tokens or connection credentials to the browser
- **Encryption**: Connection secrets use Fernet via `ENCRYPTION_KEY`, never `SECRET_KEY`
- **Compatibility**: `docs/compatibility.md` is the version contract

---

## Project Structure

```
src/django_calendar/
├── conf.py
├── owners.py
├── sources.py
├── platform.py
├── ics.py
├── models/
├── providers/
│   ├── calendars/
│   └── enrichments/
├── views/
└── static/django_calendar/
```

---

## Do Not

- Recreate the js-calendar engine in Django
- Put Google or Microsoft client secrets in frontend code
- Invent write APIs for remote calendars unless explicitly requested
- Hardcode credentials
- Add dependencies without clear necessity
