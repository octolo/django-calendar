## Project Purpose

**django-calendar** is the Django bridge to [js-calendar](https://github.com/octolo/js-calendar).
It mounts the calendar widget, exposes same-origin REST sources, and keeps
OAuth tokens and remote credentials on the server.

### Core Functionality

1. **Widget**:
   - Vendored js-calendar web component and CSS
   - `{% calendar %}` template tag and `/calendar/` page
   - `GET /calendar/config/` describes locale, timezone, view, and REST sources

2. **Provider catalog**:
   - `CalendarProvider` types discovered by django-providerkit
   - Personal calendars: ICS URL, CalDAV, Apple iCloud, Google Calendar, Microsoft Outlook
   - Public enrichments: `global/holidays`, `europe/fr/holidays`, `europe/fr/saints`, `europe/fr/school_holidays`

3. **Owner connections**:
   - Default owner is `AUTH_USER_MODEL`
   - `CalendarConnection` stores several calendars per owner
   - Credentials stay in Django and never appear in the JavaScript config
   - Persisted models use `django_boosted.AuditMixin`

4. **Public sources**:
   - No owner foreign key
   - Configured in `DJANGO_CALENDAR["PUBLIC_CONNECTORS"]` or `PublicCalendarSource`

5. **Platform events**:
   - Processors return a Django manager, queryset, or iterable of events
   - Mapping to the js-calendar event contract
   - Optional page pagination from the owner profile

6. **ICS service**:
   - Parse inbound iCalendar feeds
   - Generate invites and multi-event calendars
   - Download a source or the full calendar as `.ics`

### Use Cases

- Show a user calendar that mixes Google, Outlook, ICS, and platform meetings
- Proxy public holidays and saints without exposing third-party URLs to the browser
- Generate meeting invitations from Django models
- Keep calendar secrets on the server while js-calendar stays frontend-only
