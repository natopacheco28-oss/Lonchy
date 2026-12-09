"""Formato de fechas y horas. Todo el software usa 12 horas (AM/PM)."""

from __future__ import annotations

from datetime import datetime


def _to_datetime(value: str | datetime | None) -> datetime | None:
    """Accept datetime, ISO text or SQLite text. Return None when unreadable."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    text = str(value).strip().replace("T", " ")
    if not text:
        return None
    for fmt, size in (
        ("%Y-%m-%d %H:%M:%S", 19),
        ("%Y-%m-%d %H:%M", 16),
        ("%Y-%m-%d", 10),
    ):
        try:
            return datetime.strptime(text[:size], fmt)
        except ValueError:
            continue
    return None


def format_time(value: str | datetime | None) -> str:
    """Return a 12 hour time, for example «3:05 PM»."""
    moment = _to_datetime(value)
    if moment is None:
        return ""
    hour = moment.hour % 12 or 12
    suffix = "AM" if moment.hour < 12 else "PM"
    return f"{hour}:{moment.minute:02d} {suffix}"


def format_date(value: str | datetime | None) -> str:
    """Return a short date, for example «09/12/2026»."""
    moment = _to_datetime(value)
    if moment is None:
        return ""
    return f"{moment.day:02d}/{moment.month:02d}/{moment.year}"


def format_datetime(value: str | datetime | None) -> str:
    """Return date and 12 hour time, for example «09/12/2026 3:05 PM»."""
    moment = _to_datetime(value)
    if moment is None:
        return ""
    return f"{format_date(moment)} {format_time(moment)}"
