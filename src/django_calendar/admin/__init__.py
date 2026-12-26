"""Admin registrations for django-calendar."""

from django.contrib import admin

_REGISTERED = False


def register_admin() -> None:
    global _REGISTERED
    if _REGISTERED:
        return
    from django_calendar.admin.connection import CalendarConnectionAdmin
    from django_calendar.admin.profile import CalendarProfileAdmin
    from django_calendar.admin.provider import CalendarProviderAdmin
    from django_calendar.admin.public import PublicCalendarSourceAdmin
    from django_calendar.models import (
        CalendarConnection,
        CalendarProfile,
        CalendarProviderModel,
        PublicCalendarSource,
    )

    admin.site.register(CalendarProfile, CalendarProfileAdmin)
    admin.site.register(CalendarConnection, CalendarConnectionAdmin)
    admin.site.register(PublicCalendarSource, PublicCalendarSourceAdmin)
    admin.site.register(CalendarProviderModel, CalendarProviderAdmin)
    _REGISTERED = True
