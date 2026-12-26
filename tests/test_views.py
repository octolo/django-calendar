import json
from datetime import datetime
from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils.timezone import make_aware

from django_calendar.models import CalendarConnection, CalendarProfile
from tests.meetings.models import Meeting
from tests.tasks.models import Task


@pytest.fixture
def user(db):
    return get_user_model().objects.create_user("alice", password="secret")


@pytest.fixture
def auth_client(client, user):
    client.force_login(user)
    return client


def test_config_requires_login(client):
    response = client.get(reverse("django_calendar:config"))
    assert response.status_code == 401


def test_config_lists_public_and_platform_sources(auth_client, user):
    response = auth_client.get(reverse("django_calendar:config"))
    assert response.status_code == 200
    payload = response.json()
    source_ids = {source["id"] for source in payload["sources"]}
    assert "public-holidays-fr" in source_ids
    assert "platform" in source_ids
    assert "credentials" not in json.dumps(payload)
    assert CalendarProfile.objects.filter(owner=user).exists()


def test_ics_connection_events(auth_client, user):
    connection = CalendarConnection.objects.create(
        owner=user,
        provider_name="ics_url",
        label="Perso",
        credentials={"url": "https://example.test/calendar.ics"},
    )
    ics = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:ics-1
SUMMARY:ICS meeting
DTSTART:20260202T100000Z
DTEND:20260202T110000Z
END:VEVENT
END:VCALENDAR
"""
    with patch("django_calendar.providers.calendars.ics_url.fetch_text", return_value=ics):
        response = auth_client.get(
            reverse("django_calendar:source_events", kwargs={"source_id": connection.source_id}),
            {"from": "2026-02-01", "to": "2026-03-01"},
        )
    assert response.status_code == 200
    events = response.json()
    assert events[0]["title"] == "ICS meeting"
    assert "url" not in json.dumps(events)


def test_public_holidays_proxy(auth_client):
    rows = [{"date": "2026-02-02", "localName": "Test day", "name": "Test day"}]
    with patch(
        "django_calendar.providers.enrichments.worldwide.holidays.fetch_json",
        return_value=rows,
    ):
        response = auth_client.get(
            reverse("django_calendar:source_events", kwargs={"source_id": "public-holidays-fr"}),
            {"from": "2026-02-01", "to": "2026-03-01"},
        )
    assert response.status_code == 200
    assert response.json()[0]["title"] == "Test day"


def test_platform_events_without_pagination(auth_client):
    Meeting.objects.create(
        title="Board",
        start=make_aware(datetime(2026, 2, 2, 14, 0)),
        end=make_aware(datetime(2026, 2, 2, 16, 0)),
    )
    Task.objects.create(
        title="Invoice",
        start=make_aware(datetime(2026, 2, 2, 9, 0)),
        end=make_aware(datetime(2026, 2, 2, 10, 0)),
    )
    response = auth_client.get(
        reverse("django_calendar:source_events", kwargs={"source_id": "platform"}),
        {"from": "2026-02-01", "to": "2026-03-01"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert isinstance(payload, list)
    assert [event["title"] for event in payload] == ["Invoice", "Board"]
    assert payload[0]["id"].startswith("tasks:")
    assert payload[1]["id"].startswith("meetings:")


def test_platform_events_with_pagination(auth_client, user):
    profile = CalendarProfile.objects.create(owner=user, paginate_events=True, page_size=1)
    Meeting.objects.create(
        title="One",
        start=make_aware(datetime(2026, 2, 2, 10, 0)),
        end=make_aware(datetime(2026, 2, 2, 11, 0)),
    )
    Task.objects.create(
        title="Two",
        start=make_aware(datetime(2026, 2, 3, 10, 0)),
        end=make_aware(datetime(2026, 2, 3, 11, 0)),
    )
    response = auth_client.get(
        reverse("django_calendar:source_events", kwargs={"source_id": "platform"}),
        {"from": "2026-02-01", "to": "2026-03-01", "page": "1"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["count"] == 2
    assert len(payload["results"]) == 1
    assert profile.paginate_events is True


def test_calendar_page_renders_widget(auth_client):
    response = auth_client.get(reverse("django_calendar:calendar"))
    assert response.status_code == 200
    assert b"js-calendar" in response.content
    assert b"/calendar/config/" in response.content


def test_platform_ics_export(auth_client):
    Meeting.objects.create(
        title="Board",
        start=make_aware(datetime(2026, 2, 2, 14, 0)),
        end=make_aware(datetime(2026, 2, 2, 16, 0)),
    )
    Task.objects.create(
        title="Invoice",
        start=make_aware(datetime(2026, 2, 2, 9, 0)),
        end=make_aware(datetime(2026, 2, 2, 10, 0)),
    )
    response = auth_client.get(
        reverse("django_calendar:source_ics", kwargs={"source_id": "platform"}),
        {"from": "2026-02-01", "to": "2026-03-01"},
    )
    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/calendar")
    text = response.content.decode("utf-8")
    assert "BEGIN:VCALENDAR" in text
    assert "SUMMARY:Board" in text
    assert "SUMMARY:Invoice" in text
    assert "credentials" not in text
