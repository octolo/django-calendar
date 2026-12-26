from django.contrib import admin


class CalendarConnectionAdmin(admin.ModelAdmin):
    list_display = ("label", "owner", "provider_name", "enabled", "status")
    list_filter = ("provider_name", "enabled", "status")
    search_fields = ("label", "provider_name")
    exclude = ("credentials",)
    readonly_fields = (
        "owner",
        "provider_name",
        "external_account_id",
        "account_email",
        "key_version",
        "status",
        "created_by",
        "updated_by",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False
