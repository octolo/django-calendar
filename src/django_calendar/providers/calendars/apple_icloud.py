from django_calendar.providers.calendars.caldav import CaldavProvider


class AppleIcloudProvider(CaldavProvider):
    name = "apple_icloud"
    display_name = "Apple iCloud"
    description = "Apple iCloud calendar via CalDAV"
    default_url = "https://caldav.icloud.com"
    documentation_url = "https://support.apple.com/guide/icloud/mm6b1a9479/icloud"
