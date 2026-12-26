# Settings

Project configuration lives in `DJANGO_CALENDAR`. Missing keys use the
defaults in `django_calendar.conf`.

```python
DJANGO_CALENDAR = {
    "OWNER_MODEL": None,  # None => AUTH_USER_MODEL
    "GET_OWNER": "django_calendar.owners.get_request_owner",
    "PUBLIC_CONNECTORS": [],
    "PLATFORM_EVENT_PROCESSORS": [],
    "PLATFORM_EVENT_FIELDS": {
        "id": "id",
        "title": "title",
        "start": "start",
        "end": "end",
        "all_day": "all_day",
        "description": "description",
        "location": "location",
    },
    "PLATFORM_EVENT_MAPPER": None,
    "LOGIN_REQUIRED": True,
    "CACHE_SECONDS": 0,
    "ENCRYPTION_KEY": None,
    "ENCRYPTION_KEY_ID": "default",
    "ENCRYPTION_KEYS": {},
    "OAUTH_REDIRECT_URI": None,
    "OAUTH_STATE_TTL": 600,
    "PROVIDER_PACKAGES": [],
    "ICS_PRODID": "-//Octolo//django-calendar//FR",
    "ICS_TZID": "Europe/Paris",
    "ICS_UID_DOMAIN": "django-calendar",
}
```

OAuth client credentials are read from `PROVIDERKIT_PROVIDERS_CONFIG`:

```python
PROVIDERKIT_PROVIDERS_CONFIG = {
    "google_calendar": {"CLIENT_ID": "...", "CLIENT_SECRET": "..."},
    "microsoft_outlook": {"CLIENT_ID": "...", "CLIENT_SECRET": "..."},
}
```

## Owner

The default owner is the authenticated user. `GET_OWNER` is an import path
called with the request and must return the owner instance or `None`.

If `OWNER_MODEL` is not `AUTH_USER_MODEL`, provide a `GET_OWNER` hook that
returns that model. `CalendarProfile` and `CalendarConnection` use the owner
model as their foreign key.

## Calendar profile

`CalendarProfile` is one-to-one with the owner. It stores:

- `time_zone`
- `locale`
- `week_starts_on`
- `view`
- `paginate_events`
- `page_size`

The first authenticated config request creates the profile when it is missing.

## Install

```python
INSTALLED_APPS = [
    "django_boosted",
    "django_providerkit",
    "django_calendar",
]

`CalendarProfile`, `CalendarConnection`, and `PublicCalendarSource` use
`django_boosted.AuditMixin`. Add
`django_boosted.middleware.CurrentUserMiddleware` after
`AuthenticationMiddleware`.

urlpatterns = [
    path("calendar/", include("django_calendar.urls")),
]
```

`ENCRYPTION_KEY` is a Fernet key used to encrypt connection secrets. Do not
reuse Django `SECRET_KEY`. `ENCRYPTION_KEYS` can hold previous keys during
rotation. `OAUTH_REDIRECT_URI` pins the callback URL when it is set.

The models exist in code. Create the tables with the project's own migration
workflow. New connection fields are `external_account_id`, `account_email`,
and `key_version`. The persisted models also store `created_by`,
`updated_by`, `created_at`, and `updated_at`.
