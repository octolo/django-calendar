"""Settings helpers for django-calendar."""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.utils.module_loading import import_string

DEFAULTS: dict[str, Any] = {
    "OWNER_MODEL": None,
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


def get_calendar_settings() -> dict[str, Any]:
    configured = getattr(settings, "DJANGO_CALENDAR", None) or {}
    merged = dict(DEFAULTS)
    merged.update(configured)
    return merged


def get_calendar_setting(name: str) -> Any:
    return get_calendar_settings()[name]


def get_owner_model_label() -> str:
    configured = get_calendar_setting("OWNER_MODEL")
    return configured or settings.AUTH_USER_MODEL


def load_callable(path: str | None) -> Any:
    if not path:
        return None
    return import_string(path)
