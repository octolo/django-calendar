# HTTP surface

Include the URLs with:

```python
path("calendar/", include("django_calendar.urls"))
```

Authenticated endpoints resolve the owner through `GET_OWNER`. When
`LOGIN_REQUIRED` is true, the calendar page redirects anonymous users to login.

## Pages

| Path | Name | Role |
| --- | --- | --- |
| `/calendar/` | `django_calendar:calendar` | Calendar page |
| `/calendar/connections/` | `django_calendar:connections` | Owner connections |
| `/calendar/connections/new/` | `django_calendar:connection_create` | Create a connection |
| `/calendar/connections/<id>/delete/` | `django_calendar:connection_delete` | Delete a connection |
| `/calendar/connections/<id>/oauth/` | `django_calendar:oauth_start` | Start OAuth |
| `/calendar/oauth/callback/` | `django_calendar:oauth_callback` | Finish OAuth |

The `{% calendar %}` tag mounts `<js-calendar>` and points it at
`/calendar/config/`.

## JSON API

| Path | Role |
| --- | --- |
| `GET /calendar/config/` | Profile and REST sources |
| `GET /calendar/providers/` | Connector catalog |
| `GET /calendar/sources/<source_id>/events/?from=&to=&search=` | Events for one source |

A REST source looks like:

```python
{
    "id": "connection-12",
    "label": "Google — perso",
    "url": "/calendar/sources/connection-12/events/",
    "range": {"startParam": "from", "endParam": "to", "format": "day"},
    "pagination": {"type": "none"},
}
```

The config payload never includes credentials.

## ICS downloads

| Path | Role |
| --- | --- |
| `GET /calendar/ics/?from=&to=` | All visible sources |
| `GET /calendar/sources/<source_id>/ics/?from=&to=` | One source |

ICS export loads the full range. Platform pagination does not hide events
from the download.

## Cache

`CACHE_SECONDS` caches source event payloads per owner, source, and range.
The default is 30 seconds.
