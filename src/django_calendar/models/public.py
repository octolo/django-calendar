from django.db import models
from django.utils.translation import gettext_lazy as _
from django_boosted import AuditMixin


class PublicCalendarSource(AuditMixin, models.Model):
    provider_name = models.CharField(max_length=128, verbose_name=_("Provider"))
    slug = models.SlugField(max_length=64, unique=True, verbose_name=_("Slug"))
    label = models.CharField(max_length=255, verbose_name=_("Label"))
    color = models.CharField(max_length=32, blank=True, default="", verbose_name=_("Color"))
    enabled = models.BooleanField(default=True, verbose_name=_("Enabled"))
    display = models.CharField(max_length=16, default="event", verbose_name=_("Display"))
    config = models.JSONField(default=dict, blank=True, verbose_name=_("Config"))

    class Meta:
        verbose_name = _("Public calendar source")
        verbose_name_plural = _("Public calendar sources")
        ordering = ["label", "id"]

    def __str__(self) -> str:
        return self.label

    @property
    def source_id(self) -> str:
        return f"public-{self.slug}"
