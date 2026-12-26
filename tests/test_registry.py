from django_calendar.registry import get_calendar_provider, list_calendar_providers

EXPECTED = {
    "ics_url",
    "caldav",
    "apple_icloud",
    "google_calendar",
    "microsoft_outlook",
    "global/holidays",
    "europe/fr/holidays",
    "europe/fr/saints",
    "europe/fr/school_holidays",
}


def test_provider_catalog_discovers_connectors() -> None:
    names = {provider.name for provider in list_calendar_providers()}
    assert EXPECTED <= names
    assert get_calendar_provider("ics_url").kind == "personal"
    assert get_calendar_provider("ics_url").family == "calendar"
    assert get_calendar_provider("europe/fr/saints").kind == "public"
    assert get_calendar_provider("europe/fr/saints").region == "europe/fr"
    assert get_calendar_provider("nominis_saints").name == "europe/fr/saints"
    assert get_calendar_provider("nager_holidays").name == "global/holidays"
