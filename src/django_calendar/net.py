"""Validate remote calendar URLs before the server fetches them."""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

BLOCKED_HOSTS = {"localhost", "localhost.localdomain"}


class UnsafeCalendarUrl(ValueError):
    """Raised when a remote calendar URL targets a blocked destination."""


def validate_remote_url(url: str) -> str:
    parsed = urlparse(str(url).strip())
    if parsed.scheme not in {"http", "https"}:
        raise UnsafeCalendarUrl("Calendar URL must use HTTP or HTTPS")
    if parsed.username or parsed.password:
        raise UnsafeCalendarUrl("Calendar URL must not include credentials")
    host = (parsed.hostname or "").strip().rstrip(".").lower()
    if not host:
        raise UnsafeCalendarUrl("Calendar URL is missing a host")
    if host in BLOCKED_HOSTS or host.endswith(".localhost"):
        raise UnsafeCalendarUrl("Calendar URL host is not allowed")
    _reject_blocked_addresses(host)
    return parsed.geturl()


def _reject_blocked_addresses(host: str) -> None:
    try:
        ipaddress.ip_address(host)
        addresses = [host]
    except ValueError:
        try:
            infos = socket.getaddrinfo(host, None)
        except socket.gaierror as exc:
            raise UnsafeCalendarUrl("Calendar URL host could not be resolved") from exc
        addresses = [item[4][0] for item in infos]
    if not addresses:
        raise UnsafeCalendarUrl("Calendar URL host could not be resolved")
    for address in addresses:
        ip = ipaddress.ip_address(address)
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_multicast
            or ip.is_reserved
            or ip.is_unspecified
        ):
            raise UnsafeCalendarUrl("Calendar URL host is not allowed")
