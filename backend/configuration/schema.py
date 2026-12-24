"""Validation and canonical serialization for the versioned business settings document.

The server validates every field. Unknown keys, malformed values and invalid
dependencies fail closed with a plain message. No input is ever evaluated as code.
"""

import copy
import hashlib
import json
import math
import re
from datetime import date
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import URLValidator, validate_email

SCHEMA = 1
EXPORT_FORMAT = "jasper-one.business-settings"
MAX_IMPORT_BYTES = 256 * 1024

WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
WEEKDAY_LABELS = {
    "mon": "Monday",
    "tue": "Tuesday",
    "wed": "Wednesday",
    "thu": "Thursday",
    "fri": "Friday",
    "sat": "Saturday",
    "sun": "Sunday",
}
SCOPES = [
    "customer",
    "opportunity",
    "equipment",
    "project",
    "service_ticket",
    "service_order",
]
SCOPE_LABELS = {
    "customer": "Customers",
    "opportunity": "Opportunities",
    "equipment": "Equipment",
    "project": "Projects",
    "service_ticket": "Service tickets",
    "service_order": "Service orders",
}
NUMBERING_TYPES = [
    "customer",
    "equipment",
    "project",
    "service_ticket",
    "service_order",
    "service_intake",
]
NUMBERING_LABELS = {
    "customer": "Customers",
    "equipment": "Equipment",
    "project": "Projects",
    "service_ticket": "Service tickets",
    "service_order": "Service orders",
    "service_intake": "Service requests",
}
SEED_PREFIXES = {
    "customer": "CUS",
    "equipment": "EQ",
    "project": "PRJ",
    "service_ticket": "TKT",
    "service_order": "WO",
    "service_intake": "REQ",
}
RESERVED_PREFIXES = {"JO7", "SYS"}
FIELD_TYPES = ["short_text", "long_text", "number", "date", "yes_no", "single_choice"]
FIELD_TYPE_LABELS = {
    "short_text": "Short text",
    "long_text": "Long text",
    "number": "Number",
    "date": "Date",
    "yes_no": "Yes or no",
    "single_choice": "Single choice",
}
SERVICE_PRIORITIES = ["Critical", "High", "Standard", "Informational"]

# Accent presets checked for at least 4.5:1 contrast on light and dark surfaces.
ACCENTS = {
    "default": {"label": "Jasper blue", "light": "#155de0", "dark": "#86b6ff"},
    "teal": {"label": "Deep teal", "light": "#0f6b63", "dark": "#7fd8cf"},
    "violet": {"label": "Indigo", "light": "#5b3cc4", "dark": "#c5b3ff"},
    "berry": {"label": "Berry", "light": "#a3264a", "dark": "#ffb1c2"},
}
LIGHT_SURFACE = "#ffffff"
DARK_SURFACE = "#141e2e"
PORTABLE_SECTIONS = [
    "business",
    "branding",
    "locale",
    "hours",
    "defaults",
    "numbering",
    "categories",
    "tags",
    "fields",
]
TOP_KEYS = [
    "schema",
    "business",
    "branding",
    "locale",
    "hours",
    "defaults",
    "numbering",
    "categories",
    "tags",
    "fields",
    "preview_policy",
]
SEED_PREVIEW_POLICY = {
    "base_domain": "projects.example.test",
    "target_pattern": "{slug}.projects.example.test",
}

KEY_PATTERN = re.compile(r"^[a-z][a-z0-9_-]{1,47}$")
PREFIX_PATTERN = re.compile(r"^(?=[A-Z0-9]*[A-Z])[A-Z0-9]{2,8}$")
TIME_PATTERN = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")
DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")
HOST_LABEL = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
MONEY_LIMIT = 1_000_000_000


def fail(message):
    raise ValueError(message)


def canonical(value):
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def digest(value):
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def _contrast(first, second):
    def luminance(color):
        text = color.lstrip("#")
        if len(text) != 6:
            fail("Invalid accent color.")
        channels = []
        for part in (text[0:2], text[2:4], text[4:6]):
            try:
                value = int(part, 16) / 255
            except ValueError:
                fail("Invalid accent color.")
            channels.append(
                value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4
            )
        return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]

    a, b = sorted((luminance(first), luminance(second)), reverse=True)
    return (a + 0.05) / (b + 0.05)


def _line(value, label, limit, required=False):
    if not isinstance(value, str):
        fail(f"{label} must be text.")
    value = value.strip()
    if required and not value:
        fail(f"{label} is required.")
    if len(value) > limit:
        fail(f"{label} must be {limit} characters or fewer.")
    if any(ord(ch) < 32 for ch in value) or "<" in value or ">" in value:
        fail(f"{label} cannot contain markup or control characters.")
    return value


def _textarea(value, label, limit):
    if not isinstance(value, str):
        fail(f"{label} must be text.")
    value = value.strip()
    if len(value) > limit:
        fail(f"{label} must be {limit} characters or fewer.")
    if "<" in value or ">" in value:
        fail(f"{label} cannot contain markup.")
    if any(ord(ch) < 32 and ch not in "\n\t" for ch in value):
        fail(f"{label} cannot contain control characters.")
    return value


def _boolean(value, label):
    if not isinstance(value, bool):
        fail(f"{label} must be yes or no.")
    return value


def _integer(value, label, minimum=None, maximum=None):
    if isinstance(value, bool) or not isinstance(value, int):
        fail(f"{label} must be a whole number.")
    if minimum is not None and value < minimum:
        fail(f"{label} must be at least {minimum}.")
    if maximum is not None and value > maximum:
        fail(f"{label} must be at most {maximum}.")
    return value


def _number(value, label):
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
    ):
        fail(f"{label} must be a finite number.")
    if not -MONEY_LIMIT <= value <= MONEY_LIMIT:
        fail(f"{label} is outside the allowed range.")
    return value


def _money(value, label):
    if value is None:
        return None
    return _integer(value, label, 0, MONEY_LIMIT)


def _email(value, label):
    value = _line(value, label, 254)
    if not value:
        return ""
    try:
        validate_email(value)
    except DjangoValidationError:
        fail(f"{label} is not a valid email address.")
    return value


def _website(value, label):
    value = _line(value, label, 253)
    if not value:
        return ""
    if re.search(r'[\s\\<>"\x00-\x1f\x7f]|%(?![0-9a-fA-F]{2})', value):
        fail(f"{label} must be a valid HTTP or HTTPS website address.")
    if not re.match(r"^https?://", value, re.IGNORECASE):
        value = "https://" + value
    try:
        URLValidator(schemes=["http", "https"])(value)
        url = urlsplit(value)
        if (
            not url.hostname
            or ("." not in url.hostname and ":" not in url.hostname)
            or "@" in url.netloc
            or "%" in url.netloc
            or url.netloc.endswith(":")
            or url.port == 0
        ):
            fail(f"{label} must be a valid HTTP or HTTPS website address.")
    except (DjangoValidationError, ValueError):
        fail(f"{label} must be a valid HTTP or HTTPS website address.")
    return value


def _exact_keys(value, keys, label):
    if not isinstance(value, dict):
        fail(f"{label} must be an object.")
    if set(value) != set(keys):
        unknown = sorted(set(value) - set(keys))
        missing = sorted(set(keys) - set(value))
        if unknown:
            fail(f"{label} has an unknown key: {unknown[0]}.")
        fail(f"{label} is missing: {missing[0]}.")
    return value


def _allowed_keys(value, keys, label):
    if not isinstance(value, dict):
        fail(f"{label} must be an object.")
    unknown = sorted(set(value) - set(keys))
    if unknown:
        fail(f"{label} has an unknown key: {unknown[0]}.")
    return value


def _minutes(value, label):
    if not isinstance(value, str) or not (
        TIME_PATTERN.fullmatch(value) or value == "24:00"
    ):
        fail(f"{label} must use HH:MM.")
    hours, minutes = value.split(":")
    return int(hours) * 60 + int(minutes)


def _business(value):
    _exact_keys(
        value,
        ["display_name", "legal_name", "email", "phone", "website", "address_lines"],
        "Business details",
    )
    lines = value["address_lines"]
    if not isinstance(lines, list) or len(lines) > 4:
        fail("Address lines must be a list of at most 4 lines.")
    clean_lines = [_line(item, "Address line", 120) for item in lines]
    if any(not line for line in clean_lines):
        fail("Address lines cannot be blank.")
    return {
        "display_name": _line(
            value["display_name"], "Display name", 120, required=True
        ),
        "legal_name": _line(value["legal_name"], "Legal name", 160),
        "email": _email(value["email"], "Business email"),
        "phone": _line(value["phone"], "Business phone", 40),
        "website": _website(value["website"], "Business website"),
        "address_lines": clean_lines,
    }


def _branding(value):
    _exact_keys(value, ["accent"], "Branding")
    accent = value["accent"]
    if not isinstance(accent, str) or accent not in ACCENTS:
        fail("Choose an accent from the available choices.")
    preset = ACCENTS[accent]
    if (
        _contrast(preset["light"], LIGHT_SURFACE) < 4.5
        or _contrast(preset["dark"], DARK_SURFACE) < 4.5
    ):
        fail("The selected accent does not have enough contrast.")
    return {"accent": accent}


def _locale(value):
    _exact_keys(value, ["timezone", "currency", "locale"], "Locale")
    zone = value["timezone"]
    if not isinstance(zone, str) or not 1 <= len(zone) <= 64:
        fail("Choose a valid timezone.")
    try:
        ZoneInfo(zone)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        fail(f"Timezone {zone!r} is not a valid IANA timezone.")
    if value["currency"] != "USD":
        fail("USD is the only supported currency.")
    if value["locale"] != "en-US":
        fail("en-US is the only supported locale.")
    return {"timezone": zone, "currency": "USD", "locale": "en-US"}


def _hours(value):
    _exact_keys(value, ["week", "holidays"], "Hours")
    week = value["week"]
    _exact_keys(week, WEEKDAYS, "Weekly hours")
    clean_week = {}
    for day in WEEKDAYS:
        intervals = week[day]
        if not isinstance(intervals, list) or len(intervals) > 2:
            fail(f"{WEEKDAY_LABELS[day]} must have zero to two intervals.")
        result = []
        previous_end = None
        for item in intervals:
            _exact_keys(item, ["start", "end"], f"{WEEKDAY_LABELS[day]} interval")
            if not isinstance(item["start"], str) or not TIME_PATTERN.fullmatch(
                item["start"]
            ):
                fail(f"{WEEKDAY_LABELS[day]} start must use HH:MM and cannot be 24:00.")
            if not isinstance(item["end"], str) or not (
                TIME_PATTERN.fullmatch(item["end"]) or item["end"] == "24:00"
            ):
                fail(f"{WEEKDAY_LABELS[day]} end must use HH:MM.")
            start = _minutes(item["start"], f"{WEEKDAY_LABELS[day]} start")
            end = _minutes(item["end"], f"{WEEKDAY_LABELS[day]} end")
            if end <= start:
                fail(
                    f"{WEEKDAY_LABELS[day]} intervals must end after they start. Overnight hours are not supported."
                )
            if previous_end is not None and start < previous_end:
                fail(
                    f"{WEEKDAY_LABELS[day]} intervals must be ordered and cannot overlap."
                )
            previous_end = end
            result.append({"start": item["start"], "end": item["end"]})
        clean_week[day] = result
    holidays = value["holidays"]
    if not isinstance(holidays, list) or len(holidays) > 120:
        fail("Holidays must be a list of at most 120 dates.")
    clean_holidays = []
    seen = set()
    for item in holidays:
        _exact_keys(item, ["date", "label"], "Holiday")
        day = item["date"]
        if not isinstance(day, str) or not DATE_PATTERN.fullmatch(day):
            fail("Holiday dates must use YYYY-MM-DD.")
        try:
            date.fromisoformat(day)
        except ValueError:
            fail(f"Holiday date {day!r} is not a valid date.")
        if day in seen:
            fail(f"Holiday date {day} is listed more than once.")
        seen.add(day)
        clean_holidays.append(
            {"date": day, "label": _line(item["label"], "Holiday label", 80)}
        )
    clean_holidays.sort(key=lambda item: item["date"])
    return {"week": clean_week, "holidays": clean_holidays}


def _defaults(value):
    _exact_keys(
        value,
        ["service", "pricing", "deposit_percent", "quote_validity_days", "terms"],
        "Defaults",
    )
    service = value["service"]
    _exact_keys(service, ["priority", "category", "follow_up_days"], "Service defaults")
    priority = service["priority"]
    if priority is not None and (
        not isinstance(priority, str) or priority not in SERVICE_PRIORITIES
    ):
        fail("Choose a service priority from the available choices.")
    category = service["category"]
    if category is not None and (
        not isinstance(category, str) or not KEY_PATTERN.fullmatch(category)
    ):
        fail("The default service category must be a category key.")
    follow_up = service["follow_up_days"]
    if follow_up is not None:
        follow_up = _integer(follow_up, "Follow-up days", 0, 365)
    pricing = value["pricing"]
    _exact_keys(
        pricing,
        ["labor_rate_cents", "after_hours_rate_cents", "service_call_fee_cents"],
        "Pricing defaults",
    )
    deposit = value["deposit_percent"]
    if deposit is not None:
        deposit = _integer(deposit, "Default deposit percentage", 1, 100)
    validity = value["quote_validity_days"]
    if validity is not None:
        validity = _integer(validity, "Default quote validity days", 1, 365)
    return {
        "service": {
            "priority": priority,
            "category": category,
            "follow_up_days": follow_up,
        },
        "pricing": {
            "labor_rate_cents": _money(pricing["labor_rate_cents"], "Labor rate"),
            "after_hours_rate_cents": _money(
                pricing["after_hours_rate_cents"], "After-hours rate"
            ),
            "service_call_fee_cents": _money(
                pricing["service_call_fee_cents"], "Service call fee"
            ),
        },
        "deposit_percent": deposit,
        "quote_validity_days": validity,
        "terms": _textarea(value["terms"], "Business terms", 10000),
    }


def _numbering(value):
    _exact_keys(value, NUMBERING_TYPES, "Numbering")
    seen = {}
    result = {}
    for kind in NUMBERING_TYPES:
        item = value[kind]
        _exact_keys(
            item, ["prefix", "min_width"], f"Numbering for {NUMBERING_LABELS[kind]}"
        )
        prefix = item["prefix"]
        if not isinstance(prefix, str) or not PREFIX_PATTERN.fullmatch(prefix):
            fail(
                "Number prefixes must be 2–8 uppercase letters or digits and include at least one letter."
            )
        if prefix in RESERVED_PREFIXES:
            fail(f"Prefix {prefix} is reserved.")
        if prefix.casefold() in seen:
            fail(f"Prefix {prefix} is used by more than one record type.")
        seen[prefix.casefold()] = kind
        width = _integer(
            item["min_width"], f"Number width for {NUMBERING_LABELS[kind]}", 6, 18
        )
        result[kind] = {"prefix": prefix, "min_width": width}
    return result


def _definition_key(value, label):
    if not isinstance(value, str) or not KEY_PATTERN.fullmatch(value):
        fail(
            f"{label} keys must be lowercase slugs using letters, digits, underscores or hyphens."
        )
    return value


def _scope(value, label):
    if not isinstance(value, str) or value not in SCOPES:
        fail(f"Choose a valid {label} scope.")
    return value


def _definitions(value, kind, label):
    if not isinstance(value, list) or len(value) > 200:
        fail(f"{label} must be a list of at most 200 definitions.")
    keys = set()
    labels = set()
    result = []
    for item in value:
        _exact_keys(item, ["key", "scope", "label", "archived"], label)
        key = _definition_key(item["key"], label)
        scope = _scope(item["scope"], label)
        name = _line(item["label"], f"{label} label", 80, required=True)
        archived = _boolean(item["archived"], f"{label} archived")
        identity = (scope, key)
        if identity in keys:
            fail(f"{label} key {key} is used more than once in {SCOPE_LABELS[scope]}.")
        if (scope, name.casefold()) in labels:
            fail(
                f"{label} label {name!r} is used more than once in {SCOPE_LABELS[scope]}."
            )
        keys.add(identity)
        labels.add((scope, name.casefold()))
        result.append({"key": key, "scope": scope, "label": name, "archived": archived})
    return result


def _field_constraints(kind, value, label):
    if not isinstance(value, dict):
        fail(f"{label} constraints must be an object.")
    result = {}
    if kind in ("short_text", "long_text"):
        _allowed_keys(value, ["max_length"], f"{label} constraints")
        if "max_length" in value:
            result["max_length"] = _integer(
                value["max_length"], f"{label} maximum length", 1, 2000
            )
    elif kind == "number":
        _allowed_keys(value, ["min", "max"], f"{label} constraints")
        for key, text in (("min", "minimum"), ("max", "maximum")):
            if key in value and value[key] is not None:
                result[key] = _number(value[key], f"{label} {text}")
        if "min" in result and "max" in result and result["min"] > result["max"]:
            fail(f"{label} minimum cannot be greater than its maximum.")
    elif kind == "single_choice":
        _allowed_keys(value, ["choices"], f"{label} constraints")
        choices = value.get("choices")
        if not isinstance(choices, list) or not 1 <= len(choices) <= 50:
            fail(f"{label} needs 1–50 choices.")
        cleaned = []
        seen = set()
        for choice in choices:
            text = _line(choice, f"{label} choice", 80, required=True)
            if text.casefold() in seen:
                fail(f"{label} choices must be unique.")
            seen.add(text.casefold())
            cleaned.append(text)
        result["choices"] = cleaned
    else:
        _allowed_keys(value, [], f"{label} constraints")
    return result


def _fields(value):
    if not isinstance(value, list) or len(value) > 200:
        fail("Typed fields must be a list of at most 200 definitions.")
    keys = set()
    labels = set()
    result = []
    for item in value:
        if not isinstance(item, dict):
            fail("Typed field must be an object.")
        allowed = [
            "key",
            "scope",
            "label",
            "type",
            "required",
            "archived",
            "constraints",
        ]
        required = ["key", "scope", "label", "type", "required", "archived"]
        _allowed_keys(item, allowed, "Typed field")
        missing = sorted(set(required) - set(item))
        if missing:
            fail(f"Typed field is missing: {missing[0]}.")
        key = _definition_key(item["key"], "Typed field")
        scope = _scope(item["scope"], "Typed field")
        name = _line(item["label"], "Field label", 80, required=True)
        kind = item["type"]
        if not isinstance(kind, str) or kind not in FIELD_TYPES:
            fail("Choose a valid field type.")
        required_flag = _boolean(item["required"], "Field required")
        archived = _boolean(item["archived"], "Field archived")
        constraints = _field_constraints(
            kind, item.get("constraints", {}), f"Field {name}"
        )
        identity = (scope, key)
        if identity in keys:
            fail(
                f"Typed field key {key} is used more than once in {SCOPE_LABELS[scope]}."
            )
        if (scope, name.casefold()) in labels:
            fail(
                f"Field label {name!r} is used more than once in {SCOPE_LABELS[scope]}."
            )
        keys.add(identity)
        labels.add((scope, name.casefold()))
        result.append(
            {
                "key": key,
                "scope": scope,
                "label": name,
                "type": kind,
                "required": required_flag,
                "archived": archived,
                "constraints": constraints,
            }
        )
    return result


def _preview_policy(value):
    _exact_keys(value, ["base_domain", "target_pattern"], "Preview policy")
    base = value["base_domain"]
    if not isinstance(base, str) or not 8 <= len(base) <= 253 or base != base.lower():
        fail("Preview base domain must be a lowercase reserved development domain.")
    labels = base.split(".")
    if any(not HOST_LABEL.fullmatch(label) for label in labels):
        fail("Preview base domain is not a valid hostname.")
    if not base.endswith((".example.org", ".example.test")):
        fail("Preview base domain must end with .example.org or .example.test.")
    pattern = value["target_pattern"]
    if (
        not isinstance(pattern, str)
        or not 1 <= len(pattern) <= 253
        or pattern != pattern.lower()
    ):
        fail("Preview target pattern must be a lowercase hostname pattern.")
    if "{slug}" not in pattern or not pattern.endswith("." + base):
        fail("Preview target pattern must contain {slug} and end with the base domain.")
    sample = pattern.replace("{slug}", "sample")
    sample_labels = sample.split(".")
    if any(not HOST_LABEL.fullmatch(label) for label in sample_labels):
        fail("Preview target pattern must be a valid hostname pattern.")
    return {"base_domain": base, "target_pattern": pattern}


def validate_document(document):
    """Validate and normalize a full settings document. Return a clean dict."""
    if not isinstance(document, dict):
        fail("Settings must be an object.")
    _exact_keys(document, TOP_KEYS, "Settings")
    if isinstance(document["schema"], bool) or document["schema"] != SCHEMA:
        fail("Unsupported settings schema.")
    result = {
        "schema": SCHEMA,
        "business": _business(document["business"]),
        "branding": _branding(document["branding"]),
        "locale": _locale(document["locale"]),
        "hours": _hours(document["hours"]),
        "defaults": _defaults(document["defaults"]),
        "numbering": _numbering(document["numbering"]),
        "categories": _definitions(document["categories"], "categories", "Category"),
        "tags": _definitions(document["tags"], "tags", "Tag"),
        "fields": _fields(document["fields"]),
        "preview_policy": _preview_policy(document["preview_policy"]),
    }
    category = result["defaults"]["service"]["category"]
    if category is not None:
        active = [
            item
            for item in result["categories"]
            if item["scope"] == "service_ticket"
            and item["key"] == category
            and not item["archived"]
        ]
        if not active:
            fail(
                "The default service category must match an active service ticket category."
            )
    return result


def seed_document():
    return validate_document(
        {
            "schema": SCHEMA,
            "business": {
                "display_name": "Jasper IT Solutions",
                "legal_name": "",
                "email": "",
                "phone": "",
                "website": "",
                "address_lines": [],
            },
            "branding": {"accent": "default"},
            "locale": {
                "timezone": "America/New_York",
                "currency": "USD",
                "locale": "en-US",
            },
            "hours": {
                "week": {day: [{"start": "00:00", "end": "24:00"}] for day in WEEKDAYS},
                "holidays": [],
            },
            "defaults": {
                "service": {"priority": None, "category": None, "follow_up_days": None},
                "pricing": {
                    "labor_rate_cents": None,
                    "after_hours_rate_cents": None,
                    "service_call_fee_cents": None,
                },
                "deposit_percent": None,
                "quote_validity_days": None,
                "terms": "",
            },
            "numbering": {
                kind: {"prefix": SEED_PREFIXES[kind], "min_width": 6}
                for kind in NUMBERING_TYPES
            },
            "categories": [],
            "tags": [],
            "fields": [],
            "preview_policy": copy.deepcopy(SEED_PREVIEW_POLICY),
        }
    )


def portable_export(document):
    clean = validate_document(document)
    result = {"format": EXPORT_FORMAT, "schema": SCHEMA}
    for section in PORTABLE_SECTIONS:
        result[section] = copy.deepcopy(clean[section])
    return result


def export_json(document):
    return canonical(portable_export(document))


def validate_export(data):
    """Validate a portable settings file. Return normalized portable sections."""
    if not isinstance(data, dict):
        fail("Import must be a JSON object.")
    expected = ["format", "schema"] + PORTABLE_SECTIONS
    if set(data) != set(expected):
        unknown = sorted(set(data) - set(expected))
        missing = sorted(set(expected) - set(data))
        if unknown:
            fail(f"Import has an unknown key: {unknown[0]}.")
        if missing:
            fail(f"Import is missing: {missing[0]}.")
    if data.get("format") != EXPORT_FORMAT:
        fail("This is not a Jasper One business settings file.")
    if isinstance(data.get("schema"), bool) or data.get("schema") != SCHEMA:
        fail("Unsupported settings file schema.")
    candidate = {"schema": SCHEMA}
    for section in PORTABLE_SECTIONS:
        candidate[section] = data[section]
    candidate["preview_policy"] = copy.deepcopy(SEED_PREVIEW_POLICY)
    clean = validate_document(candidate)
    result = {"format": EXPORT_FORMAT, "schema": SCHEMA}
    for section in PORTABLE_SECTIONS:
        result[section] = copy.deepcopy(clean[section])
    return result


def numbering_example(item):
    prefix = item["prefix"]
    width = item["min_width"]
    return prefix + "-" + "1".zfill(width)


def numbering_examples(document):
    return {
        kind: numbering_example(document["numbering"][kind]) for kind in NUMBERING_TYPES
    }
