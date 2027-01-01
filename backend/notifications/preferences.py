"""Personal notification preferences, quiet hours and push queue gating.

Preferences live in the reserved Account.notifications JSON column. The
schema is validated on save and old or partial values fall back to the
owner-confirmed defaults (U1–U6 and Stage 8.2 O08, 2026-12-25). Quiet hours
delay push only; the banner and center always remain available.
"""

import re
from datetime import UTC, datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from configuration import calendar as business_calendar
from core.models import Account
from django.db import transaction
from django.utils.timezone import now
from foundation.policy import PersonalAccess, expect_version
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import JSONParser
from rest_framework.response import Response

from .models import PushDelivery, PushSubscription

CATEGORIES = (
    "task_ready",
    "reminders",
    "overdue",
    "escalations",
    "service_followups",
    "correspondence",
)
PRIORITY_NAMES = ("Critical", "High", "Standard", "Informational")
KIND_CATEGORY = {
    "task_ready": "task_ready",
    "reminder": "reminders",
    "overdue": "overdue",
    "work_escalated": "escalations",
    "service_followup": "service_followups",
    "correspondence": "correspondence",
    "vault_expiry": "reminders",
    "backup_health": "reminders",
}
QUIET_BYPASS_PRIORITY = "Critical"
QUIET_BYPASS_KINDS = ("overdue", "work_escalated")
TIME_RE = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")
MAX_REMINDERS = 3
MAX_OFFSET = 43200


def _defaults():
    # Owner-confirmed defaults (U1–U6 and Stage 8.2 O08, 2026-12-25).
    return {
        "push_enabled": False,
        "categories": {
            "task_ready": False,
            "reminders": False,
            "overdue": False,
            "escalations": True,
            "service_followups": False,
            "correspondence": False,
        },
        "priorities": {name: True for name in PRIORITY_NAMES},
        "reminders": [1440, 60],
        "quiet_hours": {"enabled": False, "start": "22:00", "end": "07:00"},
        "escalations": True,
    }


def _valid_time(value):
    return isinstance(value, str) and bool(TIME_RE.fullmatch(value))


def normalize_stored(raw):
    """Return a complete safe view without rewriting stored legacy data."""
    result = _defaults()
    if not isinstance(raw, dict):
        return result
    if type(raw.get("push_enabled")) is bool:
        result["push_enabled"] = raw["push_enabled"]
    if type(raw.get("escalations")) is bool:
        result["escalations"] = raw["escalations"]
    categories = raw.get("categories")
    if isinstance(categories, dict):
        for key in CATEGORIES:
            if type(categories.get(key)) is bool:
                result["categories"][key] = categories[key]
    priorities = raw.get("priorities")
    if isinstance(priorities, dict):
        for key in PRIORITY_NAMES:
            if type(priorities.get(key)) is bool:
                result["priorities"][key] = priorities[key]
    reminders = raw.get("reminders")
    if (
        isinstance(reminders, list)
        and len(reminders) <= MAX_REMINDERS
        and all(type(item) is int and 0 <= item <= MAX_OFFSET for item in reminders)
        and len(set(reminders)) == len(reminders)
    ):
        result["reminders"] = list(reminders)
    quiet = raw.get("quiet_hours")
    if isinstance(quiet, dict):
        if type(quiet.get("enabled")) is bool:
            result["quiet_hours"]["enabled"] = quiet["enabled"]
        if (
            _valid_time(quiet.get("start"))
            and _valid_time(quiet.get("end"))
            and quiet["start"] != quiet["end"]
        ):
            result["quiet_hours"]["start"] = quiet["start"]
            result["quiet_hours"]["end"] = quiet["end"]
    return result


def view(account):
    return normalize_stored(
        account.notifications if isinstance(account.notifications, dict) else {}
    )


def _invalid(message="Review the notification settings."):
    raise ValidationError({"detail": message})


def validate_preferences(data):
    if not isinstance(data, dict) or set(data) != {
        "push_enabled",
        "categories",
        "priorities",
        "reminders",
        "quiet_hours",
        "escalations",
    }:
        _invalid("Send every notification preference once.")
    if type(data["push_enabled"]) is not bool:
        _invalid("Choose whether push delivery is enabled.")
    if type(data["escalations"]) is not bool:
        _invalid("Choose whether to receive escalation notifications.")
    categories = data["categories"]
    if not isinstance(categories, dict) or set(categories) != set(CATEGORIES):
        _invalid("Send each notification category once.")
    if any(type(categories[key]) is not bool for key in CATEGORIES):
        _invalid("Notification categories must be true or false.")
    priorities = data["priorities"]
    if not isinstance(priorities, dict) or set(priorities) != set(PRIORITY_NAMES):
        _invalid("Send each notification priority once.")
    if any(type(priorities[key]) is not bool for key in PRIORITY_NAMES):
        _invalid("Notification priorities must be true or false.")
    reminders = data["reminders"]
    if not isinstance(reminders, list) or len(reminders) > MAX_REMINDERS:
        _invalid("Use up to three reminder offsets.")
    if any(type(item) is not int or not 0 <= item <= MAX_OFFSET for item in reminders):
        _invalid("Reminder offsets must be whole minutes from 0 to 43,200.")
    if len(set(reminders)) != len(reminders):
        _invalid("Choose each reminder offset once.")
    quiet = data["quiet_hours"]
    if not isinstance(quiet, dict) or set(quiet) != {"enabled", "start", "end"}:
        _invalid("Review the quiet hours.")
    if type(quiet["enabled"]) is not bool:
        _invalid("Choose whether quiet hours are enabled.")
    if not _valid_time(quiet["start"]) or not _valid_time(quiet["end"]):
        _invalid("Quiet hours must use HH:MM.")
    if quiet["start"] == quiet["end"]:
        _invalid("Quiet hours start and end must differ.")
    return {
        "push_enabled": data["push_enabled"],
        "categories": {key: categories[key] for key in CATEGORIES},
        "priorities": {key: priorities[key] for key in PRIORITY_NAMES},
        "reminders": list(reminders),
        "quiet_hours": {
            "enabled": quiet["enabled"],
            "start": quiet["start"],
            "end": quiet["end"],
        },
        "escalations": data["escalations"],
    }


def quiet_bypass(kind, priority):
    return priority == QUIET_BYPASS_PRIORITY or kind in QUIET_BYPASS_KINDS


def _minutes(value):
    hours, minutes = value.split(":")
    return int(hours) * 60 + int(minutes)


def _inside_wall(local, quiet):
    current = (
        local.hour * 60
        + local.minute
        + (local.second + local.microsecond / 1_000_000) / 60
    )
    start = _minutes(quiet["start"])
    end = _minutes(quiet["end"])
    if start < end:
        return start <= current < end
    return current >= start or current < end


def _end_candidates(zone, day, wall):
    naive = datetime.combine(day, time.fromisoformat(wall))
    candidates = []
    for fold in (0, 1):
        candidate = naive.replace(tzinfo=zone, fold=fold).astimezone(UTC)
        if candidate.astimezone(zone).replace(tzinfo=None) == naive:
            candidates.append(candidate)
    if candidates:
        return candidates
    # A spring-forward gap skips the requested wall time. Move to the first
    # valid local minute at or after it, matching the shared workflow calendar.
    step = naive
    for _ in range(48 * 60):
        step += timedelta(minutes=1)
        candidate = step.replace(tzinfo=zone, fold=0).astimezone(UTC)
        if candidate.astimezone(zone).replace(tzinfo=None) == step:
            return [candidate]
    return []


def quiet_not_before(preferences, at, kind, priority, calendar=None):
    """First UTC instant at which a push may send, using the current business zone."""
    if not preferences["quiet_hours"]["enabled"] or quiet_bypass(kind, priority):
        return at.astimezone(UTC)
    calendar = calendar or business_calendar.current()
    try:
        zone = ZoneInfo(calendar["timezone"])
    except (ZoneInfoNotFoundError, ValueError, OSError, TypeError):
        zone = ZoneInfo("UTC")
    quiet = preferences["quiet_hours"]
    local = at.astimezone(zone)
    if not _inside_wall(local, quiet):
        return at.astimezone(UTC)
    start = _minutes(quiet["start"])
    end = _minutes(quiet["end"])
    current = (
        local.hour * 60
        + local.minute
        + (local.second + local.microsecond / 1_000_000) / 60
    )
    overnight = start > end
    end_day = local.date()
    if overnight and current >= start:
        end_day = end_day + timedelta(days=1)
    candidates = [
        candidate
        for candidate in _end_candidates(zone, end_day, quiet["end"])
        if candidate > at.astimezone(UTC)
    ]
    if candidates:
        return min(candidates)
    probe = at.astimezone(UTC) + timedelta(minutes=1)
    limit = probe + timedelta(days=2)
    while probe <= limit:
        if not _inside_wall(probe.astimezone(zone), quiet):
            return probe
        probe += timedelta(minutes=1)
    return at.astimezone(UTC)


def push_gate(account, kind, priority):
    prefs = view(account)
    category = KIND_CATEGORY.get(kind)
    if not prefs["push_enabled"]:
        return "Account push disabled"
    if not category or not prefs["categories"].get(category, False):
        return "Category filtered"
    if not prefs["priorities"].get(priority, False):
        return "Priority filtered"
    if kind == "work_escalated" and not prefs["escalations"]:
        return "Escalation notices disabled"
    return "Eligible"


def queue_deliveries(notification):
    """Queue per-device rows for allowed active subscriptions. No network call."""
    account = notification.account
    prefs = view(account)
    if push_gate(account, notification.kind, notification.priority) != "Eligible":
        return 0
    subscriptions = list(
        PushSubscription.objects.filter(account=account, disabled_at__isnull=True)
    )
    if not subscriptions:
        return 0
    at = now()
    not_before = quiet_not_before(prefs, at, notification.kind, notification.priority)
    created = 0
    for subscription in subscriptions:
        _, made = PushDelivery.objects.get_or_create(
            notification=notification,
            subscription=subscription,
            defaults={
                "status": "queued",
                "not_before": not_before,
                "next_attempt": not_before,
            },
        )
        if made:
            created += 1
    return created


def preferences_payload(account):
    calendar = business_calendar.current()
    return {
        "version": account.version,
        "preferences": view(account),
        "timezone": calendar["timezone"],
        "timezoneLabel": calendar["label"],
    }


def _check(condition, message):
    if not condition:
        _invalid(message)


@api_view(["GET", "POST"])
@permission_classes([PersonalAccess])
@parser_classes([JSONParser])
def notifications_preferences(request):
    if request.method == "GET":
        account = Account.objects.get(pk=request.user.account.pk)
        return Response(preferences_payload(account))
    from core.accounts import event, locked

    data = request.data
    _check(
        isinstance(data, dict) and set(data) == {"version", "preferences"},
        "Send a version and notification preferences.",
    )
    version = data.get("version")
    _check(
        type(version) is int and version >= 1,
        "Reload notification settings and try again.",
    )
    clean = validate_preferences(data.get("preferences"))
    with transaction.atomic():
        account = locked(request)
        expect_version(
            account.version,
            version,
            "Your account changed. Reload notification settings.",
        )
        account.notifications = clean
        account.version += 1
        account.save(update_fields=["notifications", "version"])
        event(request.user, account, "notifications.updated")
    return Response(preferences_payload(account))
