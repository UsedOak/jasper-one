"""Shared business calendar from the current settings revision.

Workflow rules and screen labels read this module so the timezone, weekly hours
and holidays cannot drift. Legacy workflow revisions do not use it unless they
carry their own pinned calendar snapshot.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

UTC = "UTC"
WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
LABELS = {
    "America/New_York": "Eastern time",
    "America/Chicago": "Central time",
    "America/Denver": "Mountain time",
    "America/Los_Angeles": "Pacific time",
    "UTC": "UTC",
}
DEFAULT_TIMEZONE = "America/New_York"


def label(zone):
    if zone in LABELS:
        return LABELS[zone]
    if zone == "UTC":
        return "UTC"
    return zone.rsplit("/", 1)[-1].replace("_", " ") + " time"


def _seed_week():
    return {day: [{"start": "00:00", "end": "24:00"}] for day in WEEKDAYS}


def _fallback():
    return {
        "settings": None,
        "timezone": DEFAULT_TIMEZONE,
        "label": LABELS[DEFAULT_TIMEZONE],
        "week": _seed_week(),
        "holidays": [],
    }


def current():
    """Return the active business calendar snapshot and its settings revision."""
    from .models import SettingsRevision

    head = SettingsRevision.objects.order_by("-version").first()
    if head is None or not isinstance(head.document, dict):
        return _fallback()
    try:
        zone = head.document["locale"]["timezone"]
        week = head.document["hours"]["week"]
        holidays = [item["date"] for item in head.document["hours"]["holidays"]]
    except (KeyError, TypeError):
        return _fallback()
    return {
        "settings": str(head.id),
        "timezone": zone,
        "label": label(zone),
        "week": {day: week.get(day, []) for day in WEEKDAYS},
        "holidays": sorted(holidays),
    }


def snapshot():
    """Pinned calendar shape stored in a recipe or manual task."""
    cal = current()
    return {
        "settings": cal["settings"],
        "timezone": cal["timezone"],
        "week": cal["week"],
        "holidays": cal["holidays"],
    }


def today(calendar=None):
    cal = calendar or current()
    return datetime.now(ZoneInfo(cal["timezone"])).date()


def zone(calendar=None):
    cal = calendar or current()
    return ZoneInfo(cal["timezone"])
