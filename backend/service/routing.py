"""Website routing policy. The only automatic caller is the isolated fixture loader."""

import re

from configuration import calendar as business_calendar
from customers.api import audit, checked, delta, duplicate
from customers.models import Customer, Person
from customers.serializers import DealData, Profile
from django.db.models import Func, Q, Value
from django.db.models.functions import Lower, Trim
from files.api import filename, folders, revision
from files.models import Blob, Node, Revision
from files.records import associate, log
from foundation.policy import can_operate, require_new_business
from rest_framework.exceptions import PermissionDenied
from workflows import rules

from . import operations as op
from .models import Context


def candidates(fields):
    name = fields.get("business") or fields["requester"]
    email = fields["email"]
    phone = re.sub(r"[^0-9]", "", fields.get("phone", ""))

    def normalized():
        return Func(
            "phone", Value("[^0-9]"), Value(""), Value("g"), function="regexp_replace"
        )

    people = Person.objects.annotate(digits=normalized()).filter(
        Q(email__iexact=email) | (Q(digits=phone) if phone else Q(pk=None))
    )
    matches = (
        Q(email__iexact=email)
        | Q(label=name.lower())
        | Q(legal_name__iexact=name)
        | Q(contacts__in=people)
    )
    if phone:
        matches |= Q(digits=phone)
    rows = list(
        Customer.objects.annotate(label=Lower(Trim("name")), digits=normalized())
        .filter(matches)
        .distinct()[:2]
    )
    if not rows:
        if people.exists() or fields.get("existing") == "Yes":
            return None, "Check the claimed relationship or existing contact."
        return None, ""
    if len(rows) != 1:
        return None, "Multiple matching customers."
    c = rows[0]
    if c.status in ("Do Not Engage", "Archived", "Former Client") or hasattr(
        c, "retirement"
    ):
        return None, "Review customer restrictions or prior relationship."
    if (
        c.name.strip().casefold() != name.casefold()
        or c.email.casefold() != email.casefold()
        or (phone and c.phone and phone != re.sub(r"[^0-9]", "", c.phone))
    ):
        return None, "Contact and profile evidence need review."
    return c, ""


def prospect(fields, actor):
    if not can_operate(actor):
        raise PermissionDenied()
    form = checked(
        Profile(
            data=dict(
                name=fields.get("business") or fields["requester"],
                kind="Business" if fields.get("business") else "Individual",
                status="Prospect",
                email=fields["email"],
                phone=fields.get("phone", ""),
                acquisition="Business website",
                source="Synthetic website inquiry",
            )
        )
    )
    duplicate(form, "")
    customer = form.save()
    audit(
        customer,
        actor,
        customer.id,
        "Customer created",
        delta({}, Profile(customer).data),
        "Verified synthetic website inquiry",
        initial=True,
    )
    return customer


def route(row, actor, customer, reason):
    if not can_operate(actor):
        raise PermissionDenied()
    op.check(
        row.kind == "intake"
        and row.status == "Needs review"
        and not row.archived
        and reason,
        "Review the request first.",
    )
    require_new_business(customer)
    row.customer = customer
    # Owner-confirmed O08 deadline rule (2026-12-25): one business day after receipt
    # in the current business timezone, skipping weekends and business holidays.
    cal = business_calendar.current()
    deadline = rules.due(
        dict(unit="Business days", amount=1, anchor="Event"), row.created, calendar=cal
    )
    if row.details["channel"] == "Service":
        ticket = op.create(
            "ticket",
            actor,
            "website:" + str(row.pk),
            dict(request=str(row.pk)),
            source=row.source,
            status="New",
            customer=customer,
            title=row.title,
            description=row.description,
            requester=row.requester,
            assigned=actor,
            details={k: v for k, v in row.details.items() if k in CONTEXT},
        )
        row.ticket = ticket
        row.status = "Linked"
        op.change(row, actor, "linked", reason)
        event = op.change(
            ticket, actor, "intake_linked", reason, intake=row.pk, deadline=deadline
        )
        op.schedule(ticket, actor, event, deadline)
        release_files(row, ticket, actor)
        return ticket
    op.check(row.details["channel"] in ("Project", "Contact"), "Unknown inquiry type.")
    form = checked(
        DealData(
            data=dict(
                name=row.title,
                stage="New Inquiry",
                next_step="Review website inquiry and follow up",
                follow_up=deadline.astimezone(business_calendar.zone(cal)).date(),
                notes=f"{row.code} · {row.source}\n" + row.description[:1900],
            )
        )
    )
    deal = form.save(customer=customer)
    audit(
        customer,
        actor,
        deal.id,
        "Opportunity added",
        delta({}, DealData(deal).data),
        reason[:500],
    )
    row.opportunity = deal
    row.status = "Routed"
    op.change(row, actor, "opportunity_created", reason)
    release_files(row, row, actor)
    return row


CONTEXT = (
    "category",
    "impact",
    "onset",
    "method",
    "location",
    "availability",
    "business",
    "phone",
    "existing",
)


def release_files(row, destination, actor):
    """Only create discoverable Files revisions after association and disposition."""
    if not can_operate(actor):
        raise PermissionDenied()
    held = row.details.get("heldFiles")
    if not held or not destination.customer_id:
        return
    owner = destination.customer
    require_new_business(owner)
    op.check(
        row.kind == "intake"
        and (
            (row.status == "Linked" and destination.pk == row.ticket_id)
            or (row.status == "Routed" and row.pk == destination.pk)
        ),
        "Confirm the file destination.",
    )
    folder = folders(None, owner.number + "/Website inquiries/" + row.code, actor)
    for i, (name, identity) in enumerate(
        zip(row.details["attachments"], held, strict=True), 1
    ):
        node = Node.objects.create(name=filename(f"{i} - {name}"), parent=folder)
        log(node, actor, "upload", parent=str(folder.pk))
        associate(node, owner, actor, "link")
        revision(node, Blob.objects.get(identity=identity), actor, name)
        ref = Context.objects.create(
            record=destination, revision=Revision.objects.get(node=node, number=1)
        )
        op.change(
            destination,
            actor,
            "attachment_received",
            "Website inquiry",
            reference=ref.id,
        )
    row.details.pop("heldFiles")
    op.change(row, actor, "attachments_linked", "Customer association confirmed")
