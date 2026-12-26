from django.contrib import admin


class PublicCalendarSourceAdmin(admin.ModelAdmin):
    list_display = ("label", "provider_name", "slug", "enabled", "display")
    list_filter = ("provider_name", "enabled", "display")
    prepopulated_fields = {"slug": ("label",)}
    readonly_fields = ("created_by", "updated_by", "created_at", "updated_at")
