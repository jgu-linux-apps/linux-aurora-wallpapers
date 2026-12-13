"""The decision made by the scheduled-check action (shared/protocol.md, section 4). Pure functions."""
from datetime import datetime, timedelta

from .timeutil import parse

BACKOFF_BASE = timedelta(minutes=50)   # a little under the hourly timer, which has a random delay
BACKOFF_MAX = timedelta(hours=6)


def parse_hhmm(text):
    try:
        h, m = (int(x) for x in text.split(":"))
    except (AttributeError, ValueError):
        return 8, 0
    return (h, m) if 0 <= h < 24 and 0 <= m < 60 else (8, 0)


def _local(day, h, m):
    # a naive wall-clock time turned aware with the system's rules for that date (daylight saving safe)
    return datetime(day.year, day.month, day.day, h, m).astimezone()


def last_scheduled_moment(now, change_time):
    """Today at change_time if that has passed, otherwise yesterday at change_time (local time)."""
    h, m = parse_hhmm(change_time)
    local_now = now.astimezone()
    today = _local(local_now, h, m)
    if today <= now:
        return today
    return _local(local_now - timedelta(days=1), h, m)


def next_scheduled_moment(now, change_time):
    """The next change_time after now (local time): today if it has not passed yet, else tomorrow."""
    h, m = parse_hhmm(change_time)
    local_now = now.astimezone()
    today = _local(local_now, h, m)
    return today if today > now else _local(local_now + timedelta(days=1), h, m)


def backoff(failures):
    if failures <= 0:
        return timedelta(0)
    return min(BACKOFF_MAX, BACKOFF_BASE * (2 ** (failures - 1)))


def decide(now, *, enabled, change_time, satisfies_manual, current, last_scheduled_success,
           last_scheduled_attempt, failures):
    """Return (change: bool, reason: str). Times are aware datetimes or None."""
    if not enabled:
        return False, "disabled"
    moment = last_scheduled_moment(now, change_time)
    if last_scheduled_success is not None and last_scheduled_success >= moment:
        return False, "done-today"
    if satisfies_manual and current and current.get("set_by") != "scheduled":
        set_at = parse(current.get("set_at"))
        if set_at is not None and set_at >= moment:
            return False, "manual-counts"
    if failures and last_scheduled_attempt is not None and now - last_scheduled_attempt < backoff(failures):
        return False, "backoff"
    return True, "due"
