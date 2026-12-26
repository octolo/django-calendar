from datetime import date

from django.contrib.auth.views import redirect_to_login
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.urls import reverse
from django.views import View

from django_calendar.conf import get_calendar_setting
from django_calendar.models.profile import get_or_create_profile
from django_calendar.owners import resolve_owner


class CalendarPageView(View):
    def dispatch(self, request: HttpRequest, *args, **kwargs) -> HttpResponse:
        if get_calendar_setting("LOGIN_REQUIRED") and not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        return super().dispatch(request, *args, **kwargs)

    def get(self, request: HttpRequest) -> HttpResponse:
        owner = resolve_owner(request)
        profile = get_or_create_profile(owner) if owner is not None else None
        year = date.today().year
        ics_url = (
            f"{reverse('django_calendar:ics')}?from={year}-01-01&to={year + 1}-01-01"
        )
        return render(
            request,
            "django_calendar/calendar.html",
            {
                "profile": profile,
                "config_url": "django_calendar:config",
                "ics_url": ics_url,
            },
        )


calendar_page = CalendarPageView.as_view()
