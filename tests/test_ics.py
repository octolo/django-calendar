from datetime import datetime
from zoneinfo import ZoneInfo

from django_calendar.ics import (
    generate_calendar_ics,
    generate_ics,
    parse_ics,
    parse_ics_events,
    unfold_ics,
)

SAMPLE = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:meet-1
SUMMARY:Standup
DTSTART:20260202T090000Z
DTEND:20260202T093000Z
LOCATION:Paris
END:VEVENT
BEGIN:VEVENT
UID:holiday-1
SUMMARY:Break
DTSTART;VALUE=DATE:20260203
DTEND;VALUE=DATE:20260204
END:VEVENT
END:VCALENDAR
"""

FOLDED = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:fold-1
SUMMARY:Long
 title
DTSTART:20260202T100000Z
DURATION:PT1H
DESCRIPTION:Line one\\nLine two\\, with comma
END:VEVENT
END:VCALENDAR
"""


def _unfold(payload: bytes) -> str:
    return "".join(f"{line}\n" for line in unfold_ics(payload.decode("utf-8")))


def test_parse_ics_events() -> None:
    events = parse_ics_events(SAMPLE)
    assert events[0]["id"] == "meet-1"
    assert events[0]["start"] == "2026-02-02T09:00:00Z"
    assert events[0]["allDay"] is False
    assert events[1]["allDay"] is True
    assert events[1]["start"] == "2026-02-03"


def test_parse_rrule_expands_visible_occurrences() -> None:
    payload = """BEGIN:VCALENDAR
BEGIN:VEVENT
UID:weekly-1
SUMMARY:Standup
DTSTART:20260202T090000Z
DTEND:20260202T093000Z
RRULE:FREQ=WEEKLY;COUNT=4
EXDATE:20260216T090000Z
END:VEVENT
END:VCALENDAR
"""
    events = parse_ics_events(payload, start="2026-02-01", end="2026-03-01")
    starts = [event["start"] for event in events]
    assert starts == [
        "2026-02-02T09:00:00Z",
        "2026-02-09T09:00:00Z",
        "2026-02-23T09:00:00Z",
    ]


def test_parse_folded_duration_and_escapes() -> None:
    events = parse_ics_events(FOLDED)
    assert events[0]["title"] == "Longtitle"
    assert events[0]["end"] == "2026-02-02T11:00:00Z"
    assert events[0]["description"] == "Line one\nLine two, with comma"


def test_generate_ics_includes_invite_fields() -> None:
    start = datetime(2026, 6, 20, 14, 0, tzinfo=ZoneInfo("Europe/Paris"))
    payload = generate_ics(
        "meeting-uid",
        "Réunion Projet",
        start,
        end=datetime(2026, 6, 20, 15, 0, tzinfo=ZoneInfo("Europe/Paris")),
        location="123 Rue de Paris, 75001 Paris",
        description="Réunion d'équipe",
        url="https://meet.example.test/abc",
        contact={"name": "Jean Martin", "phone": "+33 1 23 45 67 89", "email": "contact@example.com"},
        organizer={"name": "Jean Martin", "email": "jean.martin@example.com"},
        attendees=[{"name": "Alice Dupont", "email": "alice@example.com"}],
    )
    text = _unfold(payload)
    assert "BEGIN:VCALENDAR" in text
    assert "BEGIN:VTIMEZONE" in text
    assert "TZID:Europe/Paris" in text
    assert "UID:meeting-uid@django-calendar" in text
    assert "SUMMARY:Réunion Projet" in text
    assert "DTSTART;TZID=Europe/Paris:20260620T140000" in text
    assert "DTEND;TZID=Europe/Paris:20260620T150000" in text
    assert "LOCATION:123 Rue de Paris\\, 75001 Paris" in text
    assert "ORGANIZER;CN=Jean Martin;ROLE=CHAIR:mailto:jean.martin@example.com" in text
    assert "ATTENDEE;CN=Alice Dupont;ROLE=REQ-PARTICIPANT;PARTSTAT=NEEDS-ACTION;RSVP=TRUE:mailto:alice@example.com" in text
    parsed = parse_ics_events(text)
    assert parsed[0]["title"] == "Réunion Projet"
    assert parsed[0]["location"] == "123 Rue de Paris, 75001 Paris"


def test_generate_calendar_ics_supports_all_day_and_multiple_events() -> None:
    payload = generate_calendar_ics(
        [
            {
                "id": "meet-1",
                "title": "Séance",
                "start": "2026-06-20T14:00:00+02:00",
                "end": "2026-06-20T16:00:00+02:00",
            },
            {
                "id": "vote-1",
                "title": "Période de vote",
                "start": "2026-06-13",
                "end": "2026-06-21",
                "allDay": True,
            },
        ],
        name="Assemblée",
    )
    text = _unfold(payload)
    parsed = parse_ics(text)
    assert parsed["method"] == "PUBLISH"
    assert text.count("BEGIN:VEVENT") == 2
    assert "X-WR-CALNAME:Assemblée" in text
    assert "DTSTART;VALUE=DATE:20260613" in text
    assert "DTEND;VALUE=DATE:20260621" in text
    assert {event["id"] for event in parsed["events"]} == {
        "meet-1@django-calendar",
        "vote-1@django-calendar",
    }
