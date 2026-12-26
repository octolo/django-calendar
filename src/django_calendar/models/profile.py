from django.db import models
from django.utils.translation import gettext_lazy as _
from django_boosted import AuditMixin

from django_calendar.conf import get_owner_model_label


class CalendarProfile(AuditMixin, models.Model):
    owner = models.OneToOneField(
        get_owner_model_label(),
        on_delete=models.CASCADE,
        related_name="calendar_profile",
        verbose_name=_("Owner"),
    )
    time_zone = models.CharField(max_length=64, default="UTC", verbose_name=_("Time zone"))
    locale = models.CharField(max_length=16, default="fr-FR", verbose_name=_("Locale"))
    week_starts_on = models.PositiveSmallIntegerField(default=1, verbose_name=_("Week starts on"))
    view = models.CharField(max_length=16, default="month", verbose_name=_("View"))
    paginate_events = models.BooleanField(default=False, verbose_name=_("Paginate platform events"))
    page_size = models.PositiveIntegerField(default=100, verbose_name=_("Page size"))

    class Meta:
        verbose_name = _("Calendar profile")
        verbose_name_plural = _("Calendar profiles")

    def __str__(self) -> str:
        return f"Calendar profile for {self.owner}"


def get_or_create_profile(owner: models.Model) -> CalendarProfile:
    profile, _created = CalendarProfile.objects.get_or_create(owner=owner)
    return profile
