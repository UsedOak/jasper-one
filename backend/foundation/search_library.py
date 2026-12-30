"""Personal saved searches, recent items and bookmarks. No shared business data."""

from datetime import datetime
from uuid import UUID, uuid4

from core.models import Account
from customers.models import Customer
from django.db import transaction
from django.utils import timezone
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.parsers import JSONParser
from rest_framework.response import Response

from .policy import BusinessAccess, Conflict
from .search import FILTER_STATES, customer_survivor, providers, resolve

SAVED_LIMIT = 20
RECENT_LIMIT = 12
BOOKMARK_LIMIT = 50
RECENT_STALE = "This record is no longer available or is outside your access."


def _check(ok, message):
    if not ok:
        raise ValidationError({"detail": message})


def _clean_text(value, limit, message):
    _check(
        isinstance(value, str) and len(value) <= limit and "\0" not in value, message
    )
    try:
        value.encode("utf-8")
    except UnicodeError:
        raise ValidationError({"detail": message}) from None
    return value


def _name(value):
    _check(isinstance(value, str), "Enter a saved search name up to 80 characters.")
    value = value.strip()
    _check(
        0 < len(value) <= 80
        and not any(ord(ch) < 32 or ord(ch) == 127 for ch in value),
        "Enter a saved search name up to 80 characters.",
    )
    return value


def _query(value):
    if value is None:
        return ""
    return _clean_text(value, 512, "Check the saved search text.")


def _category(value):
    if value in (None, ""):
        return ""
    _check(isinstance(value, str) and value in providers, "Choose a valid record type.")
    return value


def _state(value):
    if value is None:
        return ""
    _check(
        isinstance(value, str) and value in FILTER_STATES,
        "Choose a valid record state.",
    )
    return value


def _customer(value):
    if value in (None, ""):
        return ""
    _check(isinstance(value, str), "Choose a valid customer.")
    canonical = customer_survivor(value.strip())
    _check(
        bool(canonical) and Customer.objects.filter(pk=canonical).exists(),
        "Choose a valid customer.",
    )
    return canonical


def _uuid(value, message):
    try:
        return str(UUID(str(value)))
    except (TypeError, ValueError, AttributeError):
        raise ValidationError({"detail": message}) from None


def _record_target(data):
    category = _category(data.get("category"))
    _check(bool(category), "Choose a valid record type.")
    return category, _uuid(data.get("id"), "Choose a valid record.")


def _customer_row(value):
    customer = (
        Customer.objects.filter(pk=value)
        .only(
            "id",
            "name",
            "serial",
            "reference",
            "status",
            "kind",
            "legal_name",
            "email",
            "phone",
        )
        .first()
    )
    if not customer:
        return None
    return {
        "id": str(customer.pk),
        "name": customer.name,
        "number": customer.number,
        "status": customer.status,
        "kind": customer.kind,
        "legal_name": customer.legal_name,
        "email": customer.email,
        "phone": customer.phone,
    }


def _saved_entry(entry):
    if not isinstance(entry, dict):
        return None
    try:
        key = _uuid(entry.get("id"), "")
        name = _name(entry.get("name"))
        q = _query(entry.get("q", ""))
        category = _category(entry.get("category", ""))
        state = _state(entry.get("state", ""))
        customer = entry.get("customer", "")
        if customer not in (None, ""):
            customer = _uuid(customer, "")
        else:
            customer = ""
        created = entry.get("created")
        _check(isinstance(created, str) and 0 < len(created) <= 64, "")
        datetime.fromisoformat(created)
    except (ValidationError, ValueError):
        return None
    return {
        "id": key,
        "name": name,
        "q": q,
        "category": category,
        "state": state,
        "customer": customer,
        "created": created,
    }


def _snapshot(entry, stamp):
    if not isinstance(entry, dict):
        return None
    try:
        category = _category(entry.get("category", ""))
        _check(bool(category), "")
        key = _uuid(entry.get("id"), "")
        name = _clean_text(entry.get("name", ""), 512, "")
        context = _clean_text(entry.get("context", ""), 512, "")
        status = _clean_text(entry.get("status", ""), 160, "")
        at = entry.get(stamp)
        _check(isinstance(at, str) and 0 < len(at) <= 64, "")
        datetime.fromisoformat(at)
    except (ValidationError, ValueError):
        return None
    return {
        "category": category,
        "id": key,
        "name": name,
        "context": context,
        "status": status,
        "url": entry.get("url", "") if isinstance(entry.get("url", ""), str) else "",
        stamp: at,
    }


def _stored(a):
    raw = a.search if isinstance(a.search, dict) else {}

    def rows(key):
        value = raw.get(key)
        return value if isinstance(value, list) else []

    return {
        "saved": [row for row in (_saved_entry(x) for x in rows("saved")) if row],
        "recent": [
            row for row in (_snapshot(x, "viewedAt") for x in rows("recent")) if row
        ],
        "bookmarks": [
            row
            for row in (_snapshot(x, "bookmarkedAt") for x in rows("bookmarks"))
            if row
        ],
    }


def _matches(entry, category, key):
    if entry["category"] != category:
        return False
    if entry["id"] == key:
        return True
    if category == "Customers":
        return customer_survivor(entry["id"]) == customer_survivor(key)
    return False


def library(a):
    stored = _stored(a)
    saved = []
    for entry in stored["saved"]:
        if entry["customer"]:
            canonical = customer_survivor(entry["customer"])
            customer = _customer_row(canonical) if canonical else None
            if customer is None:
                continue
            entry = {**entry, "customer": customer}
        else:
            entry = {**entry, "customer": None}
        saved.append(entry)
    recent = []
    seen = set()
    for entry in stored["recent"]:
        resolved = resolve(entry["category"], entry["id"])
        if not resolved:
            continue
        key = (entry["category"], resolved["id"])
        if key in seen:
            continue
        seen.add(key)
        recent.append(
            {
                **resolved,
                "category": entry["category"],
                "viewedAt": entry["viewedAt"],
            }
        )
        if len(recent) == RECENT_LIMIT:
            break
    bookmarks = []
    seen = set()
    for entry in stored["bookmarks"]:
        resolved = resolve(entry["category"], entry["id"])
        if resolved:
            key = (entry["category"], resolved["id"])
            if key in seen:
                continue
            seen.add(key)
            bookmarks.append(
                {
                    **resolved,
                    "category": entry["category"],
                    "bookmarkedAt": entry["bookmarkedAt"],
                    "available": True,
                    "reason": "",
                }
            )
        else:
            key = (entry["category"], entry["id"])
            if key in seen:
                continue
            seen.add(key)
            bookmarks.append(
                {
                    "id": entry["id"],
                    "category": entry["category"],
                    "name": entry["name"],
                    "context": entry["context"],
                    "status": "Unavailable",
                    "url": "",
                    "bookmarkedAt": entry["bookmarkedAt"],
                    "available": False,
                    "reason": RECENT_STALE,
                }
            )
        if len(bookmarks) == BOOKMARK_LIMIT:
            break
    return {
        "saved": saved[:SAVED_LIMIT],
        "recent": recent,
        "bookmarks": bookmarks,
        "categories": list(providers),
        "limits": {
            "saved": SAVED_LIMIT,
            "recent": RECENT_LIMIT,
            "bookmarks": BOOKMARK_LIMIT,
        },
    }


def _keys(data, allowed):
    _check(
        isinstance(data, dict) and set(data) <= set(allowed),
        "Review the search fields.",
    )


@api_view(["GET", "POST"])
@parser_classes([JSONParser])
@permission_classes([BusinessAccess])
def search_library(request):
    if request.method == "GET":
        try:
            account = Account.objects.get(user=request.user)
        except Account.DoesNotExist:
            raise NotFound("This account is unavailable.") from None
        if request.query_params.get("resume") == "project":
            from projects.models import Project
            ids = [r["id"] for r in _stored(account)["recent"][:RECENT_LIMIT]
                   if r["category"] == "Projects"]
            projects = Project.objects.filter(pk__in=ids, archived=False).exclude(
                customer__status__in=['Archived','Do Not Engage']).only("name", "status", "details").in_bulk()
            for key in ids:
                p = projects.get(UUID(str(key)))
                if p and resolve("Projects", key):
                    items = p.details.get("checklist", [])
                    return Response(dict(project=dict(id=str(p.id), name=p.name,
                        status=p.status, total=len(items), done=sum(i.get("done") is True for i in items))))
            return Response({"project": None})
        return Response(library(account))

    data = request.data
    _check(isinstance(data, dict), "Review the search request.")
    action = data.get("action")
    _check(
        isinstance(action, str)
        and action
        in ("save", "delete", "bookmark", "unbookmark", "recent", "clear_recent"),
        "Choose a valid search action.",
    )
    if action == "save":
        _keys(data, ("action", "name", "q", "category", "state", "customer"))
        name = _name(data.get("name"))
        q = _query(data.get("q", ""))
        category = _category(data.get("category", ""))
        state = _state(data.get("state", ""))
        customer = _customer(data.get("customer", ""))
        _check(
            bool(q.strip() or category or state or customer),
            "Enter search text or choose a filter before saving.",
        )
    elif action == "delete":
        _keys(data, ("action", "id"))
        saved_id = _uuid(data.get("id"), "Choose a valid saved search.")
    elif action == "clear_recent":
        _keys(data, ("action",))
    else:
        _keys(data, ("action", "category", "id"))
        category, target_id = _record_target(data)

    with transaction.atomic():
        try:
            account = Account.objects.select_for_update().get(user=request.user)
        except Account.DoesNotExist:
            raise NotFound("This account is unavailable.") from None
        stored = _stored(account)
        now = timezone.now().isoformat()
        saved, recent, bookmarks = (
            stored["saved"],
            stored["recent"],
            stored["bookmarks"],
        )
        if action == "save":
            if any(entry["name"].casefold() == name.casefold() for entry in saved):
                raise Conflict("A saved search with this name already exists.")
            if len(saved) >= SAVED_LIMIT:
                raise Conflict(
                    "Saved search limit reached. Delete a saved search first."
                )
            saved.insert(
                0,
                {
                    "id": str(uuid4()),
                    "name": name,
                    "q": q,
                    "category": category,
                    "state": state,
                    "customer": customer,
                    "created": now,
                },
            )
        elif action == "delete":
            remaining = [entry for entry in saved if entry["id"] != saved_id]
            if len(remaining) == len(saved):
                raise NotFound("Saved search not found.")
            saved = remaining
        elif action == "bookmark":
            item = resolve(category, target_id)
            if not item:
                raise NotFound("This record is not available.")
            existing = [
                entry for entry in bookmarks if _matches(entry, category, target_id)
            ]
            if not existing and len(bookmarks) >= BOOKMARK_LIMIT:
                raise Conflict("Bookmark limit reached. Remove a bookmark first.")
            bookmarks = [
                entry for entry in bookmarks if not _matches(entry, category, target_id)
            ]
            bookmarks.insert(0, {**item, "category": category, "bookmarkedAt": now})
        elif action == "unbookmark":
            bookmarks = [
                entry for entry in bookmarks if not _matches(entry, category, target_id)
            ]
        elif action == "recent":
            item = resolve(category, target_id)
            if not item:
                raise NotFound("This record is not available.")
            recent = [
                entry for entry in recent if not _matches(entry, category, target_id)
            ]
            recent.insert(0, {**item, "category": category, "viewedAt": now})
            recent = recent[:RECENT_LIMIT]
        elif action == "clear_recent":
            recent = []
        account.search = {
            "saved": saved[:SAVED_LIMIT],
            "recent": recent[:RECENT_LIMIT],
            "bookmarks": bookmarks[:BOOKMARK_LIMIT],
        }
        account.save(update_fields=["search"])
        return Response(library(account))
