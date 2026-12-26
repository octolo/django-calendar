"""OAuth helpers for Google Calendar and Microsoft Outlook."""

from __future__ import annotations

import base64
import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlencode

from django.http import HttpRequest
from django.urls import reverse

from django_calendar.conf import get_calendar_setting
from django_calendar.http import fetch_json, post_form

GOOGLE_AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN = "https://oauth2.googleapis.com/token"
GOOGLE_REVOKE = "https://oauth2.googleapis.com/revoke"
GOOGLE_SCOPE = "https://www.googleapis.com/auth/calendar.readonly"
MICROSOFT_AUTH = "https://login.microsoftonline.com/common/oauth2/v2.0/authorize"
MICROSOFT_TOKEN = "https://login.microsoftonline.com/common/oauth2/v2.0/token"
MICROSOFT_SCOPE = "offline_access Calendars.Read User.Read"
SESSION_KEY = "django_calendar_oauth"


def oauth_redirect_uri(request: HttpRequest) -> str:
    configured = get_calendar_setting("OAUTH_REDIRECT_URI")
    if configured:
        return str(configured)
    return request.build_absolute_uri(reverse("django_calendar:oauth_callback"))


def new_pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")
    return verifier, challenge


def authorization_url(
    *,
    provider_name: str,
    client_id: str,
    redirect_uri: str,
    state: str,
    code_challenge: str,
) -> str:
    if provider_name == "google_calendar":
        query = urlencode(
            {
                "client_id": client_id,
                "redirect_uri": redirect_uri,
                "response_type": "code",
                "scope": GOOGLE_SCOPE,
                "access_type": "offline",
                "prompt": "consent",
                "state": state,
                "code_challenge": code_challenge,
                "code_challenge_method": "S256",
            }
        )
        return f"{GOOGLE_AUTH}?{query}"
    if provider_name == "microsoft_outlook":
        query = urlencode(
            {
                "client_id": client_id,
                "redirect_uri": redirect_uri,
                "response_type": "code",
                "scope": MICROSOFT_SCOPE,
                "state": state,
                "code_challenge": code_challenge,
                "code_challenge_method": "S256",
            }
        )
        return f"{MICROSOFT_AUTH}?{query}"
    raise ValueError(f"OAuth is not supported for {provider_name}")


def exchange_code(
    *,
    provider_name: str,
    client_id: str,
    client_secret: str,
    redirect_uri: str,
    code: str,
    code_verifier: str,
) -> dict[str, Any]:
    token_url = GOOGLE_TOKEN if provider_name == "google_calendar" else MICROSOFT_TOKEN
    payload = post_form(
        token_url,
        {
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
            "code": code,
            "code_verifier": code_verifier,
        },
    )
    return store_token_payload(payload)


def refresh_access_token(
    *,
    provider_name: str,
    client_id: str,
    client_secret: str,
    refresh_token: str,
) -> dict[str, Any]:
    token_url = GOOGLE_TOKEN if provider_name == "google_calendar" else MICROSOFT_TOKEN
    payload = post_form(
        token_url,
        {
            "client_id": client_id,
            "client_secret": client_secret,
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
        },
    )
    stored = store_token_payload(payload)
    stored.setdefault("refresh_token", refresh_token)
    return stored


def store_token_payload(payload: dict[str, Any]) -> dict[str, Any]:
    expires_in = int(payload.get("expires_in") or 3600)
    expires_at = datetime.now(UTC) + timedelta(seconds=max(expires_in - 60, 0))
    stored = {
        "access_token": payload.get("access_token"),
        "token_type": payload.get("token_type", "Bearer"),
        "expires_at": expires_at.isoformat(),
    }
    if payload.get("refresh_token"):
        stored["refresh_token"] = payload["refresh_token"]
    return stored


def token_expired(credentials: dict[str, Any]) -> bool:
    expires_at = credentials.get("expires_at")
    if not expires_at:
        return True
    try:
        expiry = datetime.fromisoformat(str(expires_at))
    except ValueError:
        return True
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=UTC)
    return expiry <= datetime.now(UTC)


def authorized_headers(access_token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {access_token}"}


def fetch_authorized_json(url: str, access_token: str) -> Any:
    return fetch_json(url, headers=authorized_headers(access_token))


def fetch_oauth_identity(provider_name: str, access_token: str) -> dict[str, str]:
    if provider_name == "google_calendar":
        payload = fetch_authorized_json(
            "https://www.googleapis.com/calendar/v3/users/me/calendarList?minAccessRole=reader",
            access_token,
        )
        primary = next(
            (item for item in payload.get("items") or [] if item.get("primary")),
            None,
        )
        calendar_id = str((primary or {}).get("id") or "")
        if not calendar_id:
            raise ValueError("Google did not return a verified calendar identity")
        return {"external_account_id": calendar_id, "account_email": calendar_id}
    if provider_name == "microsoft_outlook":
        payload = fetch_authorized_json("https://graph.microsoft.com/v1.0/me", access_token)
        account_id = str(payload.get("id") or "")
        if not account_id:
            raise ValueError("Microsoft did not return a verified account identity")
        email = str(payload.get("mail") or payload.get("userPrincipalName") or "")
        return {"external_account_id": account_id, "account_email": email}
    raise ValueError(f"OAuth is not supported for {provider_name}")


def revoke_oauth_token(provider_name: str, credentials: dict[str, Any]) -> bool:
    token = credentials.get("refresh_token") or credentials.get("access_token")
    if not token:
        return True
    if provider_name == "google_calendar":
        post_form(GOOGLE_REVOKE, {"token": str(token)})
        return True
    return False


def start_oauth_session(
    request: HttpRequest,
    *,
    owner_id: Any,
    connection_id: int,
    provider_name: str,
) -> tuple[str, str]:
    state = secrets.token_urlsafe(24)
    verifier, challenge = new_pkce_pair()
    ttl = int(get_calendar_setting("OAUTH_STATE_TTL") or 600)
    request.session[SESSION_KEY] = {
        "state": state,
        "connection_id": connection_id,
        "owner_id": owner_id,
        "provider_name": provider_name,
        "code_verifier": verifier,
        "expires_at": (datetime.now(UTC) + timedelta(seconds=ttl)).isoformat(),
    }
    return state, challenge


def consume_oauth_session(
    request: HttpRequest,
    *,
    owner_id: Any,
    state: str,
) -> dict[str, Any] | None:
    payload = request.session.pop(SESSION_KEY, None) or {}
    if not payload or payload.get("state") != state:
        return None
    if payload.get("owner_id") != owner_id:
        return None
    expires_at = payload.get("expires_at")
    if not expires_at:
        return None
    try:
        expiry = datetime.fromisoformat(str(expires_at))
    except ValueError:
        return None
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=UTC)
    if expiry <= datetime.now(UTC):
        return None
    return payload
