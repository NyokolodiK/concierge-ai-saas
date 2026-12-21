"""Dependency-free iCalendar (RFC 5545) VEVENT parser for room availability sync."""

from datetime import date, datetime, timedelta


def _parse_ical_date(raw_value: str) -> date:
    """Parse YYYYMMDD or YYYYMMDDTHHMMSS(Z) into a calendar date."""
    cleaned = raw_value.strip().rstrip("Z")
    if "T" in cleaned:
        return datetime.strptime(cleaned[:15], "%Y%m%dT%H%M%S").date()
    return datetime.strptime(cleaned[:8], "%Y%m%d").date()


def parse_ical_blocked_dates(ical_text: str) -> tuple[int, list[date]]:
    """Extract all blocked stay dates [DTSTART, DTEND) from VEVENT blocks.

    Returns (events_parsed, sorted_unique_blocked_dates).
    """
    events_parsed = 0
    blocked_dates: set[date] = set()
    in_event = False
    dtstart: date | None = None
    dtend: date | None = None

    for raw_line in ical_text.splitlines():
        line = raw_line.strip()
        if line == "BEGIN:VEVENT":
            in_event = True
            dtstart = None
            dtend = None
        elif line == "END:VEVENT" and in_event:
            in_event = False
            if dtstart is not None:
                end_date = dtend if (dtend is not None and dtend > dtstart) else dtstart + timedelta(days=1)
                current = dtstart
                while current < end_date:
                    blocked_dates.add(current)
                    current += timedelta(days=1)
                events_parsed += 1
        elif in_event and ":" in line:
            key_part, value_part = line.split(":", 1)
            prop_name = key_part.split(";", 1)[0].upper()
            if prop_name == "DTSTART":
                dtstart = _parse_ical_date(value_part)
            elif prop_name == "DTEND":
                dtend = _parse_ical_date(value_part)

    return events_parsed, sorted(blocked_dates)
