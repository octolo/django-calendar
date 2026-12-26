from datetime import UTC, datetime, timedelta

from django.utils.timezone import make_aware
from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from django_calendar.http import CalendarHttpError
from django_calendar.models import CalendarConnection
from django_calendar.net import UnsafeCalendarUrl, validate_remote_url
from django_calendar.oauth import SESSION_KEY
from django_calendar.providers.calendars.caldav import CaldavProvider
from tests.meetings.models import Meeting


@pytest.fixture
def alice(db):
    return get_user_model().objects.create_user("alice-sec", password="secret")


@pytest.fixture
def bob(db):
    return get_user_model().objects.create_user("bob-sec", password="secret")


@pytest.fixture
def staff(db):
    return get_user_model().objects.create_user(
        "staff-sec",
        password="secret",
        is_staff=True,
        is_superuser=True,
    )


def test_credentials_are_encrypted_at_rest(db, alice):
    connection = CalendarConnection.objects.create(
        owner=alice,
        provider_name="ics_url",
        label="Secret",
        credentials={"url": "https://example.test/secret.ics", "password": "hidden"},
    )
    stored = CalendarConnection.objects.get(pk=connection.pk)
    assert stored.credentials.get("envelope")
    assert "secret.ics" not in str(stored.credentials)
    assert stored.get_credentials()["password"] == "hidden"


def test_ssrf_blocks_loopback_urls():
    with pytest.raises(UnsafeCalendarUrl):
        validate_remote_url("http://127.0.0.1/calendar.ics")
    with pytest.raises(UnsafeCalendarUrl):
        validate_remote_url("http://localhost/calendar.ics")


def test_user_cannot_read_another_users_connection(client, alice, bob):
    connection = CalendarConnection.objects.create(
        owner=alice,
        provider_name="ics_url",
        label="Alice",
        credentials={"url": "https://example.test/alice.ics"},
    )
    client.force_login(bob)
    response = client.get(
        reverse("django_calendar:source_events", kwargs={"source_id": connection.source_id}),
        {"from": "2026-02-01", "to": "2026-03-01"},
    )
    assert response.status_code == 404
    delete = client.post(
        reverse("django_calendar:connection_delete", kwargs={"connection_id": connection.pk})
    )
    assert delete.status_code == 404
    assert CalendarConnection.objects.filter(pk=connection.pk, owner=alice).exists()


def test_staff_has_no_implicit_calendar_api_access(client, alice, staff):
    connection = CalendarConnection.objects.create(
        owner=alice,
        provider_name="ics_url",
        label="Alice",
        credentials={"url": "https://example.test/alice.ics"},
    )
    client.force_login(staff)
    response = client.get(
        reverse("django_calendar:source_events", kwargs={"source_id": connection.source_id}),
        {"from": "2026-02-01", "to": "2026-03-01"},
    )
    assert response.status_code == 404


def test_oauth_replay_and_expiry_are_rejected(client, alice):
    connection = CalendarConnection.objects.create(
        owner=alice,
        provider_name="google_calendar",
        label="Google",
        status="pending",
    )
    client.force_login(alice)
    start = client.get(
        reverse("django_calendar:oauth_start", kwargs={"connection_id": connection.pk})
    )
    assert start.status_code == 302
    session = client.session
    payload = dict(session[SESSION_KEY])
    forged = client.get(
        reverse("django_calendar:oauth_callback"),
        {"state": "forged", "code": "abc"},
    )
    assert forged.status_code == 302
    connection.refresh_from_db()
    assert connection.status == "pending"

    session = client.session
    session[SESSION_KEY] = payload
    session.save()
    expired = dict(payload)
    expired["expires_at"] = (datetime.now(UTC) - timedelta(minutes=1)).isoformat()
    session[SESSION_KEY] = expired
    session.save()
    expired_response = client.get(
        reverse("django_calendar:oauth_callback"),
        {"state": payload["state"], "code": "abc"},
    )
    assert expired_response.status_code == 302
    connection.refresh_from_db()
    assert connection.status == "pending"

    session = client.session
    session[SESSION_KEY] = payload
    session.save()
    with (
        patch(
            "django_calendar.views.connections.exchange_code",
            return_value={
                "access_token": "token",
                "refresh_token": "refresh",
                "expires_at": "2099-01-01T00:00:00+00:00",
            },
        ),
        patch(
            "django_calendar.views.connections.fetch_oauth_identity",
            return_value={
                "external_account_id": "alice@example.test",
                "account_email": "alice@example.test",
            },
        ),
    ):
        first = client.get(
            reverse("django_calendar:oauth_callback"),
            {"state": payload["state"], "code": "abc"},
        )
    assert first.status_code == 302
    connection.refresh_from_db()
    assert connection.status == "ready"
    replay = client.get(
        reverse("django_calendar:oauth_callback"),
        {"state": payload["state"], "code": "abc"},
    )
    assert replay.status_code == 302
    connection.refresh_from_db()
    assert connection.get_credentials()["access_token"] == "token"


def test_disconnect_revokes_and_hides_connection(client, alice):
    connection = CalendarConnection.objects.create(
        owner=alice,
        provider_name="google_calendar",
        label="Google",
        credentials={"access_token": "token", "refresh_token": "refresh"},
    )
    client.force_login(alice)
    with patch(
        "django_calendar.providers.calendars.google_calendar.revoke_oauth_token",
        return_value=True,
    ) as revoked:
        response = client.post(
            reverse("django_calendar:connection_delete", kwargs={"connection_id": connection.pk})
        )
    assert response.status_code == 302
    assert revoked.called
    assert not CalendarConnection.objects.filter(pk=connection.pk).exists()


def test_calendar_ics_keeps_working_sources(client, alice):
    Meeting.objects.create(
        title="Board",
        start=make_aware(datetime(2026, 2, 2, 14, 0)),
        end=make_aware(datetime(2026, 2, 2, 16, 0)),
    )
    CalendarConnection.objects.create(
        owner=alice,
        provider_name="ics_url",
        label="Broken",
        credentials={"url": "https://example.test/broken.ics"},
    )
    client.force_login(alice)
    with patch(
        "django_calendar.providers.calendars.ics_url.fetch_text",
        side_effect=RuntimeError("down"),
    ):
        response = client.get(
            reverse("django_calendar:ics"),
            {"from": "2026-02-01", "to": "2026-03-01"},
        )
    assert response.status_code == 200
    assert response["X-Calendar-Partial"] == "true"
    assert response["Cache-Control"] == "private, no-store"
    assert "SUMMARY:Board" in response.content.decode("utf-8")


def test_caldav_rejects_unsafe_xml(db, alice):
    connection = CalendarConnection.objects.create(
        owner=alice,
        provider_name="caldav",
        label="Work",
        credentials={"url": "https://example.test/caldav"},
    )
    payload = b"""<?xml version="1.0"?>
<!DOCTYPE foo [
  <!ENTITY x "oops">
]>
<d:multistatus xmlns:d="DAV:">&x;</d:multistatus>
"""
    with patch(
        "django_calendar.providers.calendars.caldav.request",
        return_value=(207, payload, {}),
    ):
        with pytest.raises(CalendarHttpError, match="Invalid CalDAV response"):
            CaldavProvider().list_events(
                start="2026-02-01",
                end="2026-03-01",
                connection=connection,
            )


def test_caldav_reads_calendar_data(db, alice):
    connection = CalendarConnection.objects.create(
        owner=alice,
        provider_name="caldav",
        label="Work",
        credentials={"url": "https://example.test/caldav"},
    )
    payload = b"""<?xml version="1.0"?>
<d:multistatus xmlns:d="DAV:" xmlns:c="urn:ietf:params:xml:ns:caldav">
  <d:response>
    <d:propstat>
      <d:prop>
        <c:calendar-data>BEGIN:VCALENDAR
BEGIN:VEVENT
UID:dav-1
SUMMARY:Dav meeting
DTSTART:20260202T100000Z
DTEND:20260202T110000Z
END:VEVENT
END:VCALENDAR</c:calendar-data>
      </d:prop>
    </d:propstat>
  </d:response>
</d:multistatus>
"""
    with patch(
        "django_calendar.providers.calendars.caldav.request",
        return_value=(207, payload, {}),
    ):
        events = CaldavProvider().list_events(
            start="2026-02-01",
            end="2026-03-01",
            connection=connection,
        )
    assert events[0]["title"] == "Dav meeting"
