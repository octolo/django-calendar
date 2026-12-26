from django.urls import path

from django_calendar.views import (
    calendar_config,
    calendar_ics,
    calendar_page,
    connection_create,
    connection_delete,
    connection_list,
    list_providers,
    oauth_callback,
    oauth_start,
    source_events,
    source_ics,
)

app_name = "django_calendar"

urlpatterns = [
    path("", calendar_page, name="calendar"),
    path("config/", calendar_config, name="config"),
    path("providers/", list_providers, name="providers"),
    path("ics/", calendar_ics, name="ics"),
    path("sources/<str:source_id>/events/", source_events, name="source_events"),
    path("sources/<str:source_id>/ics/", source_ics, name="source_ics"),
    path("connections/", connection_list, name="connections"),
    path("connections/new/", connection_create, name="connection_create"),
    path("connections/<int:connection_id>/delete/", connection_delete, name="connection_delete"),
    path("connections/<int:connection_id>/oauth/", oauth_start, name="oauth_start"),
    path("oauth/callback/", oauth_callback, name="oauth_callback"),
]
