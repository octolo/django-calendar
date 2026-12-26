from django.apps import AppConfig


class DjangoCalendarConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "django_calendar"
    verbose_name = "Django Calendar"

    def ready(self) -> None:
        from django_calendar import admin as calendar_admin

        calendar_admin.register_admin()
