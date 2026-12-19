from uuid import UUID

from customers.models import Customer
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils.timezone import now
from files.storage import lock
from foundation.policy import (
    BusinessAccess,
    can_operate,
    expect_version,
    require_new_business,
)
from rest_framework import serializers
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import JSONParser
from rest_framework.response import Response
from workflows.rules import PRIORITIES, local, timing

from . import operations as op
from .models import Record


class Input(serializers.Serializer):
    action = serializers.CharField(max_length=32)
    key = serializers.UUIDField(required=False)
    customer = serializers.UUIDField(required=False, allow_null=True)
    ticket = serializers.UUIDField(required=False)
    ticketVersion = serializers.IntegerField(required=False, min_value=1)
    id = serializers.UUIDField(required=False)
    version = serializers.IntegerField(required=False, min_value=1)
    title = serializers.CharField(max_length=160, required=False)
    requester = serializers.CharField(max_length=150, required=False, allow_blank=True)
    description = serializers.CharField(max_length=4000, required=False)
    category = serializers.CharField(max_length=100, required=False, allow_blank=True)
    impact = serializers.CharField(max_length=500, required=False, allow_blank=True)
    reason = serializers.CharField(max_length=1000, required=False, allow_blank=True)
    priority = serializers.ChoiceField(choices=PRIORITIES, required=False)
    status = serializers.CharField(max_length=32, required=False)
    deadline = serializers.CharField(max_length=40, required=False)


def summary(r):
    return dict(
        id=r.pk,
        kind=r.kind,
        code=r.code,
        title=r.title,
        status=r.status,
        version=r.version,
        customer=r.customer.name if r.customer else None,
        customerId=r.customer_id,
        archived=r.archived,
        restriction=r.customer.status
        if r.customer and r.customer.status in ("Archived", "Do Not Engage")
        else "",
        owner=r.assigned.username if r.assigned else None,
        priority=r.priority,
        source=r.source,
        updated=r.updated,
        due=getattr(r, "due", None),
        waiting=r.details.get("lastReason") if r.status in op.WAIT else None,
    )


def detail(r):
    info = summary(r)
    task = op.followup(r)
    info.update(
        requester=r.requester,
        description=r.description,
        revision=r.revision,
        choices=op.choices(r),
        details=r.details,
        deadline=task.deadline if task else None,
        timing=timing(task.deadline, now()) if task else None,
        parent=summary(r.ticket) if r.ticket_id else None,
        linked=[
            summary(x)
            for x in r.linked.select_related("assigned", "customer").order_by(
                "-created"
            )
        ],
        history=[
            dict(
                actor=e.actor.username,
                action=e.action,
                status=e.snapshot["status"],
                at=e.created,
                reason=e.reason,
                version=e.version,
                scope=e.snapshot["description"] if r.kind == "order" else "",
            )
            for e in r.history.select_related("actor").order_by("-version")
        ],
    )
    if r.kind == "intake":
        info["matches"] = list(
            Customer.objects.filter(
                email__iexact=r.details["email"], retirement__isnull=True
            )
            .order_by("name")
            .values("id", "name", "status")[:6]
        )
    return info


def uuid(value):
    try:
        return UUID(str(value))
    except ValueError:
        raise ValidationError({"detail": "Choose a valid record."})


def listing(params):
    base = Record.objects.select_related("assigned", "customer")
    if params.get("id"):
        return detail(get_object_or_404(base, id=uuid(params["id"])))
    if params.get("tickets"):
        base = (
            base.filter(kind="ticket", archived=False)
            .exclude(status__in=op.END)
            .exclude(customer__status__in=["Archived", "Do Not Engage"])
        )
    if params.get("customer"):
        base = base.filter(customer_id=uuid(params["customer"]))
    q = params.get("q", "").strip()[:160]
    if q:
        filt = Q(title__icontains=q) | Q(customer__name__icontains=q)
        for kind, prefix in op.PREFIX.items():
            num = q.upper().removeprefix(prefix + "-")
            if num.isascii() and num.isdigit() and len(num) <= 18:
                filt |= Q(kind=kind, number=int(num))
        base = base.filter(filt)
    from django.db.models import OuterRef, Subquery
    from workflows.models import Task

    base = base.annotate(
        due=Subquery(
            Task.objects.filter(service=OuterRef("pk"), state="Ready").values(
                "deadline"
            )[:1]
        )
    )
    active = base.filter(archived=False)
    queues = {
        "All": base,
        "Intake review": active.filter(kind="intake", status="Needs review"),
        "Needs action": active.filter(pk__in=op.actionable().values("pk")),
        "Waiting": active.filter(kind="ticket", status__in=op.WAIT),
        "Draft orders": active.filter(kind="order", status="Draft"),
        "Awaiting authorization": active.filter(
            kind="order", status="Awaiting Authorization"
        ),
    }
    name = params.get("queue", "All")
    op.check(name in queues, "Unknown queue.")
    page = params.get("page", "1")
    op.check(
        page.isascii() and page.isdigit() and len(page) <= 6 and int(page) > 0,
        "Invalid page.",
    )
    offset = (int(page) - 1) * 24
    return dict(
        counts={k: v.count() for k, v in queues.items()},
        rows=[
            summary(x)
            for x in queues[name].order_by("-updated", "id")[offset : offset + 24]
        ],
    )


def customer(data):
    if not data.get("customer"):
        return None
    c = get_object_or_404(Customer.objects.select_for_update(), pk=data["customer"])
    require_new_business(c)
    return c


def write(data, actor):
    if not can_operate(actor):
        raise PermissionDenied()
    action = data["action"]
    reason = data.get("reason", "")
    if action in ("new", "order", "convert"):
        op.check(data.get("key"), "Missing request identity.")
        key = f"{actor.pk}:{action}:{data['key']}"
        prior = op.existing(key, data)
        if prior:
            return prior
    if action == "new":
        op.check(
            data.get("title") and data.get("description"),
            "Enter the issue and description.",
        )
        return op.create(
            "ticket",
            actor,
            key,
            data,
            source="Manual",
            status="New",
            customer=customer(data),
            title=data["title"],
            description=data["description"],
            requester=data.get("requester", ""),
            details={k: data[k] for k in ("category", "impact") if data.get(k)},
            priority=data.get("priority", "Standard"),
            assigned=actor,
        )
    row = get_object_or_404(Record.objects.select_for_update(), pk=data.get("id"))
    expect_version(row.version, data.get("version"))
    if row.customer_id:
        require_new_business(row.customer)
    if action in ("archive", "restore"):
        op.check(
            reason
            and row.status in ("Closed", "Cancelled", "Dismissed")
            and row.archived == (action == "restore"),
            "Only terminal records can be archived or restored with a reason.",
        )
        row.archived = not row.archived
        op.change(row, actor, action, reason)
        return row
    op.check(not row.archived, "Restore this record first.")
    if row.kind == "intake":
        op.check(row.status == "Needs review", "This request was already reviewed.")
        if action == "dismiss":
            op.check(reason, "Give a dismissal reason.")
            row.status = "Dismissed"
            op.change(row, actor, "dismissed", reason)
            return row
        if action == "convert":
            ticket = op.create(
                "ticket",
                actor,
                key,
                data,
                source=row.source,
                status="New",
                customer=customer(data),
                title=row.title,
                description=row.description,
                requester=row.requester,
                details={
                    k: row.details[k]
                    for k in ("category", "impact")
                    if row.details.get(k)
                },
                assigned=actor,
            )
        else:
            op.check(action == "link" and reason, "Select a ticket and give a reason.")
            ticket = get_object_or_404(
                Record, pk=data.get("ticket"), kind="ticket", archived=False
            )
            expect_version(ticket.version, data.get("ticketVersion"))
            if ticket.customer_id:
                require_new_business(ticket.customer)
            op.check(ticket.status not in op.END, "Choose an open ticket.")
        row.ticket = ticket
        row.status = "Linked"
        op.change(row, actor, "linked", reason)
        op.change(ticket, actor, "intake_linked", reason, intake=row.pk)
        return ticket
    if row.kind == "order" and row.status == "Cancelled" and action == "status":
        op.check(
            row.ticket.status not in op.END and not row.ticket.archived,
            "Reopen the ticket first.",
        )
    if action == "claim":
        op.check(
            reason and row.status not in op.END and row.assigned_id != actor.pk,
            "A different active operator and reason are required.",
        )
        row.assigned = actor
        op.change(row, actor, "assigned", reason)
    elif action == "status":
        op.transition(row, actor, data.get("status"), reason)
    elif action == "note":
        op.check(reason, "Enter a note.")
        op.change(row, actor, "note_added", reason)
    elif action == "revise" and row.kind == "order":
        op.check(
            row.status != "Cancelled"
            and reason
            and data.get("description")
            and data["description"] != row.description,
            "Change the scope and explain the revision.",
        )
        row.description = data["description"]
        row.revision += 1
        row.status = "Draft"
        op.change(row, actor, "scope_revised", reason)
    else:
        op.check(
            row.kind == "ticket" and row.status not in op.END, "Choose an open ticket."
        )
        if action == "match":
            op.check(
                not row.customer_id and data.get("customer") and reason,
                "Choose a customer and explain the match.",
            )
            row.customer = customer(data)
            op.change(row, actor, "customer_linked", reason)
        elif action == "order":
            require_new_business(row.customer)
            op.check(data.get("description"), "Enter proposed scope.")
            order = op.create(
                "order",
                actor,
                key,
                data,
                source=row.code,
                status="Draft",
                ticket=row,
                customer=row.customer,
                priority=row.priority,
                title=row.title,
                description=data["description"],
                assigned=actor,
            )
            row.status = "Work Order Created"
            op.change(row, actor, "order_created", order=order.pk)
            return order
        elif action == "follow":
            op.check(
                not op.followup(row) and data.get("deadline"),
                "Choose a new follow-up time.",
            )
            try:
                deadline = local(data["deadline"])
            except (ValueError, OverflowError):
                raise ValidationError({"detail": "Choose a valid Eastern time."})
            event = op.change(row, actor, "follow_up", deadline=deadline)
            op.schedule(row, actor, event, deadline)
        elif action == "done":
            op.check(reason and op.followup(row), "Record the follow-up outcome.")
            op.finish_followup(row, actor, reason)
            op.change(row, actor, "followed_up", reason)
        else:
            op.check(False, "Unsupported operation.")
    return row


@api_view(["GET", "POST"])
@parser_classes([JSONParser])
@permission_classes([BusinessAccess])
@transaction.atomic
def endpoint(request):
    if request.method == "GET":
        return Response(listing(request.query_params))
    form = Input(data=request.data)
    form.is_valid(raise_exception=True)
    op.check(not set(request.data) - set(form.fields), "Unexpected fields.")
    lock()
    return Response(detail(write(form.validated_data, request.user)))
