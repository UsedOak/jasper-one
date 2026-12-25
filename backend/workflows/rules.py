"""Pure configuration, preview and scheduling rules. Never evaluate input as code."""

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import re

from configuration.calendar import WEEKDAYS

UTC = timezone.utc
ZONE = ZoneInfo("America/New_York")
PRIORITIES = ["Critical", "High", "Standard", "Informational"]
PARTIES = ["Operator", "Customer", "External provider"]
STATES = [
    "Pending prerequisites",
    "Ready",
    "In progress",
    "Waiting",
    "On hold",
    "Completed",
    "Skipped",
    "Cancelled",
]
FINAL = STATES[-3:]
MANUAL = ["Deposit attested", "Customer approval", "Customer feedback", "Work requested"]
VERIFIED = {
    "Website release verified": "Jasper One",
    "Deposit verified": "Inkvoice",
    "Agreement executed": "DocuSeal",
}
EMIT = [
    "Review requested",
    "Preview ready",
    "Revision requested",
    "Handoff requested",
    "Work recorded",
]
KICKOFF = "Synthetic project kickoff"
TRIGGERS = [
    KICKOFF,
    "project.created",
    "project.updated",
    "project.equipment_linked",
    "project.material_linked",
    "Action completed",
    *MANUAL,
    *VERIFIED,
    *EMIT,
]
CONDITIONS = [
    "Always",
    "Needs domain",
    "Has domain",
    "Needs hosting",
    "Has hosting",
    "WordPress",
    "Static",
    "Other",
]
# Owner-confirmed O08 deadline and escalation rules (2026-12-25): no business-wide
# default deadline and no default escalation; each outcome may set its own.
UNITS = ["Immediately", "Hours", "Calendar days", "Business days", "Weeks", "Fixed", "None"]
ESCALATION_UNITS = ["Hours", "Business days"]
SERVICE_TRIGGERS = [
    "Intake review",
    "Ticket created",
    "Ticket waiting",
    "Follow-up scheduled",
    "Order drafted",
    "Authorization requested",
    "Authorization verified",
    "Order scheduled",
    "Work completed",
    "Billing review",
]
MODULES = {"Projects": ["Website", "Infrastructure", "Any"], "Service": ["Any"]}
SOURCES = {
    "Jasper One",
    "Inkvoice",
    "DocuSeal",
    "Gmail",
    "Customers",
    "Equipment",
    "Service tickets",
    "Work orders",
    "Websites",
    "Infrastructure",
    "Projects",
}
CRITERIA = ["Manual", "Deposit verified", "Agreement executed"]
TYPES = ["Action", "Event"]
CALENDAR_KEYS = {"settings", "timezone", "week", "holidays"}
TIME_RE = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")


def require(ok, message="Invalid workflow configuration."):
    if not ok:
        raise ValueError(message)


def text(value, limit=160, required=True):
    require(
        isinstance(value, str)
        and len(value) <= limit
        and "\0" not in value
        and (not required or value.strip())
    )
    return value.strip()


def _minutes(value, label):
    require(
        isinstance(value, str) and (TIME_RE.fullmatch(value) or value == "24:00"),
        f"{label} must use HH:MM.",
    )
    hours, minutes = value.split(":")
    return int(hours) * 60 + int(minutes)


def validate_calendar(value):
    """Validate and normalize a pinned calendar snapshot."""
    require(isinstance(value, dict), "Business calendar must be an object.")
    require(set(value) == CALENDAR_KEYS, "Business calendar has unknown or missing keys.")
    settings = value["settings"]
    require(
        settings is None
        or (
            isinstance(settings, str)
            and 1 <= len(settings) <= 64
            and re.fullmatch(r"[0-9a-fA-F-]+", settings)
        ),
        "Business calendar settings reference is not valid.",
    )
    zone_key = value["timezone"]
    require(
        isinstance(zone_key, str) and 1 <= len(zone_key) <= 64,
        "Choose a valid business timezone.",
    )
    try:
        ZoneInfo(zone_key)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        raise ValueError(f"Timezone {zone_key!r} is not a valid IANA timezone.") from None
    week = value["week"]
    require(
        isinstance(week, dict) and set(week) == set(WEEKDAYS),
        "Business calendar must define each weekday.",
    )
    clean_week = {}
    for day in WEEKDAYS:
        intervals = week[day]
        require(
            isinstance(intervals, list) and len(intervals) <= 2,
            f"{day} must have zero to two intervals.",
        )
        previous = None
        clean = []
        for item in intervals:
            require(
                isinstance(item, dict) and set(item) == {"start", "end"},
                f"{day} intervals need start and end.",
            )
            start = _minutes(item["start"], f"{day} start")
            end = _minutes(item["end"], f"{day} end")
            require(item["start"] != "24:00", f"{day} start cannot be 24:00.")
            require(end > start, f"{day} intervals must end after they start.")
            require(
                previous is None or start >= previous,
                f"{day} intervals must be ordered and cannot overlap.",
            )
            previous = end
            clean.append({"start": item["start"], "end": item["end"]})
        clean_week[day] = clean
    holidays = value["holidays"]
    require(
        isinstance(holidays, list) and len(holidays) <= 120,
        "Business calendar holidays must be a list of at most 120 dates.",
    )
    clean_holidays = []
    seen = set()
    for item in holidays:
        require(
            isinstance(item, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", item),
            "Business calendar holidays must use YYYY-MM-DD.",
        )
        try:
            day = date.fromisoformat(item).isoformat()
        except ValueError:
            raise ValueError(f"Holiday date {item!r} is not a valid date.") from None
        require(day not in seen, "Business calendar holiday dates must be unique.")
        seen.add(day)
        clean_holidays.append(day)
    clean_holidays.sort()
    return {
        "settings": settings,
        "timezone": zone_key,
        "week": clean_week,
        "holidays": clean_holidays,
    }


def validate_escalation(value):
    if value is None:
        return None
    require(
        isinstance(value, dict) and set(value) == {"unit", "amount", "anchor"},
        "Escalation needs a unit, amount and anchor.",
    )
    require(
        value["unit"] in ESCALATION_UNITS,
        "Choose Hours or Business days for escalation.",
    )
    # Confirmed O08 scale: 1-3660 hours or business days, from deadline or activation.
    require(
        type(value["amount"]) is int and 1 <= value["amount"] <= 3660,
        "Escalation amount must be a whole number from 1 to 3660.",
    )
    require(
        value["anchor"] in ("Deadline", "Activation"),
        "Choose Deadline or Activation for escalation.",
    )
    return dict(unit=value["unit"], amount=value["amount"], anchor=value["anchor"])


def _resolve_local(zone, naive):
    """Resolve a local wall time in a zone.

    Ambiguous times use the earlier occurrence (fold=0). Nonexistent times move
    forward to the first valid local time at or after the requested wall time.
    """
    candidate = naive.replace(tzinfo=zone, fold=0)
    if candidate.astimezone(UTC).astimezone(zone).replace(tzinfo=None) != naive:
        step = naive
        for _ in range(48 * 60):
            step += timedelta(minutes=1)
            check = step.replace(tzinfo=zone, fold=0)
            if check.astimezone(UTC).astimezone(zone).replace(tzinfo=None) == step:
                return check
        return candidate
    return candidate


def local(value, calendar=None):
    parsed = datetime.fromisoformat(text(value, 40))
    require(parsed.tzinfo is not None or "T" in value, "Specify a time.")
    if parsed.tzinfo is None:
        zone = ZoneInfo(calendar["timezone"]) if calendar else ZONE
        aware = parsed.replace(tzinfo=zone, fold=0)
        require(
            aware.astimezone(UTC).astimezone(zone).replace(tzinfo=None) == parsed,
            "This local time does not exist.",
        )
        return aware.astimezone(UTC)
    return parsed.astimezone(UTC)


def local_text(value, calendar=None):
    if value is None:
        return None
    zone = ZoneInfo(calendar["timezone"]) if calendar else ZONE
    return value.astimezone(zone).isoformat(timespec="minutes")


def _holidays(rule, calendar):
    values = set(rule.get("holidays", []) or [])
    if calendar:
        values.update(calendar.get("holidays", []) or [])
    return values


def _open_day(calendar, day, holidays):
    if day.weekday() >= 5 or day.isoformat() in holidays:
        return False
    if calendar is None:
        return True
    return bool(calendar["week"].get(WEEKDAYS[day.weekday()]))


def _inside(calendar, at_local, holidays):
    if calendar is None:
        return True
    if at_local.date().isoformat() in holidays:
        return False
    intervals = calendar["week"].get(WEEKDAYS[at_local.weekday()]) or []
    minutes = at_local.hour * 60 + at_local.minute + (
        at_local.second + at_local.microsecond / 1_000_000
    ) / 60
    for item in intervals:
        if _minutes(item["start"], "start") <= minutes < _minutes(item["end"], "end"):
            return True
    return False


def _interval_open(zone, calendar, day, item):
    naive = datetime.combine(day, time.fromisoformat(item["start"]))
    return _resolve_local(zone, naive)


def _next_opening(calendar, zone, at_local, holidays):
    """First opening strictly after the given local wall time."""
    day = at_local.date()
    naive_now = at_local.replace(tzinfo=None)
    for _ in range(367):
        if _open_day(calendar, day, holidays):
            for item in calendar["week"].get(WEEKDAYS[day.weekday()]) or []:
                opening = _interval_open(zone, calendar, day, item)
                if day > at_local.date() or opening.replace(tzinfo=None) > naive_now:
                    return opening
        day += timedelta(days=1)
    return None


def _business_days_due(calendar, start, amount, holidays):
    # Confirmed roll rule: keep wall time inside open hours; otherwise move to the
    # next opening. Owner-confirmed as O08 and Stage 8.1 U1 on 2026-12-25.
    zone = ZoneInfo(calendar["timezone"])
    at_local = start.astimezone(zone)
    day = at_local.date()
    remaining = amount
    guard = 0
    wall = at_local.replace(tzinfo=None)
    while remaining:
        day += timedelta(days=1)
        guard += 1
        if _open_day(calendar, day, holidays):
            remaining -= 1
        if guard > 3660:
            target_naive = datetime.combine(day, wall.time())
            return _resolve_local(zone, target_naive).astimezone(UTC)
    target_naive = datetime.combine(day, wall.time())
    target = _resolve_local(zone, target_naive)
    if _inside(calendar, target, holidays):
        return target.astimezone(UTC)
    opening = _next_opening(calendar, zone, target, holidays)
    return (opening or target).astimezone(UTC)


def due(rule, event, activation=None, completed=None, calendar=None):
    unit = rule["unit"]
    if unit == "None":
        return None
    if unit == "Fixed":
        return local(rule["fixed"], calendar)
    start = {"Event": event, "Activation": activation, "Prerequisite": completed}.get(
        rule["anchor"]
    )
    if not start:
        return None
    start = start.astimezone(UTC)
    if unit == "Immediately":
        return start
    amount = rule["amount"]
    if unit == "Hours":
        return start + timedelta(hours=amount)
    if calendar is None:
        at = start.astimezone(ZONE)
        if unit == "Business days":
            while amount:
                at += timedelta(days=1)
                if at.weekday() < 5 and at.date().isoformat() not in rule.get(
                    "holidays", []
                ):
                    amount -= 1
        else:
            at += timedelta(days=amount * (7 if unit == "Weeks" else 1))
        return at.astimezone(UTC)
    zone = ZoneInfo(calendar["timezone"])
    holidays = _holidays(rule, calendar)
    if unit == "Business days":
        return _business_days_due(calendar, start, amount, holidays)
    at = start.astimezone(zone)
    naive = at.replace(tzinfo=None) + timedelta(
        days=amount * (7 if unit == "Weeks" else 1)
    )
    return _resolve_local(zone, naive).astimezone(UTC)


def escalation_due(config, deadline, activated=None, calendar=None, holidays=None):
    """Return the task's escalation threshold in UTC, or None when not calculable."""
    escalation = config.get("escalation") if isinstance(config, dict) else None
    if not escalation:
        return None
    start = deadline if escalation["anchor"] == "Deadline" else activated
    if not start:
        return None
    rule = {
        "unit": escalation["unit"],
        "amount": escalation["amount"],
        "anchor": "Event",
        "holidays": list(holidays or []),
    }
    return due(rule, start, calendar=calendar)


def timing(deadline, now, calendar=None):
    if deadline is None:
        return "No deadline"
    left = deadline - now
    if left < timedelta(0):
        return "Overdue"
    if left <= timedelta(minutes=1):
        return "Due immediately"
    zone = ZoneInfo(calendar["timezone"]) if calendar else ZONE
    if deadline.astimezone(zone).date() == now.astimezone(zone).date():
        return "Due today"
    return "Approaching due" if left <= timedelta(hours=24) else "Upcoming"


def matches(condition, context):
    if condition == "Always":
        return True
    if condition.startswith(("Has ", "Needs ")):
        value = context.get(condition.split()[1])
        return type(value) is bool and value == condition.startswith("Has ")
    return condition == context.get("platform")


def validate(spec):
    require(isinstance(spec, dict))
    require(
        spec.get("module") in MODULES and spec.get("category") in MODULES[spec["module"]]
    )
    service = spec["module"] == "Service"
    require(
        spec.get("trigger") in (SERVICE_TRIGGERS if service else TRIGGERS)
        and spec.get("condition") in CONDITIONS
    )
    if service:
        require(
            spec["condition"] == "Always" and not spec.get("classification"),
            "Choose a Service trigger.",
        )
    require(type(spec.get("enabled")) is bool)
    calendar = (
        validate_calendar(spec["calendar"]) if spec.get("calendar") is not None else None
    )
    extra = {}
    if spec["trigger"] == KICKOFF:
        settings = spec.get("kickoff")
        require(
            isinstance(settings, dict) and spec["category"] in ("Website", "Infrastructure")
        )
        require(
            spec["condition"] == "Always" and not spec.get("classification")
        )
        percent = settings.get("percent")
        require(
            type(percent) is int and 1 <= percent <= 100,
            "Enter a whole deposit percentage from 1 to 100.",
        )
        platform = settings.get("platform")
        require(
            platform
            in (("Static", "WordPress") if spec["category"] == "Website" else ("Infrastructure",))
        )
        extra["kickoff"] = {"percent": percent, "platform": platform}
    items = spec.get("rows")
    require(isinstance(items, list) and 1 <= len(items) <= 24, "Use 1–24 outcomes.")
    holidays = spec.get("holidays", [])
    require(isinstance(holidays, list) and len(holidays) <= 120)
    holidays = [date.fromisoformat(text(s, 10)).isoformat() for s in holidays]
    rows = []
    keys = set()
    for r in items:
        require(isinstance(r, dict))
        key = text(r.get("key"), 42)
        require(re.fullmatch("[a-zA-Z0-9_-]+", key) and key not in keys)
        deps = r.get("deps", [])
        require(
            isinstance(deps, list)
            and len(deps) <= 24
            and all(k in keys for k in deps),
            "Choose earlier prerequisites. Remove circular or missing references.",
        )
        require(r.get("type") in TYPES and r.get("condition") in CONDITIONS)
        require(
            r.get("priority") in PRIORITIES
            and r.get("party") in PARTIES
            and r.get("criteria") in CRITERIA
        )
        require(
            r.get("unit") in UNITS and r.get("anchor") in ["Event", "Activation", "Prerequisite"]
        )
        require(
            r["anchor"] != "Prerequisite" or r.get("base") in deps,
            "Select an anchor prerequisite.",
        )
        require(type(r.get("amount")) is int and 0 <= r["amount"] <= 3660)
        if service or extra:
            require(
                r["type"] == "Action"
                and r["criteria"] == "Manual"
                and r["condition"] == "Always"
                and r["party"] == "Operator",
                "Service and synthetic kickoff workflows support internal operator actions only.",
            )
        if spec["trigger"] == "Website release verified":
            require(
                r["type"] == "Action" and r["criteria"] == "Manual",
                "Website release creates operator tasks only.",
            )
        if r["unit"] == "Fixed":
            local(r.get("fixed"), calendar)
        if r["type"] == "Event":
            require(
                r.get("title") in EMIT
                and r["criteria"] == "Manual"
                and r["unit"] != "None",
                "Select a supported event and timing.",
            )
        escalation = validate_escalation(r.get("escalation"))
        rows.append(
            dict(
                key=key,
                title=text(r.get("title")),
                deps=deps,
                base=r.get("base") if r["anchor"] == "Prerequisite" else "",
                fixed=r.get("fixed") if r["unit"] == "Fixed" else "",
                notify=r.get("notify") is True,
                holidays=holidays,
                escalation=escalation,
                **{
                    k: r[k]
                    for k in [
                        "type",
                        "condition",
                        "priority",
                        "party",
                        "criteria",
                        "unit",
                        "anchor",
                        "amount",
                    ]
                },
            )
        )
        keys.add(key)
    result = dict(
        name=text(spec.get("name")),
        description=text(spec.get("description", ""), 800, False),
        classification=text(spec.get("classification", ""), 100, False),
        completedName=text(spec.get("completedName", ""), 160, False),
        rows=rows,
        holidays=holidays,
        **extra,
        **{k: spec[k] for k in ["enabled", "trigger", "category", "condition", "module"]},
    )
    if calendar is not None:
        result["calendar"] = calendar
    return result


def cycles(specs):
    edges = {}
    for s in specs:
        if not s["enabled"]:
            continue
        for r in s["rows"]:
            if r["type"] == "Event":
                edges.setdefault(s["trigger"], set()).add(r["title"])
    seen = set()

    def visit(k, path):
        require(k not in path, "Circular event chain. Change the trigger or outcome.")
        if k in seen:
            return
        for nxt in edges.get(k, ()):
            visit(nxt, path | {k})
        seen.add(k)

    for k in edges:
        visit(k, set())


def plan(spec, context, occurred, now):
    calendar = spec.get("calendar")
    if not matches(spec["condition"], context):
        return []
    result = []
    for row in spec["rows"]:
        skipped = not matches(row["condition"], context)
        state = "Skipped" if skipped else "Pending prerequisites" if row["deps"] else "Ready"
        active = now if state == "Ready" else None
        deadline = None if skipped else due(row, occurred, active, calendar=calendar)
        escalation = (
            None
            if skipped
            else escalation_due(
                row, deadline, active, calendar=calendar, holidays=row.get("holidays")
            )
        )
        result.append(
            dict(
                config=row,
                state=state,
                activated=active,
                deadline=deadline,
                deadline_local=local_text(deadline, calendar),
                escalation=escalation,
                escalation_local=local_text(escalation, calendar),
                skipped_reason=(
                    f"Condition not met: {row['condition']}" if skipped else None
                ),
                dependencies=list(row["deps"]),
            )
        )
    return result
