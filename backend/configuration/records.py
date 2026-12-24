"""Managed categories, tags and typed field values on business records.

Definitions live in the versioned settings document. Record rows keep stable
definition identity plus key, label, type and definition-version snapshots.
Archived definitions never delete stored values.
"""

import math
from datetime import date

from . import schema as S
from .models import (
    CategoryDefinition,
    FieldDefinition,
    RecordClassification,
    TagDefinition,
    TypedFieldValue,
)
from .services import current

FIELD_KINDS = ("short_text", "long_text", "number", "date", "yes_no", "single_choice")


def current_document():
    revision = current()
    return revision.document, revision.version


def definitions(scope):
    if not isinstance(scope, str) or scope not in S.SCOPES:
        raise ValueError("Unknown record scope.")
    document, version = current_document()
    return (
        {
            "categories": [
                dict(item)
                for item in document.get("categories", [])
                if item["scope"] == scope
            ],
            "tags": [
                dict(item)
                for item in document.get("tags", [])
                if item["scope"] == scope
            ],
            "fields": [
                dict(item)
                for item in document.get("fields", [])
                if item["scope"] == scope
            ],
        },
        version,
    )


def _active(items, kind):
    return {item["key"]: item for item in items if not item["archived"]}


def _check_keys(values, label, active, all_items, limit=50):
    if values is None:
        return []
    if not isinstance(values, list) or len(values) > limit:
        raise ValueError(f"Choose up to {limit} {label}s.")
    result = []
    seen = set()
    for key in values:
        if not isinstance(key, str) or not key:
            raise ValueError(f"Choose a valid {label}.")
        if key in seen:
            raise ValueError(f"{label.title()} {key!r} is listed more than once.")
        seen.add(key)
        if key in active:
            result.append(key)
            continue
        if key in all_items and all_items[key]["archived"]:
            raise ValueError(
                f"{label.title()} {all_items[key]['label']!r} is archived. Restore it first."
            )
        raise ValueError(f"Choose a {label} from the available choices.")
    return result


def _text_value(value, label, limit, required=False):
    if not isinstance(value, str):
        raise ValueError(f"{label} must be text.")  # noqa: TRY004
    value = value.strip() if limit <= 200 else value.strip("\n")
    if required and not value:
        raise ValueError(f"{label} is required.")
    if len(value) > limit:
        raise ValueError(f"{label} must be {limit} characters or fewer.")
    if any(ord(ch) < 32 and ch not in "\n\t" for ch in value):
        raise ValueError(f"{label} cannot contain control characters.")
    if "\n" in value and limit <= 200:
        raise ValueError(f"{label} must be a single line.")
    return value


def field_value(field, value):
    kind = field["type"]
    label = field["label"]
    constraints = field.get("constraints") or {}
    if value is None:
        return None
    if kind in ("short_text", "long_text"):
        limit = constraints.get("max_length", 2000 if kind == "long_text" else 200)
        return _text_value(value, label, limit)
    if kind == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{label} must be a number.")
        if not math.isfinite(value):
            raise ValueError(f"{label} must be a finite number.")
        if "min" in constraints and value < constraints["min"]:
            raise ValueError(f"{label} must be at least {constraints['min']}.")
        if "max" in constraints and value > constraints["max"]:
            raise ValueError(f"{label} must be at most {constraints['max']}.")
        return value
    if kind == "date":
        if not isinstance(value, str) or not S.DATE_PATTERN.fullmatch(value):
            raise ValueError(f"{label} must be a date in YYYY-MM-DD form.")
        try:
            date.fromisoformat(value)
        except ValueError:
            raise ValueError(f"{label} is not a valid date.") from None
        return value
    if kind == "yes_no":
        if not isinstance(value, bool):
            raise ValueError(f"{label} must be yes or no.")
        return value
    if kind == "single_choice":
        choices = constraints.get("choices") or []
        if not isinstance(value, str) or value not in choices:
            raise ValueError(f"Choose a valid option for {label}.")
        return value
    raise ValueError(f"{label} uses an unsupported field type.")


def _empty(value):
    return value is None or (isinstance(value, str) and not value.strip())


def validate(scope, payload, creating=False):
    """Validate assignments for one record. Return normalized values or raise ValueError."""
    definitions_for_scope, version = definitions(scope)
    if payload is None:
        payload = {}
    if not isinstance(payload, dict):
        raise ValueError("Choose valid classifications and fields.")  # noqa: TRY004
    unknown = set(payload) - {"categories", "tags", "fields"}
    if unknown:
        raise ValueError("Choose valid classifications and fields.")
    categories = _active(definitions_for_scope["categories"], "category")
    all_categories = {item["key"]: item for item in definitions_for_scope["categories"]}
    tags = _active(definitions_for_scope["tags"], "tag")
    all_tags = {item["key"]: item for item in definitions_for_scope["tags"]}
    active_fields = _active(definitions_for_scope["fields"], "field")
    all_fields = {item["key"]: item for item in definitions_for_scope["fields"]}
    clean = {
        "categories": _check_keys(
            payload.get("categories"), "category", categories, all_categories
        ),
        "tags": _check_keys(payload.get("tags"), "tag", tags, all_tags),
        "fields": {},
    }
    raw_fields = payload.get("fields", {})
    if raw_fields is None:
        raw_fields = {}
    if not isinstance(raw_fields, dict) or len(raw_fields) > 200:
        raise ValueError("Choose valid typed field values.")
    for key, value in raw_fields.items():
        if not isinstance(key, str) or key not in all_fields:
            raise ValueError("Choose a typed field from the available choices.")
        field = all_fields[key]
        if field["archived"]:
            raise ValueError(f"Field {field['label']!r} is archived. Restore it first.")
        clean_value = field_value(field, value)
        if clean_value is not None:
            clean["fields"][key] = clean_value
    if creating:
        missing = [
            item["label"]
            for key, item in active_fields.items()
            if item.get("required") and _empty(clean["fields"].get(key))
        ]
        if missing:
            raise ValueError("Required field: " + ", ".join(missing) + ".")
    clean["_version"] = version
    return clean


def _snapshot_definitions(scope):
    document, version = current_document()
    return document, version


def _save_classifications(scope, record_id, kind, submitted, definitions_for_scope):
    model = CategoryDefinition if kind == "category" else TagDefinition
    collection = "categories" if kind == "category" else "tags"
    all_items = {item["key"]: item for item in definitions_for_scope[collection]}
    existing = {
        row.key: row
        for row in RecordClassification.objects.filter(
            record_type=scope, record_id=record_id, kind=kind
        )
    }
    for key, row in list(existing.items()):
        item = all_items.get(key)
        if item is not None and not item["archived"] and key not in submitted:
            row.delete()
    for key in submitted:
        item = all_items.get(key)
        if item is None or item["archived"]:
            continue
        definition, _ = model.objects.get_or_create(scope=scope, key=key)
        RecordClassification.objects.update_or_create(
            record_type=scope,
            record_id=record_id,
            kind=kind,
            key=key,
            defaults={
                "definition_id": definition.id,
                "label": item["label"],
            },
        )


def save_values(scope, record_id, clean, actor=None, reason=""):
    """Write validated assignment rows. Caller holds the transaction and writer lock."""
    definitions_for_scope, version = definitions(scope)
    _save_classifications(
        scope, record_id, "category", clean["categories"], definitions_for_scope
    )
    _save_classifications(scope, record_id, "tag", clean["tags"], definitions_for_scope)
    all_fields = {item["key"]: item for item in definitions_for_scope["fields"]}
    existing = {
        row.field_key: row
        for row in TypedFieldValue.objects.filter(
            record_type=scope, record_id=record_id
        )
    }
    for key, row in list(existing.items()):
        field = all_fields.get(key)
        if field is not None and not field["archived"] and key not in clean["fields"]:
            row.delete()
    for key, value in clean["fields"].items():
        field = all_fields.get(key)
        if field is None or field["archived"]:
            continue
        definition = FieldDefinition.objects.filter(scope=scope, key=key).first()
        if definition is None:
            definition = FieldDefinition.objects.create(
                scope=scope, key=key, type=field["type"]
            )
        if definition.type != field["type"]:
            raise ValueError(
                f"Field {field['label']!r} changed type with stored values."
            )
        TypedFieldValue.objects.update_or_create(
            record_type=scope,
            record_id=record_id,
            field_key=key,
            defaults={
                "field_id": definition.id,
                "scope": scope,
                "field_type": field["type"],
                "definition_version": version,
                "value": value,
                "label": field["label"],
            },
        )


def read_values(scope, record_id, version=None):
    definitions_for_scope, _settings_version = definitions(scope)
    classifications = {
        (row.kind, row.key): row
        for row in RecordClassification.objects.filter(
            record_type=scope, record_id=record_id
        )
    }
    stored_fields = {
        row.field_key: row
        for row in TypedFieldValue.objects.filter(
            record_type=scope, record_id=record_id
        )
    }
    _document, definition_version = _snapshot_definitions(scope)
    categories = []
    for item in definitions_for_scope["categories"]:
        row = classifications.get(("category", item["key"]))
        categories.append(
            {
                "key": item["key"],
                "label": row.label if row and row.label else item["label"],
                "archived": item["archived"],
                "selected": row is not None,
            }
        )
    tags = []
    for item in definitions_for_scope["tags"]:
        row = classifications.get(("tag", item["key"]))
        tags.append(
            {
                "key": item["key"],
                "label": row.label if row and row.label else item["label"],
                "archived": item["archived"],
                "selected": row is not None,
            }
        )
    fields = []
    seen_fields = set()
    for item in definitions_for_scope["fields"]:
        row = stored_fields.get(item["key"])
        seen_fields.add(item["key"])
        fields.append(
            {
                "key": item["key"],
                "label": row.label if row and row.label else item["label"],
                "type": row.field_type if row and row.field_type else item["type"],
                "required": item["required"],
                "constraints": item.get("constraints") or {},
                "archived": item["archived"],
                "value": row.value if row else None,
                "stored_label": row.label if row else None,
                "stored_version": row.definition_version if row else None,
            }
        )
    for key, row in sorted(stored_fields.items()):
        if key in seen_fields:
            continue
        fields.append(
            {
                "key": key,
                "label": row.label,
                "type": row.field_type,
                "required": False,
                "constraints": {},
                "archived": True,
                "value": row.value,
                "stored_label": row.label,
                "stored_version": row.definition_version,
            }
        )
    missing_required = [
        item["label"]
        for item in fields
        if not item["archived"] and item["required"] and _empty(item["value"])
    ]
    return {
        "scope": scope,
        "id": str(record_id),
        "version": version,
        "settings_version": definition_version,
        "categories": categories,
        "tags": tags,
        "fields": fields,
        "values": {
            "categories": [item["key"] for item in categories if item["selected"]],
            "tags": [item["key"] for item in tags if item["selected"]],
            "fields": {
                item["key"]: item["value"]
                for item in fields
                if item["value"] is not None and not item["archived"]
            },
        },
        "missing_required": missing_required,
        "can_edit": True,
    }


def payload_from(clean):
    return {
        "categories": clean["categories"],
        "tags": clean["tags"],
        "fields": clean["fields"],
    }
