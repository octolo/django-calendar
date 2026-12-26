from django.http import HttpRequest, HttpResponse, JsonResponse
from django.views.decorators.http import require_GET

from django_calendar.conf import get_calendar_setting
from django_calendar.ics import generate_calendar_ics
from django_calendar.models.profile import get_or_create_profile
from django_calendar.owners import resolve_owner
from django_calendar.registry import list_calendar_providers
from django_calendar.sources import build_calendar_sources, event_list, load_source_events


def _owner_or_401(request: HttpRequest):
    owner = resolve_owner(request)
    if owner is None:
        return None, JsonResponse({"error": "Authentication required"}, status=401)
    return owner, None


def _private(response: HttpResponse) -> HttpResponse:
    response["Cache-Control"] = "private, no-store"
    return response


@require_GET
def calendar_config(request: HttpRequest) -> JsonResponse:
    owner, error = _owner_or_401(request)
    if error:
        return _private(error)
    profile = get_or_create_profile(owner)
    return _private(
        JsonResponse(
            {
                "locale": profile.locale,
                "timeZone": profile.time_zone,
                "weekStartsOn": profile.week_starts_on,
                "view": profile.view,
                "sources": build_calendar_sources(owner, profile),
            }
        )
    )


@require_GET
def source_events(request: HttpRequest, source_id: str) -> JsonResponse:
    owner, error = _owner_or_401(request)
    if error:
        return _private(error)
    start = request.GET.get("from")
    end = request.GET.get("to")
    if not start or not end:
        return _private(JsonResponse({"error": "from and to are required"}, status=400))
    profile = get_or_create_profile(owner)
    page = request.GET.get("page")
    try:
        payload = load_source_events(
            request=request,
            owner=owner,
            profile=profile,
            source_id=source_id,
            start=start,
            end=end,
            search=request.GET.get("search"),
            page=int(page) if page else None,
        )
    except PermissionError:
        return _private(JsonResponse({"error": "Permission denied"}, status=403))
    except LookupError:
        return _private(JsonResponse({"error": "Unknown calendar source"}, status=404))
    except Exception:  # noqa: BLE001
        return _private(JsonResponse({"error": "Calendar source unavailable"}, status=502))
    return _private(JsonResponse(payload, safe=False))


@require_GET
def list_providers(request: HttpRequest) -> JsonResponse:
    _owner, error = _owner_or_401(request)
    if error:
        return _private(error)
    providers = [
        {
            "name": provider.name,
            "display_name": provider.display_name,
            "kind": provider.kind,
            "family": provider.family,
            "region": provider.region,
            "auth": provider.auth,
            "writable": provider.writable,
        }
        for provider in list_calendar_providers()
    ]
    return _private(JsonResponse({"providers": providers}))


def _ics_response(payload: bytes, filename: str) -> HttpResponse:
    response = HttpResponse(payload, content_type="text/calendar; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return _private(response)


def _range_or_400(request: HttpRequest) -> tuple[str, str] | JsonResponse:
    start = request.GET.get("from")
    end = request.GET.get("to")
    if not start or not end:
        return JsonResponse({"error": "from and to are required"}, status=400)
    return start, end


@require_GET
def source_ics(request: HttpRequest, source_id: str) -> HttpResponse:
    owner, error = _owner_or_401(request)
    if error:
        return _private(error)
    ranged = _range_or_400(request)
    if isinstance(ranged, JsonResponse):
        return _private(ranged)
    start, end = ranged
    profile = get_or_create_profile(owner)
    try:
        payload = load_source_events(
            request=request,
            owner=owner,
            profile=profile,
            source_id=source_id,
            start=start,
            end=end,
            search=request.GET.get("search"),
            page=None,
            paginate=False,
        )
    except PermissionError:
        return _private(JsonResponse({"error": "Permission denied"}, status=403))
    except LookupError:
        return _private(JsonResponse({"error": "Unknown calendar source"}, status=404))
    except Exception:  # noqa: BLE001
        return _private(JsonResponse({"error": "Calendar source unavailable"}, status=502))
    ics = generate_calendar_ics(
        event_list(payload),
        prodid=str(get_calendar_setting("ICS_PRODID")),
        tzid=profile.time_zone or str(get_calendar_setting("ICS_TZID")),
        uid_domain=str(get_calendar_setting("ICS_UID_DOMAIN")),
        name=source_id,
    )
    return _ics_response(ics, f"{source_id}.ics")


@require_GET
def calendar_ics(request: HttpRequest) -> HttpResponse:
    owner, error = _owner_or_401(request)
    if error:
        return _private(error)
    ranged = _range_or_400(request)
    if isinstance(ranged, JsonResponse):
        return _private(ranged)
    start, end = ranged
    profile = get_or_create_profile(owner)
    events: list[dict] = []
    failed = False
    for source in build_calendar_sources(owner, profile):
        try:
            payload = load_source_events(
                request=request,
                owner=owner,
                profile=profile,
                source_id=source["id"],
                start=start,
                end=end,
                search=request.GET.get("search"),
                page=None,
                paginate=False,
            )
            events.extend(event_list(payload))
        except Exception:  # noqa: BLE001
            failed = True
    ics = generate_calendar_ics(
        events,
        prodid=str(get_calendar_setting("ICS_PRODID")),
        tzid=profile.time_zone or str(get_calendar_setting("ICS_TZID")),
        uid_domain=str(get_calendar_setting("ICS_UID_DOMAIN")),
        name="Calendar",
    )
    response = _ics_response(ics, "calendar.ics")
    if failed:
        response["X-Calendar-Partial"] = "true"
    return response
