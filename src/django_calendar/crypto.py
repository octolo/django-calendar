"""Authenticated encryption for calendar connection secrets."""

from __future__ import annotations

import json
from typing import Any

from cryptography.fernet import Fernet, InvalidToken, MultiFernet

from django_calendar.conf import get_calendar_setting

ENVELOPE_MARKER = "django_calendar.credentials.v1"


class CalendarCryptoError(RuntimeError):
    """Raised when calendar secrets cannot be encrypted or decrypted."""


def is_encrypted_credentials(value: Any) -> bool:
    return isinstance(value, dict) and value.get("envelope") == ENVELOPE_MARKER


def _fernet_keys() -> tuple[str, MultiFernet]:
    current_id = str(get_calendar_setting("ENCRYPTION_KEY_ID") or "default")
    keys = get_calendar_setting("ENCRYPTION_KEYS") or {}
    current = get_calendar_setting("ENCRYPTION_KEY")
    ordered: list[Fernet] = []
    if current:
        ordered.append(_fernet(str(current)))
    if isinstance(keys, dict):
        preferred = keys.get(current_id)
        if preferred and str(preferred) != str(current or ""):
            ordered.insert(0, _fernet(str(preferred)))
        for key_id, key in keys.items():
            if key_id == current_id:
                continue
            ordered.append(_fernet(str(key)))
    if not ordered:
        raise CalendarCryptoError("DJANGO_CALENDAR ENCRYPTION_KEY is not configured")
    return current_id, MultiFernet(ordered)


def _fernet(key: str) -> Fernet:
    try:
        return Fernet(key.encode("ascii"))
    except (ValueError, TypeError) as exc:
        raise CalendarCryptoError("Invalid calendar encryption key") from exc


def encrypt_credentials(payload: dict[str, Any]) -> tuple[dict[str, str], str]:
    key_id, fernet = _fernet_keys()
    token = fernet.encrypt(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    return (
        {
            "envelope": ENVELOPE_MARKER,
            "kid": key_id,
            "token": token.decode("ascii"),
        },
        key_id,
    )


def decrypt_credentials(payload: Any) -> dict[str, Any]:
    if not payload:
        return {}
    if not is_encrypted_credentials(payload):
        if isinstance(payload, dict):
            return dict(payload)
        raise CalendarCryptoError("Calendar credentials are not readable")
    _key_id, fernet = _fernet_keys()
    try:
        raw = fernet.decrypt(str(payload.get("token") or "").encode("ascii"))
    except (InvalidToken, ValueError) as exc:
        raise CalendarCryptoError("Calendar credentials could not be decrypted") from exc
    data = json.loads(raw.decode("utf-8"))
    if not isinstance(data, dict):
        raise CalendarCryptoError("Calendar credentials payload is invalid")
    return data
