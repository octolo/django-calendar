from django.db import models
from django.utils.translation import gettext_lazy as _
from django_boosted import AuditMixin

from django_calendar.conf import get_owner_model_label
from django_calendar.crypto import decrypt_credentials, encrypt_credentials, is_encrypted_credentials


class CalendarConnection(AuditMixin, models.Model):
    owner = models.ForeignKey(
        get_owner_model_label(),
        on_delete=models.CASCADE,
        related_name="calendar_connections",
        verbose_name=_("Owner"),
    )
    provider_name = models.CharField(max_length=128, verbose_name=_("Provider"))
    label = models.CharField(max_length=255, verbose_name=_("Label"))
    color = models.CharField(max_length=32, blank=True, default="", verbose_name=_("Color"))
    enabled = models.BooleanField(default=True, verbose_name=_("Enabled"))
    remote_calendar_id = models.CharField(
        max_length=255,
        blank=True,
        default="primary",
        verbose_name=_("Remote calendar"),
    )
    external_account_id = models.CharField(
        max_length=255,
        blank=True,
        default="",
        verbose_name=_("External account"),
    )
    account_email = models.EmailField(blank=True, default="", verbose_name=_("Account email"))
    credentials = models.JSONField(default=dict, blank=True, verbose_name=_("Credentials"))
    key_version = models.CharField(
        max_length=50,
        blank=True,
        default="",
        editable=False,
        verbose_name=_("Key version"),
    )
    status = models.CharField(max_length=32, default="ready", verbose_name=_("Status"))

    class Meta:
        verbose_name = _("Calendar connection")
        verbose_name_plural = _("Calendar connections")
        ordering = ["label", "id"]

    def __str__(self) -> str:
        return self.label

    @property
    def source_id(self) -> str:
        return f"connection-{self.pk}"

    def get_credentials(self) -> dict:
        return decrypt_credentials(self.credentials)

    def set_credentials(self, payload: dict) -> None:
        envelope, key_id = encrypt_credentials(payload)
        self.credentials = envelope
        self.key_version = key_id

    def save(self, *args, **kwargs):
        if self.credentials and not is_encrypted_credentials(self.credentials):
            self.set_credentials(dict(self.credentials))
        update_fields = kwargs.get("update_fields")
        if update_fields is not None:
            fields = list(update_fields)
            if "credentials" in fields and "key_version" not in fields:
                fields.append("key_version")
            for name in ("updated_by", "updated_at"):
                if name not in fields:
                    fields.append(name)
            kwargs["update_fields"] = fields
        super().save(*args, **kwargs)
