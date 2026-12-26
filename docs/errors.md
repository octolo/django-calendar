# Errors

## HTTP

| Status | When |
| --- | --- |
| 401 | Config, events, providers, or ICS requested without an owner |
| 400 | `from` or `to` missing on an events or ICS endpoint |
| 403 | Source loading raises `PermissionError` |
| 404 | Unknown source id |
| 502 | Provider or processor failure while loading a source |

js-calendar isolates a failing source. One Nominis error does not empty
Google or platform events.

## Provider and processor errors

- A missing ICS or CalDAV URL raises `ValueError`.
- An unknown provider name raises `LookupError`.
- A platform processor that does not return a manager, queryset, or iterable of events raises `TypeError`.
- Remote HTTP failures raise `CalendarHttpError`.
- A CalDAV response that is not safe XML raises `CalendarHttpError`.

## Credentials

Connection credentials stay on the server and are encrypted at rest. They
are excluded from admin display and from `/calendar/config/`. Remote HTTP
errors do not include the fetched URL.
