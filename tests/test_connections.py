from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

from django_calendar.models import CalendarConnection


@pytest.fixture
def user(db):
    return get_user_model().objects.create_user("bob", password="secret")


def test_create_ics_connection(client, user):
    client.force_login(user)
    with patch(
        "django_calendar.views.connections.validate_remote_url",
        side_effect=lambda url: url,
    ):
        response = client.post(
            reverse("django_calendar:connection_create"),
            {
                "provider_name": "ics_url",
                "label": "Family",
                "url": "https://example.test/family.ics",
            },
        )
    assert response.status_code == 302
    connection = CalendarConnection.objects.get(owner=user)
    assert connection.provider_name == "ics_url"
    assert connection.get_credentials()["url"] == "https://example.test/family.ics"
    assert "url" not in connection.credentials
    assert connection.credentials.get("envelope")
    assert connection.created_by == f"{user.pk}_{user.username}"
    assert connection.updated_by == f"{user.pk}_{user.username}"
    assert connection.created_at is not None
