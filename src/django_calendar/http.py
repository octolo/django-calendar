"""Minimal HTTP helpers using the standard library."""

from __future__ import annotations

import json
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urljoin
from urllib.request import HTTPRedirectHandler, Request, build_opener

from django_calendar.net import validate_remote_url

USER_AGENT = "django-calendar/0.1.0"
MAX_REDIRECTS = 3


class CalendarHttpError(RuntimeError):
    """Raised when a remote calendar request fails."""


class _ValidatingRedirectHandler(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_remote_url(urljoin(req.full_url, newurl))
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_OPENER = build_opener(_ValidatingRedirectHandler)


def request(
    url: str,
    *,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    data: bytes | None = None,
    timeout: int = 15,
) -> tuple[int, bytes, dict[str, str]]:
    safe_url = validate_remote_url(url)
    request_headers = {"User-Agent": USER_AGENT}
    if headers:
        request_headers.update(headers)
    req = Request(safe_url, data=data, headers=request_headers, method=method)
    try:
        with _OPENER.open(req, timeout=timeout) as response:
            body = response.read()
            status = getattr(response, "status", 200)
            response_headers = {key.lower(): value for key, value in response.headers.items()}
            return status, body, response_headers
    except HTTPError as exc:
        raise CalendarHttpError(f"HTTP {exc.code}") from exc
    except URLError as exc:
        raise CalendarHttpError("Remote calendar request failed") from exc


def fetch_text(url: str, *, headers: dict[str, str] | None = None, timeout: int = 15) -> str:
    _status, body, _headers = request(url, headers=headers, timeout=timeout)
    return body.decode("utf-8")


def fetch_json(url: str, *, headers: dict[str, str] | None = None, timeout: int = 15) -> Any:
    payload = fetch_text(url, headers=headers, timeout=timeout)
    return json.loads(payload)


def post_form(
    url: str,
    data: dict[str, str],
    *,
    headers: dict[str, str] | None = None,
    timeout: int = 15,
) -> Any:
    encoded = urlencode(data).encode("utf-8")
    request_headers = {"Content-Type": "application/x-www-form-urlencoded"}
    if headers:
        request_headers.update(headers)
    _status, body, _headers = request(
        url,
        method="POST",
        headers=request_headers,
        data=encoded,
        timeout=timeout,
    )
    return json.loads(body.decode("utf-8"))
