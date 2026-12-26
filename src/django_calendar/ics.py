"""Complete iCalendar (ICS) parse, generate, and export service.

Parse inbound feeds into js-calendar events, and generate RFC 5545 payloads
from plain data: one event or a full calendar, with timezone, organizer,
attendees, contact, URLs, and all-day windows.
"""

from __future__ import annotations

import re
import tempfile
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, BinaryIO
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django_calendar.events import add_day, normalize_event
from django_calendar.ics_rrule import expand_event

DEFAULT_TZID = "Europe/Paris"
DEFAULT_PRODID = "-//Octolo//django-calendar//FR"
DEFAULT_UID_DOMAIN = "django-calendar"

DURATION_RE = re.compile(
    r"^(?P<sign>[+-])?P"
    r"(?:(?P<weeks>\d+)W)?"
    r"(?:(?P<days>\d+)D)?"
    r"(?:T(?:(?P<hours>\d+)H)?(?:(?P<minutes>\d+)M)?(?:(?P<seconds>\d+)S)?)?$"
)


def unfold_ics(payload: str) -> list[str]:
    lines: list[str] = []
    for raw in payload.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if raw.startswith((" ", "\t")) and lines:
            lines[-1] += raw[1:]
        else:
            lines.append(raw)
    return lines


def fold_ics_line(line: str) -> str:
    encoded = line.encode("utf-8")
    if len(encoded) <= 75:
        return line
    chunks: list[str] = []
    remaining = encoded
    first = True
    while remaining:
        limit = 75 if first else 74
        chunk = remaining[:limit]
        while chunk and (chunk[-1] & 0xC0) == 0x80:
            chunk = chunk[:-1]
        if not chunk:
            chunk = remaining[:1]
        chunks.append(chunk.decode("utf-8"))
        remaining = remaining[len(chunk) :]
        first = False
    return "\r\n ".join(chunks)


def escape_ics_text(value: str) -> str:
    return (
        str(value)
        .replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
        .replace("\r", "\\n")
    )


def unescape_ics_text(value: str) -> str:
    result: list[str] = []
    index = 0
    while index < len(value):
        char = value[index]
        if char == "\\" and index + 1 < len(value):
            nxt = value[index + 1]
            mapping = {"n": "\n", "N": "\n", ",": ",", ";": ";", "\\": "\\"}
            result.append(mapping.get(nxt, nxt))
            index += 2
            continue
        result.append(char)
        index += 1
    return "".join(result)


def _parse_property(line: str) -> tuple[str, dict[str, str], str] | None:
    if ":" not in line:
        return None
    left, value = line.split(":", 1)
    parts = left.split(";")
    name = parts[0].upper()
    params: dict[str, str] = {}
    for item in parts[1:]:
        if "=" in item:
            key, param_value = item.split("=", 1)
            params[key.upper()] = param_value.strip('"')
    return name, params, value


def _zone(tzid: str | None) -> ZoneInfo | timezone:
    if not tzid or tzid.upper() in {"UTC", "GMT", "Z"}:
        return timezone.utc
    try:
        return ZoneInfo(tzid)
    except ZoneInfoNotFoundError:
        return timezone.utc


def _parse_ics_datetime(value: str, params: dict[str, str]) -> tuple[str, bool]:
    text = value.strip()
    if params.get("VALUE") == "DATE" or (len(text) == 8 and text.isdigit()):
        day = f"{text[0:4]}-{text[4:6]}-{text[6:8]}"
        return day, True
    if text.endswith("Z") and "T" in text:
        stamp = datetime.strptime(text, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
        return stamp.strftime("%Y-%m-%dT%H:%M:%SZ"), False
    if "T" in text:
        stamp = datetime.strptime(text[:15], "%Y%m%dT%H%M%S")
        tzid = params.get("TZID")
        if tzid:
            aware = stamp.replace(tzinfo=_zone(tzid))
            return aware.isoformat(), False
        return stamp.strftime("%Y-%m-%dT%H:%M:%S"), False
    day = f"{text[0:4]}-{text[4:6]}-{text[6:8]}"
    return day, True


def _parse_duration(value: str) -> timedelta | None:
    match = DURATION_RE.match(value.strip())
    if match is None:
        return None
    delta = timedelta(
        weeks=int(match.group("weeks") or 0),
        days=int(match.group("days") or 0),
        hours=int(match.group("hours") or 0),
        minutes=int(match.group("minutes") or 0),
        seconds=int(match.group("seconds") or 0),
    )
    if match.group("sign") == "-":
        return -delta
    return delta


def _apply_duration(start: str, all_day: bool, duration: timedelta) -> str:
    if all_day:
        start_day = date.fromisoformat(start[:10])
        return (start_day + duration).isoformat()
    if start.endswith("Z"):
        instant = datetime.strptime(start, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        return (instant + duration).strftime("%Y-%m-%dT%H:%M:%SZ")
    instant = datetime.fromisoformat(start)
    ended = instant + duration
    if ended.tzinfo is None:
        return ended.strftime("%Y-%m-%dT%H:%M:%S")
    return ended.isoformat()


def parse_ics_events(
    payload: str,
    *,
    start: str | None = None,
    end: str | None = None,
) -> list[dict[str, Any]]:
    raw_events: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for line in unfold_ics(payload):
        if line == "BEGIN:VEVENT":
            current = {"exdates": []}
            continue
        if line == "END:VEVENT":
            if current and current.get("start") and current.get("title"):
                raw_events.append(current)
            current = None
            continue
        parsed = _parse_property(line) if current is not None else None
        if current is None or parsed is None:
            continue
        name, params, value = parsed
        if name == "UID":
            current["uid"] = unescape_ics_text(value)
        elif name == "SUMMARY":
            current["title"] = unescape_ics_text(value)
        elif name == "DESCRIPTION":
            current["description"] = unescape_ics_text(value)
        elif name == "LOCATION":
            current["location"] = unescape_ics_text(value)
        elif name == "URL":
            current["url"] = value
        elif name == "STATUS":
            current["status"] = value.strip().upper()
        elif name == "RRULE":
            current["rrule"] = value.strip()
        elif name == "RECURRENCE-ID":
            recurrence, _all_day = _parse_ics_datetime(value, params)
            current["recurrence_id"] = recurrence
        elif name == "EXDATE":
            for item in value.split(","):
                excluded, _all_day = _parse_ics_datetime(item, params)
                current["exdates"].append(excluded)
        elif name == "DTSTART":
            start_value, all_day = _parse_ics_datetime(value, params)
            current["start"] = start_value
            current["all_day"] = all_day
        elif name == "DTEND":
            end_value, all_day = _parse_ics_datetime(value, params)
            current["end"] = end_value
            current["all_day"] = current.get("all_day", all_day)
        elif name == "DURATION" and current.get("start"):
            duration = _parse_duration(value)
            if duration is not None:
                current["end"] = _apply_duration(
                    str(current["start"]),
                    bool(current.get("all_day")),
                    duration,
                )
                if current.get("all_day") and current["end"] == current["start"]:
                    current["end"] = add_day(str(current["start"])[:10])
    exceptions = {
        (item.get("uid"), item.get("recurrence_id"))
        for item in raw_events
        if item.get("recurrence_id")
    }
    events: list[dict[str, Any]] = []
    for item in raw_events:
        if item.get("status") == "CANCELLED":
            continue
        occurrences = [item]
        if item.get("rrule") and not item.get("recurrence_id"):
            occurrences = expand_event(item, start=start, end=end)
        for occurrence in occurrences:
            marker = occurrence.get("start")
            if (item.get("uid"), marker) in exceptions or (
                item.get("uid"),
                str(marker)[:10],
            ) in exceptions:
                continue
            events.append(
                normalize_event(
                    event_id=str(occurrence.get("uid") or occurrence["start"]),
                    title=str(occurrence.get("title") or ""),
                    start=str(occurrence["start"]),
                    end=occurrence.get("end"),
                    all_day=bool(occurrence.get("all_day")),
                    description=occurrence.get("description"),
                    location=occurrence.get("location"),
                    metadata={"url": occurrence["url"]} if occurrence.get("url") else None,
                )
            )
    return events


def parse_ics(payload: str) -> dict[str, Any]:
    calendar: dict[str, Any] = {
        "prodid": None,
        "method": None,
        "version": None,
        "events": parse_ics_events(payload),
    }
    for line in unfold_ics(payload):
        parsed = _parse_property(line)
        if parsed is None:
            continue
        name, _params, value = parsed
        if name == "PRODID":
            calendar["prodid"] = unescape_ics_text(value)
        elif name == "METHOD":
            calendar["method"] = value.strip().upper()
        elif name == "VERSION":
            calendar["version"] = value.strip()
        elif name == "BEGIN" and value.strip().upper() == "VEVENT":
            break
    return calendar


@dataclass
class IcsPerson:
    email: str
    name: str = ""
    role: str | None = None
    partstat: str | None = None
    rsvp: bool | None = None


@dataclass
class IcsContact:
    name: str = ""
    phone: str = ""
    email: str = ""


@dataclass
class IcsEvent:
    uid: str
    title: str
    start: date | datetime | str
    end: date | datetime | str | None = None
    all_day: bool | None = None
    description: str | None = None
    location: str | None = None
    url: str | None = None
    url2: str | None = None
    contact: IcsContact | dict[str, Any] | None = None
    organizer: IcsPerson | dict[str, Any] | None = None
    attendees: list[IcsPerson | dict[str, Any]] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)


def _as_person(value: IcsPerson | dict[str, Any] | None) -> IcsPerson | None:
    if value is None:
        return None
    if isinstance(value, IcsPerson):
        return value
    email = str(value.get("email") or "").strip()
    if not email:
        return None
    rsvp = value.get("rsvp")
    return IcsPerson(
        email=email,
        name=str(value.get("name") or ""),
        role=str(value["role"]) if value.get("role") else None,
        partstat=str(value["partstat"]) if value.get("partstat") else None,
        rsvp=bool(rsvp) if rsvp is not None else None,
    )


def _as_contact(value: IcsContact | dict[str, Any] | None) -> IcsContact | None:
    if value is None:
        return None
    if isinstance(value, IcsContact):
        return value
    return IcsContact(
        name=str(value.get("name") or ""),
        phone=str(value.get("phone") or ""),
        email=str(value.get("email") or ""),
    )


def _event_from_mapping(value: IcsEvent | dict[str, Any]) -> IcsEvent:
    if isinstance(value, IcsEvent):
        return value
    attendees = value.get("attendees") or []
    reserved = {
        "id",
        "uid",
        "title",
        "summary",
        "start",
        "end",
        "allDay",
        "all_day",
        "description",
        "location",
        "url",
        "url2",
        "contact",
        "organizer",
        "attendees",
        "permissions",
        "metadata",
        "display",
        "type",
        "color",
    }
    extra = {key: item for key, item in value.items() if key not in reserved}
    metadata = value.get("metadata") if isinstance(value.get("metadata"), dict) else {}
    return IcsEvent(
        uid=str(value.get("uid") or value.get("id") or ""),
        title=str(value.get("title") or value.get("summary") or "(untitled)"),
        start=value.get("start"),
        end=value.get("end"),
        all_day=value.get("all_day", value.get("allDay")),
        description=value.get("description"),
        location=value.get("location"),
        url=value.get("url") or metadata.get("url"),
        url2=value.get("url2"),
        contact=value.get("contact"),
        organizer=value.get("organizer"),
        attendees=list(attendees),
        extra=extra,
    )


def _is_all_day(event: IcsEvent) -> bool:
    if event.all_day is not None:
        return bool(event.all_day)
    start = event.start
    if isinstance(start, datetime):
        return False
    if isinstance(start, date):
        return True
    text = str(start)
    return len(text) == 10 and "T" not in text


def _as_date(value: date | datetime | str) -> date:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def _as_datetime(value: date | datetime | str, tzid: str) -> datetime:
    zone = _zone(tzid)
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=zone)
        return value.astimezone(zone)
    if isinstance(value, date):
        return datetime.combine(value, time.min, tzinfo=zone)
    text = str(value)
    if text.endswith("Z"):
        instant = datetime.fromisoformat(text.replace("Z", "+00:00"))
        return instant.astimezone(zone)
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=zone)
    return parsed.astimezone(zone)


def _offset_text(delta: timedelta) -> str:
    total = int(delta.total_seconds())
    sign = "+" if total >= 0 else "-"
    total = abs(total)
    hours, rem = divmod(total, 3600)
    minutes = rem // 60
    return f"{sign}{hours:02d}{minutes:02d}"


def _vtimezone_lines(tzid: str, around: datetime) -> list[str]:
    zone = _zone(tzid)
    if zone is timezone.utc or tzid.upper() in {"UTC", "GMT"}:
        return []
    start = datetime(around.year - 1, 1, 1, tzinfo=timezone.utc)
    end = datetime(around.year + 2, 1, 1, tzinfo=timezone.utc)
    cursor = start
    previous = cursor.astimezone(zone).utcoffset() or timedelta(0)
    transitions: list[tuple[datetime, timedelta, timedelta]] = []
    while cursor <= end:
        offset = cursor.astimezone(zone).utcoffset() or timedelta(0)
        if offset != previous:
            transitions.append((cursor, previous, offset))
            previous = offset
        cursor += timedelta(hours=1)
    lines = ["BEGIN:VTIMEZONE", f"TZID:{tzid}"]
    if not transitions:
        sample = around.astimezone(zone) if around.tzinfo else around.replace(tzinfo=zone)
        offset = sample.utcoffset() or timedelta(0)
        name = sample.tzname() or tzid
        lines.extend(
            [
                "BEGIN:STANDARD",
                f"DTSTART:{around.year}0101T000000",
                f"TZOFFSETFROM:{_offset_text(offset)}",
                f"TZOFFSETTO:{_offset_text(offset)}",
                f"TZNAME:{escape_ics_text(name)}",
                "END:STANDARD",
            ]
        )
    for instant, from_offset, to_offset in transitions:
        local_from = (instant + from_offset).replace(tzinfo=None)
        component = "DAYLIGHT" if to_offset > from_offset else "STANDARD"
        name = (instant + timedelta(seconds=1)).astimezone(zone).tzname() or component
        lines.extend(
            [
                f"BEGIN:{component}",
                f"DTSTART:{local_from.strftime('%Y%m%dT%H%M%S')}",
                f"TZOFFSETFROM:{_offset_text(from_offset)}",
                f"TZOFFSETTO:{_offset_text(to_offset)}",
                f"TZNAME:{escape_ics_text(name)}",
                f"END:{component}",
            ]
        )
    lines.append("END:VTIMEZONE")
    return lines


def _uid(value: str, domain: str) -> str:
    text = value.strip() or "event"
    if "@" in text:
        return text
    return f"{text}@{domain}"


def _contact_line(contact: IcsContact) -> str:
    parts: list[str] = []
    if contact.name:
        parts.append(contact.name)
    if contact.phone:
        parts.append(f"Tél : {contact.phone}")
    if contact.email:
        parts.append(f"Email : {contact.email}")
    return " - ".join(parts)


def _mailto_line(kind: str, person: IcsPerson, default_name: str) -> str:
    params = [f"CN={escape_ics_text(person.name or default_name)}"]
    if person.role:
        params.append(f"ROLE={person.role}")
    if person.partstat:
        params.append(f"PARTSTAT={person.partstat}")
    if person.rsvp:
        params.append("RSVP=TRUE")
    return f"{kind};{';'.join(params)}:mailto:{person.email}"


class IcsCalendar:
    """Build a VCALENDAR payload from one or more events."""

    def __init__(
        self,
        *,
        prodid: str = DEFAULT_PRODID,
        method: str = "PUBLISH",
        tzid: str = DEFAULT_TZID,
        uid_domain: str = DEFAULT_UID_DOMAIN,
        name: str | None = None,
    ) -> None:
        self.prodid = prodid
        self.method = method
        self.tzid = tzid
        self.uid_domain = uid_domain
        self.name = name
        self.events: list[IcsEvent] = []

    def add_event(self, event: IcsEvent | dict[str, Any]) -> IcsEvent:
        parsed = _event_from_mapping(event)
        self.events.append(parsed)
        return parsed

    def _event_lines(self, event: IcsEvent, stamp: datetime) -> list[str]:
        all_day = _is_all_day(event)
        lines = [
            "BEGIN:VEVENT",
            f"UID:{escape_ics_text(_uid(event.uid, self.uid_domain))}",
            f"DTSTAMP:{stamp.strftime('%Y%m%dT%H%M%SZ')}",
            f"SUMMARY:{escape_ics_text(event.title)}",
        ]
        if all_day:
            start_day = _as_date(event.start)
            end_day = _as_date(event.end) if event.end else start_day + timedelta(days=1)
            if end_day <= start_day:
                end_day = start_day + timedelta(days=1)
            lines.append(f"DTSTART;VALUE=DATE:{start_day.strftime('%Y%m%d')}")
            lines.append(f"DTEND;VALUE=DATE:{end_day.strftime('%Y%m%d')}")
        else:
            start_dt = _as_datetime(event.start, self.tzid)
            end_dt = (
                _as_datetime(event.end, self.tzid)
                if event.end
                else start_dt + timedelta(hours=2)
            )
            if self.tzid.upper() in {"UTC", "GMT"}:
                lines.append(f"DTSTART:{start_dt.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}")
                lines.append(f"DTEND:{end_dt.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}")
            else:
                lines.append(f"DTSTART;TZID={self.tzid}:{start_dt.strftime('%Y%m%dT%H%M%S')}")
                lines.append(f"DTEND;TZID={self.tzid}:{end_dt.strftime('%Y%m%dT%H%M%S')}")
        description = event.description
        if event.url and not description:
            description = f"Voir les détails ici : {event.url}"
        if description:
            lines.append(f"DESCRIPTION:{escape_ics_text(description)}")
        if event.location:
            lines.append(f"LOCATION:{escape_ics_text(event.location)}")
        if event.url:
            lines.append(f"URL:{event.url}")
        if event.url2:
            lines.append(f"X-URL-SECONDARY:{event.url2}")
        contact = _as_contact(event.contact)
        if contact and _contact_line(contact):
            lines.append(f"CONTACT:{escape_ics_text(_contact_line(contact))}")
        organizer = _as_person(event.organizer)
        if organizer:
            person = IcsPerson(
                email=organizer.email,
                name=organizer.name or "Organisateur",
                role=organizer.role or "CHAIR",
            )
            lines.append(_mailto_line("ORGANIZER", person, "Organisateur"))
        for raw_attendee in event.attendees:
            attendee = _as_person(raw_attendee)
            if attendee is None:
                continue
            person = IcsPerson(
                email=attendee.email,
                name=attendee.name or "Invité",
                role=attendee.role or "REQ-PARTICIPANT",
                partstat=attendee.partstat or "NEEDS-ACTION",
                rsvp=True if attendee.rsvp is None else attendee.rsvp,
            )
            lines.append(_mailto_line("ATTENDEE", person, "Invité"))
        for key, value in event.extra.items():
            if value is None:
                continue
            lines.append(f"{str(key).upper()}:{escape_ics_text(str(value))}")
        lines.append("END:VEVENT")
        return lines

    def to_ical(self) -> bytes:
        stamp = datetime.now(timezone.utc)
        lines = [
            "BEGIN:VCALENDAR",
            f"PRODID:{self.prodid}",
            "VERSION:2.0",
            "CALSCALE:GREGORIAN",
            f"METHOD:{self.method}",
        ]
        if self.name:
            lines.append(f"X-WR-CALNAME:{escape_ics_text(self.name)}")
        timed = [event for event in self.events if not _is_all_day(event)]
        if timed and self.tzid.upper() not in {"UTC", "GMT"}:
            around = _as_datetime(timed[0].start, self.tzid)
            lines.extend(_vtimezone_lines(self.tzid, around))
        for event in self.events:
            lines.extend(self._event_lines(event, stamp))
        lines.append("END:VCALENDAR")
        payload = "\r\n".join(fold_ics_line(line) for line in lines) + "\r\n"
        return payload.encode("utf-8")


def generate_calendar_ics(
    events: list[IcsEvent | dict[str, Any]],
    *,
    prodid: str = DEFAULT_PRODID,
    method: str = "PUBLISH",
    tzid: str = DEFAULT_TZID,
    uid_domain: str = DEFAULT_UID_DOMAIN,
    name: str | None = None,
) -> bytes:
    calendar = IcsCalendar(
        prodid=prodid,
        method=method,
        tzid=tzid,
        uid_domain=uid_domain,
        name=name,
    )
    for event in events:
        calendar.add_event(event)
    return calendar.to_ical()


def generate_ics(uid: str, title: str, date: date | datetime | str, **kwargs: Any) -> bytes:
    """Build a single-event ICS payload, matching Octolo's ``helpers.ics`` API."""
    tzid = str(kwargs.pop("tzid", DEFAULT_TZID))
    prodid = str(kwargs.pop("prodid", DEFAULT_PRODID))
    method = str(kwargs.pop("method", "PUBLISH"))
    uid_domain = str(kwargs.pop("uid_domain", DEFAULT_UID_DOMAIN))
    event = {
        "uid": uid,
        "title": title,
        "start": date,
        "end": kwargs.pop("end", None),
        "all_day": kwargs.pop("all_day", None),
        "location": kwargs.pop("location", None),
        "description": kwargs.pop("description", None),
        "url": kwargs.pop("url", None),
        "url2": kwargs.pop("url2", None),
        "contact": kwargs.pop("contact", None),
        "organizer": kwargs.pop("organizer", None),
        "attendees": kwargs.pop("attendees", None) or [],
        **kwargs,
    }
    return generate_calendar_ics(
        [event],
        prodid=prodid,
        method=method,
        tzid=tzid,
        uid_domain=uid_domain,
    )


def generate_ics_file(
    uid: str,
    title: str,
    date: date | datetime | str,
    **kwargs: Any,
) -> BinaryIO:
    prefix = str(kwargs.pop("prefix", "invite"))
    handle = tempfile.NamedTemporaryFile(prefix=f"{prefix}-", suffix=".ics", delete=False)
    handle.write(generate_ics(uid, title, date, **kwargs))
    handle.seek(0)
    return handle
