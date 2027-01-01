"""Safe presentation and conservative thread matching. Headers never prove authority."""

import base64
from email import policy
from email.errors import MessageError
from html.parser import HTMLParser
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


def thread_customer(stream, thread, address, *, incoming=False):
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
    # A new inbound conversation may start from a unique active contact.
    # Never reattach a removed link or override an existing review decision.
    first = incoming and not ids and not InboxItem.objects.filter(
        stream=stream, thread=digest(thread), kind="Mail"
    ).exists()
    if not first and (len(ids) != 1 or not ids[0]):
        return None
    matches = list(
        Customer.objects.filter(
            Q(email__iexact=address) | Q(contact__person__email__iexact=address)
        ).distinct()[:2]
    )
    if len(matches) != 1 or (not first and matches[0].pk != ids[0]):
        return None
    customer = matches[0]
    if customer.status == "Former Client" or (
        (first or customer.email.casefold() != address)
        and not customer.contact_set.filter(
            person__email__iexact=address, archived=False
        ).exists()
    ):
        return None
    try:
        require_new_business(customer)
    except PermissionDenied:
        return None
    if first:
        return customer
    latest = previous.order_by("-created").first()
    original = reveal(latest, latest.original)
    _, peer, _ = envelope(
        base64.b64decode(original["raw"]), original.get("sent", False)
    )
    return customer if peer == address else None


def mail_url(item):
    group = "linked" if item.customer_id else "open"
    return f"/correspondence?inbox={group}&message={item.pk}"


def notify_mail(item):
    """One redacted event per new inbound message. Unmatched mail stays with the owner."""
    from notifications.center import eligible_accounts, emit

    recipients = eligible_accounts()
    if not item.customer_id:
        recipients = recipients.filter(user__is_superuser=True)
    emit(kind="correspondence", priority="Standard", source_type="correspondence",
         source_id=item.pk, source_version=item.version, accounts=recipients,
         subject="New customer message" if item.customer_id else "New correspondence for review",
         target=mail_url(item), dedupe_key=f"mail:{item.pk}")


def notification_state(notification):
    from foundation.policy import is_owner
    item = InboxItem.objects.select_related("customer").defer("original").filter(
        pk=notification.source_id, version=notification.source_version,
        kind="Mail", status__in=["Linked", "Unmatched"]).first()
    if not item:
        return {"resolution":"source_closed"}
    if item.customer_id:
        try:
            require_new_business(item.customer)
        except PermissionDenied:
            return {"resolution":"restricted"}
    elif not is_owner(notification.account.user):
        return {"resolution":"restricted"}
    return dict(resolution="", reason="", state=item.status, timing="", urgency="",
                nextAction=dict(label="Open correspondence", url=mail_url(item), blocked=False, reason=""))


class _ReadableHTML(HTMLParser):
    """Extract text only. Never resolve resources or return markup to a renderer."""

    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip = []

    def handle_starttag(self, tag, attrs):
        if tag in {"head", "script", "style", "template", "svg", "iframe", "object"}:
            self.skip.append(tag)
        elif not self.skip and tag in {"p", "div", "li", "br", "tr", "blockquote", "h1", "h2", "h3"}:
            self.parts.append("\n")
        elif not self.skip and tag in {"td", "th"}:
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if self.skip and tag == self.skip[-1]:
            self.skip.pop()

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def message_text(raw):
    """Bound the displayed text independently of the protected original."""
    try:
        mail = BytesParser(policy=policy.default).parsebytes(raw)
        for subtype in ("plain", "html"):
            part = mail.get_body(preferencelist=(subtype,))
            if part is None or part.get_filename() is not None:
                continue
            try:
                text = part.get_content()
            except LookupError:
                text = (part.get_payload(decode=True) or b"").decode("utf-8", "replace")
            if subtype == "html":
                parser = _ReadableHTML()
                parser.feed(text)
                parser.close()
                text = "\n".join(line.strip() for line in "".join(parser.parts).splitlines() if line.strip())
            text = text.strip()
            if text:
                return text[:64000] + ("\n… Message truncated" if len(text) > 64000 else "")
    except (ValueError, AttributeError, TypeError, IndexError, RecursionError, MessageError):
        pass
    return ""
