"""Expand a subset of RFC 5545 recurrence rules onto a visible range."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from django_calendar.events import add_day

WEEKDAYS = {"MO": 0, "TU": 1, "WE": 2, "TH": 3, "FR": 4, "SA": 5, "SU": 6}
MAX_OCCURRENCES = 400


def parse_rrule(value: str) -> dict[str, str]:
    parts: dict[str, str] = {}
    for item in value.split(";"):
        if "=" not in item:
            continue
        key, raw = item.split("=", 1)
        parts[key.strip().upper()] = raw.strip()
    return parts


def expand_event(
    event: dict[str, Any],
    *,
    start: str | None,
    end: str | None,
) -> list[dict[str, Any]]:
    rule = event.get("rrule")
    if not rule:
        return [event]
    window_start = start or str(event["start"])[:10]
    if end:
        window_end = end
    else:
        window_end = (date.fromisoformat(window_start) + timedelta(days=366)).isoformat()
    starts = list(_occurrence_starts(event, parse_rrule(str(rule)), window_start, window_end))
    excluded = set(event.get("exdates") or [])
    duration = _duration(event)
    expanded = []
    for occurrence in starts:
        key = occurrence[:10] if event.get("all_day") else occurrence
        if key in excluded or occurrence in excluded:
            continue
        clone = dict(event)
        clone["start"] = occurrence
        clone["end"] = _shift_end(occurrence, duration, bool(event.get("all_day")))
        clone["uid"] = f"{event.get('uid') or occurrence}:{occurrence}"
        expanded.append(clone)
        if len(expanded) >= MAX_OCCURRENCES:
            break
    return expanded


def _occurrence_starts(
    event: dict[str, Any],
    rule: dict[str, str],
    window_start: str,
    window_end: str,
) -> list[str]:
    freq = rule.get("FREQ", "").upper()
    interval = max(int(rule.get("INTERVAL") or 1), 1)
    count = int(rule["COUNT"]) if rule.get("COUNT") else None
    until = rule.get("UNTIL")
    byday = [item[-2:] for item in (rule.get("BYDAY") or "").split(",") if item]
    cursor = _as_cursor(str(event["start"]), bool(event.get("all_day")))
    produced = 0
    starts: list[str] = []
    guard = 0
    while guard < 5000:
        guard += 1
        stamp = _format_cursor(cursor, bool(event.get("all_day")), str(event["start"]))
        if until and _until_passed(stamp, until, bool(event.get("all_day"))):
            break
        if _matches(cursor, freq, byday, rule, event):
            produced += 1
            if _in_window(stamp, window_start, window_end, bool(event.get("all_day"))):
                starts.append(stamp)
            if count is not None and produced >= count:
                break
        if stamp[:10] >= window_end and (count is None or produced >= (count or 0)):
            if stamp[:10] >= window_end:
                break
        cursor = _advance(cursor, freq, interval, byday)
        if cursor is None:
            break
    return starts


def _as_cursor(start: str, all_day: bool) -> date | datetime:
    if all_day or "T" not in start:
        return date.fromisoformat(start[:10])
    if start.endswith("Z"):
        return datetime.fromisoformat(start.replace("Z", "+00:00"))
    return datetime.fromisoformat(start)


def _format_cursor(cursor: date | datetime, all_day: bool, original: str) -> str:
    if all_day or isinstance(cursor, date) and not isinstance(cursor, datetime):
        return cursor.isoformat()[:10]
    text = cursor.isoformat()
    if original.endswith("Z"):
        return cursor.strftime("%Y-%m-%dT%H:%M:%SZ")
    return text


def _matches(
    cursor: date | datetime,
    freq: str,
    byday: list[str],
    rule: dict[str, str],
    event: dict[str, Any],
) -> bool:
    day = cursor if isinstance(cursor, date) and not isinstance(cursor, datetime) else cursor.date()
    if byday and freq in {"WEEKLY", "DAILY"}:
        wanted = {WEEKDAYS[item] for item in byday if item in WEEKDAYS}
        if wanted and day.weekday() not in wanted:
            return False
    if rule.get("BYMONTHDAY") and day.day != int(rule["BYMONTHDAY"]):
        return False
    if rule.get("BYMONTH") and day.month != int(rule["BYMONTH"]):
        return False
    if freq == "WEEKLY" and not byday:
        start = _as_cursor(str(event["start"]), bool(event.get("all_day")))
        start_day = start if isinstance(start, date) and not isinstance(start, datetime) else start.date()
        if day.weekday() != start_day.weekday():
            return False
    return True


def _advance(
    cursor: date | datetime,
    freq: str,
    interval: int,
    byday: list[str],
) -> date | datetime | None:
    step_days = 1
    if freq == "DAILY":
        step_days = interval
    elif freq == "WEEKLY" and byday:
        step_days = 1
    elif freq == "WEEKLY":
        step_days = 7 * interval
    elif freq == "MONTHLY":
        return _add_months(cursor, interval)
    elif freq == "YEARLY":
        return _add_months(cursor, 12 * interval)
    else:
        return None
    return cursor + timedelta(days=step_days)


def _add_months(cursor: date | datetime, months: int) -> date | datetime:
    month_index = cursor.month - 1 + months
    year = cursor.year + month_index // 12
    month = month_index % 12 + 1
    day = min(cursor.day, _month_length(year, month))
    if isinstance(cursor, datetime):
        return cursor.replace(year=year, month=month, day=day)
    return date(year, month, day)


def _month_length(year: int, month: int) -> int:
    if month == 12:
        nxt = date(year + 1, 1, 1)
    else:
        nxt = date(year, month + 1, 1)
    return (nxt - timedelta(days=1)).day


def _duration(event: dict[str, Any]) -> timedelta:
    start = str(event["start"])
    end = str(event.get("end") or "")
    all_day = bool(event.get("all_day"))
    if all_day:
        start_day = date.fromisoformat(start[:10])
        end_day = date.fromisoformat((end or add_day(start[:10]))[:10])
        return end_day - start_day
    start_dt = _as_cursor(start, False)
    end_dt = _as_cursor(end or start, False)
    if isinstance(start_dt, datetime) and isinstance(end_dt, datetime):
        return end_dt - start_dt
    return timedelta(hours=1)


def _shift_end(start: str, duration: timedelta, all_day: bool) -> str:
    if all_day:
        return (date.fromisoformat(start[:10]) + duration).isoformat()
    cursor = _as_cursor(start, False)
    if isinstance(cursor, datetime):
        ended = cursor + duration
        if start.endswith("Z"):
            return ended.strftime("%Y-%m-%dT%H:%M:%SZ")
        return ended.isoformat()
    return start


def _in_window(stamp: str, start: str, end: str, all_day: bool) -> bool:
    if all_day:
        return stamp[:10] < end and add_day(stamp[:10]) > start
    return stamp[:10] >= start and stamp[:10] < end


def _until_passed(stamp: str, until: str, all_day: bool) -> bool:
    if all_day or len(until) == 8:
        until_day = f"{until[0:4]}-{until[4:6]}-{until[6:8]}" if until.isdigit() else until[:10]
        return stamp[:10] > until_day
    until_stamp = until
    if until.endswith("Z") and "T" in until:
        until_stamp = f"{until[0:4]}-{until[4:6]}-{until[6:8]}T{until[9:11]}:{until[11:13]}:{until[13:15]}Z"
    return stamp > until_stamp
