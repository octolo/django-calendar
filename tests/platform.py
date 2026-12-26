from tests.meetings.calendar import meeting_events
from tests.tasks.calendar import task_events

APP_PROCESSORS = (meeting_events, task_events)


def platform_events(*, request, owner, start, end, profile, search=None):
    events = []
    for processor in APP_PROCESSORS:
        events.extend(
            processor(
                request=request,
                owner=owner,
                start=start,
                end=end,
                profile=profile,
                search=search,
            )
        )
    events.sort(key=lambda item: (item.start, item.calendar_id))
    return events
