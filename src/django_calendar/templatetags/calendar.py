from django import template
from django.urls import reverse

register = template.Library()


@register.inclusion_tag("django_calendar/widget.html", takes_context=True)
def calendar(context):
    request = context.get("request")
    profile = context.get("profile")
    return {
        "request": request,
        "profile": profile,
        "config_url": reverse("django_calendar:config"),
    }
