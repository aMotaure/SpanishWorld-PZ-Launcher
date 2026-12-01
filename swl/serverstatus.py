"""Estado publico del servidor y horario de reinicios."""

from __future__ import annotations

import calendar
import datetime as dt


UTC = dt.timezone.utc


def _last_sunday(year: int, month: int) -> int:
    return max(week[calendar.SUNDAY] for week in calendar.monthcalendar(year, month))


def madrid_offset(value: dt.datetime) -> dt.timedelta:
    value = value.astimezone(UTC)
    start = dt.datetime(value.year, 3, _last_sunday(value.year, 3), 1, tzinfo=UTC)
    end = dt.datetime(value.year, 10, _last_sunday(value.year, 10), 1, tzinfo=UTC)
    return dt.timedelta(hours=2 if start <= value < end else 1)


def next_restart(now_utc: dt.datetime, hours: list[int]) -> dt.datetime:
    now_utc = now_utc.astimezone(UTC)
    local_now = (now_utc + madrid_offset(now_utc)).replace(tzinfo=None)
    for day_delta in range(3):
        day = local_now.date() + dt.timedelta(days=day_delta)
        for hour in sorted(set(hours)):
            local_target = dt.datetime.combine(day, dt.time(hour))
            for offset_hours in (1, 2):
                candidate = (local_target - dt.timedelta(hours=offset_hours)).replace(tzinfo=UTC)
                if candidate > now_utc and candidate + madrid_offset(candidate) == local_target.replace(tzinfo=UTC):
                    return candidate
    raise ValueError("horario de reinicios vacio")
