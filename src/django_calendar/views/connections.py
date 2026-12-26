from __future__ import annotations

from django.contrib import messages
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from django_calendar.cache import bump_source_generation
from django_calendar.models.connection import CalendarConnection
from django_calendar.net import UnsafeCalendarUrl, validate_remote_url
from django_calendar.oauth import (
    authorization_url,
    consume_oauth_session,
    exchange_code,
    fetch_oauth_identity,
    oauth_redirect_uri,
    start_oauth_session,
)
from django_calendar.owners import resolve_owner
from django_calendar.registry import get_calendar_provider, list_calendar_providers


def _owner(request: HttpRequest):
    owner = resolve_owner(request)
    if owner is None:
        return None, redirect("django_calendar:calendar")
    return owner, None


@require_http_methods(["GET"])
def connection_list(request: HttpRequest) -> HttpResponse:
    owner, error = _owner(request)
    if error:
        return error
    connections = CalendarConnection.objects.filter(owner=owner)
    providers = [provider for provider in list_calendar_providers() if provider.kind == "personal"]
    return render(
        request,
        "django_calendar/connections.html",
        {"connections": connections, "providers": providers},
    )


@require_http_methods(["GET", "POST"])
def connection_create(request: HttpRequest) -> HttpResponse:
    owner, error = _owner(request)
    if error:
        return error
    providers = [provider for provider in list_calendar_providers() if provider.kind == "personal"]
    if request.method == "GET":
        return render(request, "django_calendar/connection_form.html", {"providers": providers})
    provider_name = request.POST.get("provider_name") or ""
    provider = get_calendar_provider(provider_name)
    if provider.kind != "personal":
        messages.error(request, "Only personal connectors can be attached to a user.")
        return redirect("django_calendar:connections")
    connection = CalendarConnection(
        owner=owner,
        provider_name=provider.name,
        label=request.POST.get("label") or provider.display_name,
        color=request.POST.get("color") or "",
        remote_calendar_id="primary",
    )
    if provider.auth == "url":
        try:
            url = validate_remote_url(request.POST.get("url") or "")
        except UnsafeCalendarUrl:
            messages.error(request, "Calendar URL is not allowed.")
            return redirect("django_calendar:connection_create")
        connection.set_credentials({"url": url})
        connection.save()
        return redirect("django_calendar:connections")
    if provider.auth == "caldav":
        raw_url = request.POST.get("url") or getattr(provider, "default_url", "")
        try:
            url = validate_remote_url(str(raw_url))
        except UnsafeCalendarUrl:
            messages.error(request, "Calendar URL is not allowed.")
            return redirect("django_calendar:connection_create")
        connection.set_credentials(
            {
                "url": url,
                "username": request.POST.get("username") or "",
                "password": request.POST.get("password") or "",
            }
        )
        connection.save()
        return redirect("django_calendar:connections")
    if provider.auth == "oauth":
        connection.status = "pending"
        connection.save()
        return redirect("django_calendar:oauth_start", connection_id=connection.pk)
    connection.save()
    return redirect("django_calendar:connections")


@require_POST
def connection_delete(request: HttpRequest, connection_id: int) -> HttpResponse:
    owner, error = _owner(request)
    if error:
        return error
    connection = get_object_or_404(CalendarConnection, pk=connection_id, owner=owner)
    connection.enabled = False
    connection.save(update_fields=["enabled"])
    provider = get_calendar_provider(connection.provider_name)
    revoked = True
    try:
        revoked = bool(provider.revoke(connection))
    except Exception:  # noqa: BLE001
        revoked = False
    bump_source_generation(owner, connection.source_id)
    connection.set_credentials({})
    connection.delete()
    if not revoked:
        messages.warning(
            request,
            "The local connection was removed, but remote revocation did not complete.",
        )
    return redirect("django_calendar:connections")


@require_http_methods(["GET"])
def oauth_start(request: HttpRequest, connection_id: int) -> HttpResponse:
    owner, error = _owner(request)
    if error:
        return error
    connection = get_object_or_404(CalendarConnection, pk=connection_id, owner=owner)
    provider = get_calendar_provider(connection.provider_name)
    client_id = provider._get_config_or_env("CLIENT_ID")
    if not client_id:
        messages.error(request, "OAuth client is not configured.")
        return redirect("django_calendar:connections")
    state, challenge = start_oauth_session(
        request,
        owner_id=owner.pk,
        connection_id=connection.pk,
        provider_name=provider.name,
    )
    return redirect(
        authorization_url(
            provider_name=provider.name,
            client_id=str(client_id),
            redirect_uri=oauth_redirect_uri(request),
            state=state,
            code_challenge=challenge,
        )
    )


@require_http_methods(["GET"])
def oauth_callback(request: HttpRequest) -> HttpResponse:
    owner, error = _owner(request)
    if error:
        return error
    payload = consume_oauth_session(
        request,
        owner_id=owner.pk,
        state=str(request.GET.get("state") or ""),
    )
    if payload is None:
        messages.error(request, "Invalid OAuth state.")
        return redirect("django_calendar:connections")
    connection = get_object_or_404(
        CalendarConnection,
        pk=payload.get("connection_id"),
        owner=owner,
    )
    if connection.provider_name != payload.get("provider_name"):
        messages.error(request, "Invalid OAuth state.")
        return redirect("django_calendar:connections")
    provider = get_calendar_provider(connection.provider_name)
    tokens = exchange_code(
        provider_name=provider.name,
        client_id=str(provider._get_config_or_env("CLIENT_ID") or ""),
        client_secret=str(provider._get_config_or_env("CLIENT_SECRET") or ""),
        redirect_uri=oauth_redirect_uri(request),
        code=str(request.GET.get("code") or ""),
        code_verifier=str(payload.get("code_verifier") or ""),
    )
    identity = fetch_oauth_identity(provider.name, str(tokens.get("access_token") or ""))
    connection.set_credentials(tokens)
    connection.external_account_id = identity["external_account_id"]
    connection.account_email = identity.get("account_email") or ""
    connection.remote_calendar_id = "primary"
    connection.status = "ready"
    connection.save(
        update_fields=[
            "credentials",
            "external_account_id",
            "account_email",
            "remote_calendar_id",
            "status",
        ]
    )
    return redirect("django_calendar:connections")
