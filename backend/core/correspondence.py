"""Safe presentation and conservative thread matching. Headers never prove authority."""

import base64
from email import policy
from email.parser import BytesParser

from customers.models import Customer
from django.db.models import Q
from foundation.policy import require_new_business
from rest_framework.exceptions import PermissionDenied

from .models import InboxItem


def envelope(raw, sent=False):
    try:
        msg = BytesParser(policy=policy.default).parsebytes(raw, headersonly=True)
        field = "To" if sent else "From"
        title = " · ".join(
            str(msg.get(k) or fallback)[:160]
            for k, fallback in (
                (field, "Unknown participant"),
                ("Subject", "No subject"),
            )
        )
        if (
            len(msg.get_all(field, [])) != 1
            or msg.defects
            or msg[field].defects
            or len(msg[field].addresses) != 1
        ):
            return title, "", False
        address = msg[field].addresses[0].addr_spec.casefold()
        if not address.isascii() or "@" not in address:
            return title, "", False
        automatic = bool(
            msg.get("Auto-Submitted", "no").lower() != "no"
            or msg.get("List-Id")
            or msg.get("Return-Path") == "<>"
            or msg.get_content_type() == "multipart/report"
            or address.split("@")[0] in ("postmaster", "mailer-daemon")
        )
        return title, address, automatic
    except (ValueError, AttributeError, TypeError, IndexError, RecursionError):
        return "Unreadable headers", "", False


def thread_customer(stream, thread, address):
    from .inbox import digest, reveal

    if not address:
        return None
    previous = InboxItem.objects.filter(
        stream=stream,
        thread=digest(thread),
        kind="Mail",
        status__in=["Linked", "Routed"],
    )
    ids = list(previous.values_list("customer_id", flat=True).distinct()[:2])
    if len(ids) != 1 or not ids[0]:
        return None
    matches = list(
        Customer.objects.filter(
            Q(email__iexact=address) | Q(contact__person__email__iexact=address)
        ).distinct()[:2]
    )
    if len(matches) != 1 or matches[0].pk != ids[0]:
        return None
    customer = matches[0]
    if customer.status == "Former Client" or (
        customer.email.casefold() != address
        and not customer.contact_set.filter(
            person__email__iexact=address, archived=False
        ).exists()
    ):
        return None
    try:
        require_new_business(customer)
    except PermissionDenied:
        return None
    latest = previous.order_by("-created").first()
    original = reveal(latest, latest.original)
    _, peer, _ = envelope(
        base64.b64decode(original["raw"]), original.get("sent", False)
    )
    return customer if peer == address else None
