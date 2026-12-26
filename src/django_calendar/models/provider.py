"""Virtual model for calendar providers."""

from django.db import models
from django.utils.translation import gettext_lazy as _
from django_providerkit.managers import BaseProviderManager
from django_providerkit.models.define import define_provider_fields, define_service_fields
from virtualqueryset.models import VirtualModel

services = ["list_events"]


@define_provider_fields(primary_key="name")
@define_service_fields(services)
class CalendarProviderModel(VirtualModel):
    """Virtual model representing a calendar connector type."""

    name: models.CharField = models.CharField(
        max_length=255,
        verbose_name=_("Name"),
        help_text=_("Provider name"),
        primary_key=True,
    )
    objects = BaseProviderManager(package_name="django_calendar")

    class Meta:
        managed = False
        app_label = "django_calendar"
        verbose_name = _("Calendar provider")
        verbose_name_plural = _("Calendar providers")
        ordering = ["name"]

    def __str__(self) -> str:
        return str(self.display_name or self.name)
