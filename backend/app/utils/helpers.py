from datetime import datetime, timedelta


def format_datetime(dt_str: str) -> str:
    """Return a human-friendly datetime string."""
    try:
        dt = datetime.strptime(dt_str, '%Y-%m-%d %H:%M:%S')
        return dt.strftime('%b %d, %Y %I:%M %p')
    except Exception:
        return dt_str or ''


def get_time_slots(start: str = '09:00', end: str = '17:00',
                   duration: int = 15) -> list:
    """Generate time slots between start and end with given duration (minutes)."""
    slots = []
    fmt = '%H:%M'
    current = datetime.strptime(start, fmt)
    finish  = datetime.strptime(end, fmt)
    if duration is None or duration <= 0:
        # A non-positive duration would never advance `current`, hanging
        # the caller forever. Treat it as a bad schedule and return no slots
        # rather than looping indefinitely.
        return slots
    while current < finish:
        slots.append(current.strftime(fmt))
        current += timedelta(minutes=duration)
    return slots


def rows_to_dict(rows) -> list:
    """Convert sqlite3.Row objects to plain dicts."""
    return [dict(row) for row in rows] if rows else []


def row_to_dict(row) -> dict:
    return dict(row) if row else {}


def is_past_slot(date_str: str, time_slot: str) -> bool:
    """Return True if the given date (YYYY-MM-DD) + time slot (HH:MM)
    is earlier than the server's current local time. Used to stop
    patients from booking (or seeing) appointment times that have
    already passed today."""
    try:
        slot_dt = datetime.strptime(f"{date_str} {time_slot}", '%Y-%m-%d %H:%M')
    except (ValueError, TypeError):
        return False
    return slot_dt < datetime.now()


def is_valid_date(date_str: str) -> bool:
    """Return True if date_str is a real calendar date in YYYY-MM-DD
    format. Routes should call this before passing user-supplied dates
    to datetime.strptime() for day-of-week lookups, since strptime
    raises an uncaught ValueError (-> 500) on anything malformed."""
    try:
        datetime.strptime(date_str, '%Y-%m-%d')
        return True
    except (ValueError, TypeError):
        return False
