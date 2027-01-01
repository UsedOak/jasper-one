"""Protected intake. Only internal adapters can submit source facts."""

from foundation.policy import justified
import base64
import json
import os
from datetime import datetime
from uuid import UUID, uuid5

from cryptography.exceptions import InvalidTag
from customers.models import Customer
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils.crypto import salted_hmac
from equipment.vault import cipher
from files.storage import lock
from foundation.ledger import record_history
from foundation.policy import (
    BusinessAccess,
    Conflict,
    can_operate,
    expect_version,
    is_owner,
    require_new_business,
)
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from service.intake import receive
from service.models import Record

from .accounts import locked
from .connections import MailException
from .correspondence import envelope, message_text, notify_mail, thread_customer
from .models import InboxChange, InboxItem, InboxStream
from .provider_contracts import (
    MAIL_LIMIT,
    ReviewRequired,
    docuseal_candidate,
    gmail_additions,
    gmail_fixture_bytes,
    inkvoice_candidate,
)


def digest(value):
    return salted_hmac("jo.inbox.id", value, algorithm="sha256").hexdigest()


def protect(item, data, revision="original"):
    nonce = os.urandom(12)
    return nonce + cipher().encrypt(
        nonce, json.dumps(data).encode(), f"inbox:{item.pk}:{revision}".encode()
    )


def reveal(item, value, revision="original"):
    data = bytes(value)
    return json.loads(
        cipher().decrypt(data[:12], data[12:], f"inbox:{item.pk}:{revision}".encode())
    )


def change(item, actor, action, reason):
    evidence = protect(
        item,
        {
            "reason": reason,
            "customer": str(item.customer_id or ""),
            "status": item.status,
            "fingerprint": item.fingerprint,
            "opportunity": str(item.opportunity_id or ""),
        },
        item.version,
    )
    record_history(
        InboxChange,
        item=item,
        actor=actor,
        action=action,
        version=item.version,
        evidence=evidence,
    )


def store(
    stream,
    actor,
    source,
    thread,
    kind,
    data,
    status,
    record=None,
    customer=None,
    source_action="received",
    match_reason="",
):
    identity = digest(source)
    fingerprint = digest(json.dumps([thread, kind, data], sort_keys=True))
    previous = InboxItem.objects.filter(stream=stream, identity=identity).first()
    if previous:
        if previous.fingerprint != fingerprint:
            return store(
                stream,
                actor,
                "conflict:" + identity + fingerprint,
                thread,
                "Conflict",
                {"summary": "Source identity reused with different content."},
                "Review",
            )
        return previous
    item = InboxItem(
        stream=stream,
        identity=identity,
        thread=digest(thread),
        kind=kind,
        fingerprint=fingerprint,
        status=status,
        record=record,
        customer=customer,
    )
    item.original = protect(item, data)
    item.save(force_insert=True)
    change(
        item,
        actor,
        source_action,
        match_reason or ("Matched existing conversation" if customer and kind == "Mail" else status),
    )
    return item


@transaction.atomic
def mail_batch(
    stream,
    actor,
    start,
    pages,
    messages,
    fixtures=None,
    *,
    scheduled=False,
):
    if not can_operate(actor):
        raise PermissionDenied()
    stream = InboxStream.objects.select_for_update().get(pk=stream.pk, provider="gmail")
    if stream.checkpoint != start:
        raise Conflict("Checkpoint changed. Refresh the mailbox.")
    batch = gmail_additions(pages, start)
    imported = 0
    lock()
    for mid in batch.message_ids:
        message = messages[mid]
        if isinstance(message, MailException):
            if not InboxItem.objects.filter(
                stream=stream, identity=digest(mid)
            ).exists():
                store(
                    stream,
                    actor,
                    mid,
                    mid,
                    "Exception",
                    {"summary": message.reason + ". Review in Gmail.", "message": mid},
                    "Review",
                )
            continue
        raw = gmail_fixture_bytes(message, mid, MAIL_LIMIT)
        thread = message.get("threadId") or mid
        if not isinstance(thread, str) or not thread.isalnum() or len(thread) > 256:
            raise ReviewRequired("Invalid thread.")
        labels = message.get("labelIds", [])
        if not isinstance(labels, list) or not all(
            isinstance(label, str) for label in labels
        ):
            raise ReviewRequired("Invalid message labels.")
        flags = set(labels)
        sent = "SENT" in flags
        title, address, automatic = envelope(raw, sent)
        data = {"raw": base64.b64encode(raw).decode()}
        if sent:
            data["sent"] = True
        previous = InboxItem.objects.filter(stream=stream, identity=digest(mid)).first()
        if previous:
            original = reveal(previous, previous.original)
            if original.get("raw") == data["raw"] and previous.thread == digest(thread):
                continue
        suppressed = bool(flags.intersection({"SPAM", "TRASH", "DRAFT"}))
        status = "Suppressed" if suppressed else "Unmatched"
        customer = None
        if (
            not fixtures
            and not automatic
            and not suppressed
            and message.get("threadId")
            and flags.intersection({"SENT", "INBOX"})
        ):
            customer = thread_customer(stream, thread, address, incoming=not sent and "INBOX" in flags)
            if customer:
                status = "Linked"
        item = store(
            stream,
            actor,
            mid,
            thread,
            "Mail",
            data,
            status,
            customer=customer,
            source_action="scheduled" if scheduled else "received",
            match_reason="Matched unique participant" if customer else "",
        )
        imported += int(not previous and not suppressed)
        if suppressed:
            continue
        if not fixtures and not previous and not automatic and item.kind == "Mail":
            if (not sent and "INBOX" in flags) or (sent and " · [GENERAL INQUIRY]" in title.upper()):
                notify_mail(item)
        if (
            fixtures
            and mid in fixtures
            and item.status == "Unmatched"
            and item.version == 1
        ):
            # receive enforces the disposable database boundary independently.
            try:
                intake = receive(
                    raw, actor, delivery=uuid5(stream.pk, mid), **fixtures[mid]
                )
            except (ValidationError, Conflict):
                item.status = "Review"
            else:
                item.record = intake
                item.customer = intake.customer
                item.status = "Routed" if intake.customer_id else "Review"
            item.version += 1
            item.save(update_fields=["record", "customer", "status", "version"])
            change(item, actor, "intake", item.status)
    stream.checkpoint = batch.checkpoint
    stream.save(update_fields=["checkpoint"])
    return imported


@transaction.atomic
def reconcile(
    stream,
    actor,
    *,
    event_id,
    kind,
    reference,
    created,
    authenticated,
    trusted_creation,
    order_id,
    customer_id,
    revision,
):
    """Normalized evidence only. Never mark an invoice paid or an agreement signed."""
    if not can_operate(actor):
        raise PermissionDenied()
    stream = InboxStream.objects.select_for_update().get(pk=stream.pk)
    if stream.provider not in ("inkvoice", "docuseal") or not stream.eligible_from:
        return None
    lock()
    order = Record.objects.select_for_update().filter(pk=order_id, kind="order").first()
    matched = bool(
        order
        and order.customer_id
        and order.customer_id == customer_id
        and type(revision) is int
        and order.revision == revision
    )
    if matched:
        try:
            require_new_business(order.customer)
        except PermissionDenied:
            matched = False
    facts = {
        "activation": stream.eligible_from,
        "authenticated": authenticated,
        "trusted_creation": trusted_creation,
        "matched": matched,
    }
    try:
        if stream.provider == "docuseal":
            candidate = docuseal_candidate(
                {
                    "event_type": kind,
                    "data": {
                        "id": reference,
                        "created_at": created.isoformat()
                        if isinstance(created, datetime)
                        else None,
                    },
                },
                **facts,
            )
        else:
            candidate = inkvoice_candidate(kind, reference, created=created, **facts)
    except ReviewRequired:
        return store(
            stream,
            actor,
            event_id,
            event_id,
            "Evidence",
            {"summary": "Check source, creation time and exact order revision."},
            "Review",
        )
    if candidate is None:
        return None
    return store(
        stream,
        actor,
        event_id,
        candidate.source_id,
        candidate.kind,
        {
            "summary": "Verify provider evidence for " + order.code,
            "source": candidate.source_id,
            "event": kind,
            "created": created.isoformat(),
            "order": str(order.pk),
            "revision": revision,
        },
        "Review",
        order,
        order.customer,
    )


def project(item, *, conversation=False):
    history = []
    try:
        data = reveal(item, item.original)
        sent = data.get("sent", False)
        details = {}
        if item.kind == "Mail":
            raw = base64.b64decode(data["raw"])
            title = envelope(raw, sent)[0]
            if conversation:
                details["messageText"] = message_text(raw)
        else:
            title = data["summary"]
        for event in item.inboxchange_set.order_by("-version")[:10]:
            data = reveal(item, event.evidence, event.version)
            history.append(
                {
                    "when": event.created,
                    "action": event.action,
                    "reason": data["reason"],
                }
            )
    except (InvalidTag, KeyError, OSError, ValueError):
        raise ValidationError(
            {"detail": "Protected inbox unavailable. Check storage before reviewing."}
        ) from None
    return {
        "id": item.pk,
        "version": item.version,
        "title": title,
        **details,
        "direction": "Sent" if sent else "Received",
        "customerId": item.customer_id,
        "kind": item.kind,
        "status": item.status,
        "created": item.created,
        "history": history,
        "customer": item.customer.name if item.customer else None,
        "record": item.record_id,
        "opportunity": item.opportunity_id,
        "editable": item.kind == "Mail" and not item.record_id and not item.opportunity_id,
    }


@api_view(["GET", "POST"])
@permission_classes([BusinessAccess])
@transaction.atomic
def inbox(request):
    if request.method == "GET":
        group = request.GET.get("group", "open")
        statuses = {
            "open": ["Unmatched", "Review"],
            "linked": ["Linked", "Routed"],
            "dismissed": ["Dismissed"],
        }
        page = request.GET.get("page", "0")
        if (
            group not in statuses
            or not page.isascii()
            or not page.isdigit()
            or len(page) > 5
        ):
            raise ValidationError("Invalid queue.")
        offset = int(page) * 12
        items = InboxItem.objects.select_related("customer")
        if not is_owner(request.user):
            items = items.exclude(customer=None, stream__provider="gmail")
        try:
            if request.GET.get("customer"):
                items = items.filter(
                    customer_id=UUID(request.GET["customer"]),
                    kind="Mail",
                    status__in=["Linked", "Routed"],
                )
            if request.GET.get("thread"):
                anchor = get_object_or_404(
                    items,
                    pk=UUID(request.GET["thread"]),
                    kind="Mail",
                    status__in=["Linked", "Routed", "Unmatched"],
                )
                items = items.filter(
                    stream=anchor.stream,
                    thread=anchor.thread,
                    kind="Mail",
                    customer_id=anchor.customer_id,
                )
        except ValueError:
            raise ValidationError("Invalid correspondence selection.") from None
        if request.GET.get("message"):
            try:
                items = items.filter(pk=UUID(request.GET["message"]))
            except ValueError:
                raise ValidationError("Invalid message.") from None
        rows = list(
            items.filter(status__in=statuses[group]).order_by("-created", "id")[
                offset : offset + 13
            ]
        )
        conversation = bool(request.GET.get("thread")) and is_owner(request.user)
        return Response(
            {"items": [project(row, conversation=conversation) for row in rows[:12]], "more": len(rows) > 12}
        )
    actor = locked(request).user
    if not can_operate(actor):
        raise PermissionDenied()
    data = justified(request.user, request.data)
    creating = isinstance(data, dict) and data.get("action") == "opportunity"
    if not isinstance(data, dict) or set(data) - ({"name"} if creating else set()) != {
        "id",
        "version",
        "action",
        "customer",
        "reason",
    }:
        raise ValidationError("Check review fields.")
    reason = data["reason"]
    action = data["action"]
    if (
        not isinstance(reason, str)
        or not reason.strip()
        or len(reason) > 300
        or not reason.isprintable()
        or action not in ("link", "unlink", "dismiss", "reopen", "opportunity")
    ):
        raise ValidationError("Supply an action and a reason.")
    try:
        key = UUID(str(data["id"]))
        target = UUID(str(data["customer"])) if action in ("link", "opportunity") else None
    except ValueError:
        raise ValidationError("Invalid selection.") from None
    lock()
    item = get_object_or_404(InboxItem.objects.select_for_update(), pk=key)
    if not item.customer_id and item.stream.provider == "gmail" and not is_owner(actor):
        raise PermissionDenied()
    expect_version(item.version, data["version"])
    if (
        item.kind != "Mail"
        or item.record_id
        or item.opportunity_id
        or item.status
        not in {
            "link": ("Unmatched", "Linked"),
            "opportunity": ("Unmatched", "Linked"),
            "unlink": ("Linked",),
            "dismiss": ("Unmatched",),
            "reopen": ("Dismissed",),
        }[action]
    ):
        raise PermissionDenied()
    project(item)
    customer = None
    if target:
        customer = get_object_or_404(Customer.objects.select_for_update(), pk=target)
        require_new_business(customer)
        if creating and item.customer_id and customer.pk != item.customer_id:
            raise ValidationError({"detail": "Correct the customer link first."})
        if customer.status == "Former Client" or (not creating and customer.pk == item.customer_id):
            raise ValidationError({"detail": "Choose a different active customer."})
    if creating:
        from customers.api import DealData, audit, checked, delta
        name = data.get("name")
        if not isinstance(name, str) or not name.strip() or len(name) > 180 or not name.isprintable():
            raise ValidationError({"detail": "Enter an opportunity name up to 180 characters."})
        deal = checked(DealData(data={"name": name.strip(), "stage": "New Inquiry"})).save(customer=customer)
        audit(customer, actor, deal.pk, "Opportunity added", delta({}, DealData(deal).data), reason.strip())
        item.opportunity = deal
    item.customer = customer
    item.status = {"opportunity": "Linked", "link": "Linked", "dismiss": "Dismissed"}.get(action, "Unmatched")
    item.version += 1
    item.save(update_fields=["customer", "opportunity", "status", "version"])
    change(item, actor, action, reason.strip())
    return Response(project(item))


def transfer(source, target, actor, reason):
    # Merge holds the shared customer lock and has checked the preview versions.
    if not can_operate(actor):
        raise PermissionDenied()
    for item in source.inboxitem_set.select_for_update().order_by("id"):
        item.customer = target
        item.version += 1
        item.save(update_fields=["customer", "version"])
        change(item, actor, "customer_merged", reason)
