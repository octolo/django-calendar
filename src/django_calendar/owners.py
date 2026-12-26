"""Resolve the calendar owner for the current request."""

from __future__ import annotations

from typing import Any

from django.apps import apps
from django.contrib.auth.models import AnonymousUser
from django.http import HttpRequest

from django_calendar.conf import get_calendar_setting, get_owner_model_label, load_callable


def get_owner_model() -> type[Any]:
    label = get_owner_model_label()
    return apps.get_model(label)


def get_request_owner(request: HttpRequest) -> Any | None:
    user = getattr(request, "user", None)
    if user is None or isinstance(user, AnonymousUser) or not user.is_authenticated:
        return None
    owner_model = get_owner_model()
    if isinstance(user, owner_model):
        return user
    return None


def resolve_owner(request: HttpRequest) -> Any | None:
    getter = load_callable(get_calendar_setting("GET_OWNER"))
    if getter is None:
        return get_request_owner(request)
    return getter(request)
