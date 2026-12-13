"""Local, time-zone aware times in the ISO 8601 form used by state.json."""
from datetime import datetime


def now():
    return datetime.now().astimezone()


def iso(dt):
    return dt.isoformat(timespec="seconds") if dt else None


def parse(text):
    if not text:
        return None
    try:
        dt = datetime.fromisoformat(text)
    except (TypeError, ValueError):
        return None
    return dt if dt.tzinfo else dt.astimezone()
