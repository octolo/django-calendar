# Platform events

Platform events come from the host application. django-calendar does not own
those models. A processor returns a Django manager, queryset, or iterable of
model instances already filtered by range and business permissions.

```python
DJANGO_CALENDAR = {
    "PLATFORM_EVENT_PROCESSORS": [
        "myapp.calendar.platform_events",
    ],
}

def platform_events(*, request, owner, start, end, profile, search=None):
    return Meeting.objects.filter(...)
```

A processor entry can also be a dict:

```python
{
    "id": "platform:meetings",
    "label": "Meetings",
    "processor": "myapp.calendar.meeting_events",
}
```

The first string processor uses source id `platform`. Later string processors
use `platform-2`, `platform-3`, and so on.

Several host apps can keep their own processors. A platform processor then
groups those results for the calendar source that shows every platform event:

```python
def platform_events(*, request, owner, start, end, profile, search=None):
    events = []
    events.extend(
        meeting_events(
            request=request,
            owner=owner,
            start=start,
            end=end,
            profile=profile,
            search=search,
        )
    )
    events.extend(
        task_events(
            request=request,
            owner=owner,
            start=start,
            end=end,
            profile=profile,
            search=search,
        )
    )
    return events
```

Give each object a stable `calendar_id` when two models can share the same
primary key.

## Mapping

By default, objects are mapped with `PLATFORM_EVENT_FIELDS`. Field paths may
use dots. `PLATFORM_EVENT_MAPPER` can replace the default mapper with a
callable that returns a js-calendar event dict.

## Pagination

If `profile.paginate_events` is false, the events endpoint returns the full
list for the range.

If it is true, the endpoint returns:

```python
{"results": [...], "count": 42, "page": 1, "pages": 3}
```

js-calendar keeps requesting pages until the range is exhausted. Pagination
protects the API. It does not hide events from the calendar.

ICS downloads always load the full range.
