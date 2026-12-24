"""Order authority is supplied by a trusted adapter only. No installed test switch."""

from django.utils.timezone import now
from foundation.policy import can_operate, require_new_business
from rest_framework.exceptions import PermissionDenied
from configuration import calendar as business_calendar
from workflows.rules import local

from . import operations as op
from .context import active, links

ACTIVE = ("Approved", "Scheduled", "In Progress", "On Hold")
STEPS = {
    "approve": ("Awaiting Authorization", "Approved"),
    "schedule": ("Approved", "Scheduled"),
    "start": ("Scheduled", "In Progress"),
    "pause": ("In Progress", "On Hold"),
    "resume": ("On Hold", "In Progress"),
    "complete": ("In Progress", "Work Completed"),
    "close": ("Work Completed", "Closed"),
}


def authority(order):
    # Until verified integrations exist, nothing can issue an approval.
    return None


def payment(order):
    # Until verified integrations exist, nothing can prove a payment.
    return None


def payment_verified(order):
    proof = payment(order)
    return bool(
        order.kind == "order"
        and proof
        and proof.get("verified") is True
        and proof.get("paid") is True
        and proof.get("invoice")
        and proof.get("order") == str(order.pk)
        and proof.get("customer") == str(order.customer_id)
        and proof.get("expires")
        and proof["expires"] > now()
    )


def valid(row):
    return matches(row, authority(row))


def coverage_current(row, line):
    today = business_calendar.today()
    ref = active(row).filter(pk=line["evidence"]).first()
    if not ref:
        return False
    if ref.revision_id:
        expires = ref.revision.expires
        return expires is None or expires >= today
    if not ref.asset_id:
        return False
    warranties = list(ref.asset.warranty_links.all())
    if len(warranties) != 1:
        return False
    w = warranties[0]
    return bool(
        w.start and w.expires and w.start <= today <= w.expires and w.terms.strip()
    )


def matches(row, proof):
    lines = row.details.get("lines", [])
    return bool(
        proof
        and lines
        and proof.get("order") == str(row.pk)
        and proof.get("revision") == row.revision
        and proof.get("customer") == str(row.customer_id)
        and proof.get("signature")
        and (
            row.status == "Awaiting Authorization"
            or row.details.get("approval")
            == {k: proof.get(k) for k in ("signature", "quote", "revision")}
        )
        and proof.get("verified") is True
        and proof.get("expires")
        and proof["expires"] > now()
        and all(
            line["billing"] != "Unresolved"
            and (line["billing"] != "Billable" or proof.get("quote"))
            and (
                line["billing"] != "Covered"
                or (str(i) in proof.get("covered", []) and coverage_current(row, line))
            )
            for i, line in enumerate(lines)
        )
        and all(x.get("url") for x in links(row))
    )


def scope(row, actor, lines, reason):
    if not can_operate(actor):
        raise PermissionDenied()
    require_new_business(row.customer)
    op.check(
        row.kind == "order"
        and row.status in ("Draft", "Awaiting Authorization")
        and lines
        and reason,
        "Provide a draft scope and review reason.",
    )
    refs = {
        str(x["link"])
        for x in links(row)
        if x.get("url") and x["kind"] in ("revision", "asset")
    }
    for line in lines:
        op.check(
            line["billing"] == "Unresolved" or line.get("basis"),
            "Explain each proposed billing decision.",
        )
        if line.get("evidence"):
            op.check(str(line["evidence"]) in refs, "Choose linked evidence.")
        if line["billing"] == "Covered":
            op.check(line.get("evidence"), "Link warranty or agreement evidence.")
    row.details["lines"] = [
        {**line, "evidence": str(line.get("evidence") or "")} for line in lines
    ]
    row.status = "Draft"
    row.revision += 1
    op.change(row, actor, "coverage_reviewed", reason)


def execute(row, actor, data, reason):
    if not can_operate(actor):
        raise PermissionDenied()
    require_new_business(row.customer)
    action = data["action"]
    op.check(
        row.kind == "order"
        and row.status == STEPS[action][0]
        and not row.ticket.archived
        and row.ticket.status not in op.END,
        "Invalid order state.",
    )
    proof = authority(row)
    if action != "pause" and not matches(row, proof):
        raise PermissionDenied("Pending verification. Work remains blocked.")
    op.check(reason, "Record the decision.")
    if action == "approve":
        row.details["approval"] = {
            k: proof.get(k) for k in ("signature", "quote", "revision")
        }
    if action == "schedule":
        try:
            date = local(data.get("deadline", ""), business_calendar.current())
        except (ValueError, OverflowError):
            op.check(False, "Enter a valid schedule.")
        op.check(date > now(), "Choose a future schedule.")
        row.details["scheduled"] = date.isoformat()
    if action == "complete":
        op.check(
            data.get("performed") and data.get("outcome"),
            "Describe performed work and outcome.",
        )
        row.details.update(
            performed=data["performed"],
            outcome=data["outcome"],
            parts=data.get("parts", ""),
        )
        billable = any(x["billing"] == "Billable" for x in row.details["lines"])
        row.details["billing"] = "Pending invoice" if billable else "Follow-up"
    row.status = STEPS[action][1]
    event = op.change(row, actor, "order_" + action, reason)
    if action == "complete":
        op.schedule(
            row,
            actor,
            event,
            now(),
            title="Billing review" if billable else "Order follow-up",
        )
    return row
