from django.contrib import admin


class CalendarProfileAdmin(admin.ModelAdmin):
    list_display = ("owner", "time_zone", "locale", "view", "paginate_events", "page_size")
    readonly_fields = ("created_by", "updated_by", "created_at", "updated_at")
