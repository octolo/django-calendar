from datetime import datetime

from django.utils.timezone import make_aware

from tests.tasks.models import Task


def task_events(*, request, owner, start, end, profile, search=None):
    queryset = Task.objects.all().order_by("start", "id")
    if search:
        queryset = queryset.filter(title__icontains=search)
    start_dt = make_aware(datetime.fromisoformat(f"{start}T00:00:00"))
    end_dt = make_aware(datetime.fromisoformat(f"{end}T00:00:00"))
    return queryset.filter(start__lt=end_dt, end__gt=start_dt)
