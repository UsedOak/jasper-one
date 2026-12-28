"""Stage 8.4 credential vault API. Encrypted customer credentials, masked reads and audited reveal."""

import json
import re
from datetime import date, timedelta
from uuid import UUID

from configuration import calendar as business_calendar
from core.accounts import locked
from core.models import Attempt
from customers.models import Customer, Location
from django.contrib.auth.hashers import check_password
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404 as get
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from equipment.models import Asset
from foundation.ledger import record_history
from foundation.policy import VaultAccess, can_use_vault, expect_version, require_new_business
from projects.models import Project, Website
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import JSONParser
from rest_framework.response import Response

from . import crypto
from .models import CATEGORIES, FIELD_KINDS, Entry, Event

GRANT_SECONDS = 30 * 60
MAX_ENTRIES = 500
MAX_FIELDS = 20
MAX_TITLE = 120
MAX_LABEL = 60
MAX_VALUE = 2000
MAX_PAYLOAD = 32768
DATE_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
KIND_LABELS = {
    "username": "Username",
    "password": "Password",
    "secret": "Secret",
    "url": "Link",
    "note": "Note",
    "billing": "Masked billing reference",
}
ACTIONS = (
    "unlock",
    "lock",
    "list",
    "draft",
    "reveal",
    "create",
    "edit",
    "archive",
    "restore",
)


def _check(condition, message):
    if not condition:
        raise ValidationError(message)


def _keys(data, allowed):
    _check(set(data) <= set(allowed), "Unexpected credential request fields.")


def _uid(value, message="Choose a valid record."):
    try:
        return UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        raise ValidationError(message) from None


def _text(value, limit, label):
    _check(
        isinstance(value, str)
        and 0 < len(value.strip()) <= limit
        and "\x00" not in value,
        f"Check the {label} (maximum {limit} characters).",
    )
    return value.strip()


def _expiry(value):
    if value in (None, ""):
        return None
    _check(
        isinstance(value, str) and bool(DATE_RE.fullmatch(value)),
        "Use a date in YYYY-MM-DD form.",
    )
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ValidationError("Use a valid calendar date.") from None


def _fields(raw):
    _check(
        isinstance(raw, list) and 1 <= len(raw) <= MAX_FIELDS,
        f"Add between 1 and {MAX_FIELDS} fields.",
    )
    fields = []
    for item in raw:
        _check(
            isinstance(item, dict) and set(item) == {"label", "kind", "value"},
            "Each field needs a label, kind and value.",
        )
        label = _text(item.get("label"), MAX_LABEL, "field label")
        kind = item.get("kind")
        _check(kind in FIELD_KINDS, "Choose a valid field type.")
        value = item.get("value")
        _check(
            isinstance(value, str)
            and 0 < len(value) <= MAX_VALUE
            and "\x00" not in value
            and bool(value.strip()),
            f"Check the field value (maximum {MAX_VALUE} characters).",
        )
        if kind == "note":
            controls = any(ord(char) < 32 and char not in "\n\t" for char in value)
        else:
            controls = any(ord(char) < 32 for char in value)
        _check(not controls, "Remove control characters from field values.")
        if kind == "billing":
            digits = re.findall(r"[0-9]", value)
            masked = (
                any(mark in value for mark in "•*#") or "ending" in value.casefold()
            )
            _check(
                len(digits) <= 4 and masked,
                "Billing references must be masked. Keep only the last up to four digits with a mask or the word ending.",
            )
        fields.append({"label": label, "kind": kind, "value": value})
    return fields


def _payload(data):
    title = _text(data.get("title"), MAX_TITLE, "title")
    category = data.get("category")
    _check(category in CATEGORIES, "Choose a valid category.")
    fields = _fields(data.get("fields"))
    expiry = _expiry(data.get("expiry"))
    payload = {"title": title, "category": category, "fields": fields}
    try:
        encoded = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    except (TypeError, ValueError):
        raise ValidationError("Credential fields could not be encoded.") from None
    _check(len(encoded.encode()) <= MAX_PAYLOAD, "The credential fields are too large.")
    return payload, expiry


def _masked(field):
    return field["value"] if field["kind"] == "billing" else "••••••••"


def _expiry_label(entry, today):
    if entry.expiry is None:
        return "none", None, "No expiry"
    days = (entry.expiry - today).days
    if days < 0:
        return "expired", days, "Expired"
    if days == 0:
        return "today", 0, "Expires today"
    return "upcoming", days, f"Expires in {days} days"


def _describe(entry, payload, today):
    status, days, label = _expiry_label(entry, today)
    return {
        "id": str(entry.pk),
        "version": entry.version,
        "archived": entry.archived,
        "created": entry.created,
        "updated": entry.updated,
        "customer": {
            "id": str(entry.customer_id),
            "name": entry.customer.name,
            "number": entry.customer.number,
            "status": entry.customer.status,
            "kind": entry.customer.kind,
            "legal_name": entry.customer.legal_name,
            "email": entry.customer.email,
            "phone": entry.customer.phone,
        },
        "location": (
            {"id": str(entry.location_id), "name": entry.location.name}
            if entry.location_id
            else None
        ),
        "website": ({"id":str(entry.website_id), "name":entry.website.name}
                    if entry.website_id and entry.website.customer_id == entry.customer_id else None),
        "project": (
            {
                "id": str(entry.project_id),
                "name": entry.project.name,
                "code": entry.project.code,
                "status": entry.project.status,
            }
            if entry.project_id
            else None
        ),
        "asset": (
            {
                "id": str(entry.asset_id),
                "code": entry.asset.code,
                "name": entry.asset.name,
            }
            if entry.asset_id
            else None
        ),
        "title": payload["title"],
        "category": payload["category"],
        "expiry": entry.expiry.isoformat() if entry.expiry else None,
        "expiryStatus": status,
        "daysRemaining": days,
        "expiryLabel": label,
        "fieldCount": len(payload["fields"]),
        "fields": [
            {
                "index": index,
                "label": field["label"],
                "kind": field["kind"],
                "kindLabel": KIND_LABELS[field["kind"]],
                "masked": _masked(field),
                "revealable": field["kind"] != "billing",
            }
            for index, field in enumerate(payload["fields"])
        ],
    }


def _grant(request, now):
    grant = request.session.get("credentials")
    return bool(
        isinstance(grant, list)
        and len(grant) == 3 and grant[2] == GRANT_SECONDS
        and grant[0] == str(request.user.pk)
        and isinstance(grant[1], (int, float))
        and 0 <= now.timestamp() - grant[1] < GRANT_SECONDS
    )


def _remaining(request, now):
    grant = request.session.get("credentials")
    if (
        isinstance(grant, list)
        and len(grant) == 3 and grant[2] == GRANT_SECONDS
        and isinstance(grant[1], (int, float))
    ):
        return max(0, int(GRANT_SECONDS - (now.timestamp() - grant[1])))
    return 0


def _log(actor, action, entry=None, customer=None, **changes):
    record_history(
        Event,
        actor=actor,
        entry=entry,
        customer=customer,
        action=action,
        changes=changes,
    )


def _decrypt(actor, entry):
    try:
        return crypto.unseal(entry), None
    except crypto.VaultKeyUnavailable:
        _log(actor, "Vault verification failed", entry=entry, customer=entry.customer)
        return None, Response(
            {
                "detail": "The credential vault key is unavailable. Restore the vault key before continuing."
            },
            status=503,
        )
    except crypto.VaultIntegrityError:
        _log(actor, "Vault verification failed", entry=entry, customer=entry.customer)
        return None, Response(
            {
                "detail": "Cannot verify the credential vault record or key. Check storage and backup integrity."
            },
            status=422,
        )


def _seal(actor, entry, payload):
    try:
        return (
            crypto.seal(entry.pk, entry.version, entry.key_version, payload),
            None,
        )
    except crypto.VaultKeyUnavailable:
        _log(
            actor,
            "Vault verification failed",
            entry=None if entry._state.adding else entry,
            customer=entry.customer,
        )
        return None, Response(
            {
                "detail": "The credential vault key is unavailable. Restore the vault key before continuing."
            },
            status=503,
        )
    except ValueError as error:
        raise ValidationError(str(error)) from None


def _lock_customer(data):
    key = _uid(data.get("customer"), "Choose a customer.")
    return get(Customer.objects.select_for_update(), pk=key)


def _links(customer, data):
    def one(key, model, label):
        value = data.get(key)
        if value in (None, ""):
            return None
        row = get(model, pk=_uid(value, f"Choose a valid {label}."))
        _check(row.customer_id == customer.pk, f"Choose a {label} for this customer.")
        return row

    return (
        one("location", Location, "site"),
        one("project", Project, "project"),
        one("website", Website, "website"),
        one("asset", Asset, "equipment"),
    )


@sensitive_variables()
def transfer(entries, target, actor):
    """Move locked records inside the customer merge transaction, including archives."""
    for entry in entries:
        payload, error = _decrypt(actor, entry)
        if error:
            raise ValidationError(error.data["detail"])
        entry.customer = target
        entry.actor = actor
        entry.version += 1
        entry.sealed, error = _seal(actor, entry, payload)
        if error:
            raise ValidationError(error.data["detail"])
        entry.save(update_fields=["customer", "actor", "version", "sealed", "updated"])
        _log(
            actor,
            "Credential transferred",
            entry=entry,
            customer=target,
            version=entry.version,
        )


def _locked_entry(data):
    key = _uid(data.get("id"), "Choose a credential.")
    return get(
        Entry.objects.select_for_update(of=("self",)).select_related(
            "customer", "location", "project", "website", "asset"
        ),
        pk=key,
    )


def _visible_entry(data):
    key = _uid(data.get("id"), "Choose a credential.")
    return get(
        Entry.objects.select_related("customer", "location", "project", "website", "asset"),
        pk=key,
    )


@sensitive_post_parameters()
@sensitive_variables()
@api_view(["POST"])
@permission_classes([VaultAccess])
@parser_classes([JSONParser])
@transaction.atomic
def credentials_endpoint(request):
    data = request.data
    if not isinstance(data, dict):
        raise ValidationError("Expected an object.")
    actor = locked(request).user
    if not can_use_vault(actor):
        raise PermissionDenied()
    action = data.get("action")
    _check(action in ACTIONS, "Unknown vault action.")
    now = timezone.now()

    if action == "unlock":
        _keys(data, ("action", "password"))
        bucket = salted_hmac(
            "credentials.vault", str(actor.pk), algorithm="sha256"
        ).hexdigest()
        counter, _ = Attempt.objects.select_for_update().get_or_create(
            bucket=bucket, defaults={"start": now}
        )
        if counter.start <= now - timedelta(minutes=10):
            counter.start, counter.failures = now, 0
        if counter.failures >= 5:
            return Response({"detail": "Try again in ten minutes."}, status=429)
        password = data.get("password")
        if (
            not isinstance(password, str)
            or not 0 < len(password) <= 1024
            or not check_password(password, actor.password)
        ):
            counter.failures += 1
            counter.save()
            _log(actor, "Vault unlock denied")
            return Response({"detail": "Password verification failed."}, status=403)
        counter.delete()
        request.session["credentials"] = [str(actor.pk), now.timestamp(), GRANT_SECONDS]
        _log(actor, "Vault unlocked")
        return Response({"seconds": GRANT_SECONDS})

    if action == "lock":
        _keys(data, ("action",))
        request.session.pop("credentials", None)
        _log(actor, "Vault locked")
        return Response({})

    if not _grant(request, now):
        _log(actor, "Vault access denied")
        return Response({"detail": "Verify your password again."}, status=403)

    if action == "list":
        _keys(data, ("action", "after", "website"))
        rows = Entry.objects.select_related("customer", "location", "project", "website", "asset")
        if "website" in data:
            key = _uid(data["website"], "Choose a website.")
            rows = rows.filter(website_id=key, customer_id=get(Website.objects.only("customer_id"), pk=key).customer_id)
        if "after" in data:
            cursor = get(rows.select_related(None).only("created"), pk=_uid(data["after"]))
            rows = rows.filter(
                Q(created__lt=cursor.created)
                | Q(created=cursor.created, pk__lt=cursor.pk)
            )
        entries = list(rows.order_by("-created", "-pk")[: MAX_ENTRIES + 1])
        more = len(entries) > MAX_ENTRIES
        if more:
            entries.pop()
        today = business_calendar.today()
        items = []
        for entry in entries:
            payload, error = _decrypt(actor, entry)
            if error:
                return error
            items.append(_describe(entry, payload, today))
        return Response(
            {
                "items": items,
                "seconds": _remaining(request, now),
                "limit": MAX_ENTRIES,
                "next": str(entries[-1].pk) if more else None,
                "today": today.isoformat(),
                "categories": list(CATEGORIES),
                "kinds": [
                    {"key": kind, "label": KIND_LABELS[kind]} for kind in FIELD_KINDS
                ],
            }
        )

    if action == "draft":
        _keys(data, ("action", "id"))
        entry = _visible_entry(data)
        payload, error = _decrypt(actor, entry)
        if error:
            return error
        result = _describe(entry, payload, business_calendar.today())
        result["fields"] = [
            {
                "index": index,
                "label": field["label"],
                "kind": field["kind"],
                "value": field["value"],
            }
            for index, field in enumerate(payload["fields"])
        ]
        _log(
            actor,
            "Credential edit opened",
            entry=entry,
            customer=entry.customer,
            version=entry.version,
        )
        return Response(result)

    if action == "reveal":
        _keys(data, ("action", "id", "index", "mode"))
        entry = _visible_entry(data)
        payload, error = _decrypt(actor, entry)
        if error:
            return error
        index = data.get("index")
        _check(
            type(index) is int and 0 <= index < len(payload["fields"]),
            "Choose a field.",
        )
        mode = data.get("mode")
        _check(mode in ("view", "copy"), "Choose a reveal action.")
        field = payload["fields"][index]
        _log(
            actor,
            "Field revealed" if mode == "view" else "Field copied",
            entry=entry,
            customer=entry.customer,
            version=entry.version,
            mode=mode,
            kind=field["kind"],
        )
        return Response(
            {
                "index": index,
                "kind": field["kind"],
                "label": field["label"],
                "value": field["value"],
                "masked": _masked(field),
                "revealable": field["kind"] != "billing",
            }
        )

    if action == "create":
        _keys(
            data,
            (
                "action",
                "customer",
                "location",
                "project",
                "website",
                "asset",
                "title",
                "category",
                "fields",
                "expiry",
            ),
        )
        customer = _lock_customer(data)
        require_new_business(customer)
        location, project, website, asset = _links(customer, data)
        payload, expiry = _payload(data)
        entry = Entry(
            customer=customer,
            location=location,
            project=project,
            website=website,
            asset=asset,
            expiry=expiry,
            archived=False,
            actor=actor,
            version=1,
            key_version=crypto.KEY_VERSION,
        )
        sealed, error = _seal(actor, entry, payload)
        if error:
            return error
        entry.sealed = sealed
        entry.save()
        _log(
            actor,
            "Credential created",
            entry=entry,
            customer=customer,
            version=1,
            fields=len(payload["fields"]),
        )
        return Response(
            _describe(entry, payload, business_calendar.today()), status=201
        )

    if action == "edit":
        _keys(
            data,
            (
                "action",
                "id",
                "version",
                "customer",
                "location",
                "project",
                "website",
                "asset",
                "title",
                "category",
                "fields",
                "expiry",
            ),
        )
        # Match the customer-before-entry lock order used by merge.
        customer = _lock_customer(data)
        entry = _locked_entry(data)
        expect_version(
            entry.version,
            data.get("version"),
            "Credential changed. Reload before saving.",
        )
        require_new_business(customer)
        _check(not entry.archived, "Restore this credential before editing.")
        _, error = _decrypt(actor, entry)
        if error:
            return error
        location, project, website, asset = _links(customer, data)
        payload, expiry = _payload(data)
        previous_expiry = entry.expiry
        entry.customer = customer
        entry.location = location
        if "website" not in data and entry.website_id:
            _check(entry.website.customer_id == customer.pk, "Review the linked website before moving.")
            website = entry.website
        entry.website = website
        entry.project = project
        entry.asset = asset
        entry.expiry = expiry
        entry.actor = actor
        entry.version += 1
        sealed, error = _seal(actor, entry, payload)
        if error:
            return error
        entry.sealed = sealed
        entry.save(
            update_fields=[
                "customer",
                "location",
                "project",
                "website",
                "asset",
                "expiry",
                "actor",
                "version",
                "sealed",
                "updated",
            ]
        )
        _log(
            actor,
            "Credential updated",
            entry=entry,
            customer=customer,
            version=entry.version,
            fields=len(payload["fields"]),
        )
        if previous_expiry != expiry:
            from notifications.center import resolve_credential_notifications

            resolve_credential_notifications(entry.pk, "deadline_changed", actor)
        return Response(_describe(entry, payload, business_calendar.today()))

    if action in ("archive", "restore"):
        _keys(data, ("action", "id", "version"))
        entry = _locked_entry(data)
        expect_version(
            entry.version,
            data.get("version"),
            "Credential changed. Reload before saving.",
        )
        payload, error = _decrypt(actor, entry)
        if error:
            return error
        if action == "archive":
            _check(not entry.archived, "This credential is already archived.")
            entry.archived = True
        else:
            _check(entry.archived, "This credential is not archived.")
            require_new_business(entry.customer)
            entry.archived = False
        entry.actor = actor
        entry.version += 1
        sealed, error = _seal(actor, entry, payload)
        if error:
            return error
        entry.sealed = sealed
        entry.save(update_fields=["archived", "actor", "version", "sealed", "updated"])
        _log(
            actor,
            "Credential archived" if action == "archive" else "Credential restored",
            entry=entry,
            customer=entry.customer,
            version=entry.version,
            fields=len(payload["fields"]),
        )
        if action == "archive":
            from notifications.center import resolve_credential_notifications

            resolve_credential_notifications(entry.pk, "source_closed", actor)
        return Response(_describe(entry, payload, business_calendar.today()))

    raise ValidationError("Unknown vault action.")


@api_view(["GET"])
@permission_classes([VaultAccess])
def credentials_options(request):
    key = request.query_params.get("customer", "")
    customer = get(Customer, pk=_uid(key, "Choose a customer."))
    return Response(
        {
            "customer": {
                "id": str(customer.pk),
                "name": customer.name,
                "number": customer.number,
                "status": customer.status,
            },
            "locations": [
                {"id": str(row.pk), "name": row.name}
                for row in Location.objects.filter(
                    customer=customer, archived=False
                ).order_by("name")
            ],
            "websites": [
                {"id":str(row.pk),"name":row.name,"code":row.domain}
                for row in Website.objects.filter(customer=customer).order_by("name","pk")
            ],
            "projects": [
                {
                    "id": str(row.pk),
                    "name": row.name,
                    "code": row.code,
                    "status": row.status,
                }
                for row in Project.objects.filter(
                    customer=customer, archived=False
                ).order_by("name")
            ],
            "assets": [
                {"id": str(row.pk), "code": row.code, "name": row.name}
                for row in Asset.objects.filter(
                    customer=customer, retired__isnull=True
                ).order_by("name")
            ],
        }
    )
