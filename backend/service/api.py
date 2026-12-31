from foundation.policy import audit_reason
import re
from uuid import UUID

from customers.models import Customer
from django.db import transaction
from django.db.models import F, Q
from django.shortcuts import get_object_or_404
from django.utils.timezone import now
from files.storage import lock
from foundation.policy import (
    BusinessAccess,
    Conflict,
    can_operate,
    expect_version,
    require_new_business,
)
from rest_framework import serializers
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import JSONParser
from rest_framework.response import Response
from configuration import calendar as business_calendar
from workflows import engine as workflow_engine
from workflows.models import Task
from workflows.rules import PRIORITIES, local, timing

from . import context, execution, routing
from . import operations as op
from .models import Context, Event, Record


class Line(serializers.Serializer):
    item = serializers.CharField(max_length=200)
    billing = serializers.ChoiceField(
        choices=["Unresolved", "Billable", "Covered", "Non-billable"]
    )
    basis = serializers.CharField(max_length=500, required=False, allow_blank=True)
    evidence = serializers.UUIDField(required=False)

    def to_internal_value(self, data):
        op.check(
            isinstance(data, dict) and not set(data) - set(self.fields),
            "Unknown item fields.",
        )
        return super().to_internal_value(data)


class Input(serializers.Serializer):
    relation = serializers.ChoiceField(choices=context.KINDS, required=False)
    target = serializers.UUIDField(required=False)
    targetVersion = serializers.IntegerField(min_value=1, required=False)
    lines = Line(many=True, required=False, max_length=32)
    performed = serializers.CharField(max_length=2000, required=False)
    parts = serializers.CharField(max_length=1000, required=False, allow_blank=True)
    outcome = serializers.CharField(max_length=2000, required=False)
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


def task_calendar(task):
    if task.recipe_id:
        pinned = task.recipe.spec.get("calendar")
        if pinned:
            return pinned
    return business_calendar.current()


def detail(r):
    from workflows.api import task_notes

    info = summary(r)
    task = op.followup(r)
    at = now()
    commitments = list(
        op.commitments(r)
        .select_related("recipe", "service", "signal")
        .order_by("created")
    )
    peers = list(
        Task.objects.filter(signal_id__in={t.signal_id for t in commitments})
        .select_related("recipe", "service", "signal")
        .order_by("created")
    )
    notes = task_notes(peers)
    info.update(
        commitments=[
            {**workflow_engine.task_data(t, at), **notes[t.pk]} for t in commitments
        ],
        filesHeld=bool(r.details.get("heldFiles")),
        references=context.links(r),
        opportunity=r.opportunity_id,
        verified=execution.valid(r) if r.kind == "order" else False,
        requester=r.requester,
        description=r.description,
        revision=r.revision,
        choices=op.choices(r),
        details={
            k: v
            for k, v in r.details.items()
            if k
            not in ("completionKey", "completionFingerprint", "detached", "heldFiles")
        },
        deadline=task.deadline if task else None,
        timing=timing(task.deadline, now(), task_calendar(task)) if task else None,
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
                previousItems=e.snapshot["details"].get("lines")
                if e.action == "coverage_reviewed"
                else None,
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
        row = get_object_or_404(base, id=uuid(params["id"]))
        if params.get("relation"):
            page = params.get("page", "1")
            op.check(
                page.isascii() and page.isdigit() and len(page) <= 6 and int(page) > 0,
                "Invalid page.",
            )
            return context.search(
                row, params["relation"], params.get("q", ""), int(page)
            )
        return detail(row)
    for kind in ("asset", "project"):
        if params.get(kind):
            refs = Context.objects.filter(
                **{
                    kind + "_id": uuid(params[kind]),
                    kind + "__customer_id": F("record__customer_id"),
                }
            )
            base = base.filter(pk__in=refs.values("record_id"))
    if params.get("notes"):
        base = base.filter(kind__in=["ticket","order"], archived=False).exclude(
            customer__status__in=["Archived","Do Not Engage"])
    if params.get("tickets"):
        base = (
            base.filter(kind="ticket", archived=False)
            .exclude(status__in=op.END)
            .exclude(customer__status__in=["Archived", "Do Not Engage"])
        )
    if params.get("customer"):
        base = base.filter(customer_id=uuid(params["customer"]))
    if params.get("orders"):
        op.check(bool(params.get("customer")), "Choose a customer.")
        base = base.filter(kind="order")
    q = params.get("q", "").strip()[:160]
    if q:
        filt = (
            Q(title__icontains=q)
            | Q(customer__name__icontains=q)
            | Q(reference__icontains=q)
        )
        upper = q.strip().upper()
        if re.fullmatch(r"(?:[A-Z0-9]{2,8}-)?[0-9]{1,18}", upper):
            if "-" in upper:
                filt |= Q(reference__iexact=upper)
            else:
                filt |= Q(number=int(upper))
        base = base.filter(filt)
    from django.db.models import OuterRef, Subquery
    from workflows.models import Task

    base = base.annotate(
        due=Subquery(
            Task.objects.filter(service=OuterRef("pk"), state="Ready")
            .order_by("deadline")
            .values("deadline")[:1]
        )
    )
    active = base.filter(archived=False)
    queues = {
        "All": base,
        "Intake review": active.filter(kind="intake", status="Needs review"),
        "Needs action": active.filter(pk__in=op.actionable().values("pk")),
        "Waiting": active.filter(kind="ticket", status__in=op.WAIT),
        "Scheduled or active": active.filter(kind="order", status__in=execution.ACTIVE),
        "Coverage review": active.filter(
            kind="order", status__in=["Draft", "Awaiting Authorization"]
        ).filter(
            Q(details__lines__isnull=True)
            | Q(details__lines__contains=[{"billing": "Unresolved"}])
            | Q(details__lines__contains=[{"billing": "Covered"}])
        ),
        "Workflow actions": active.filter(
            pk__in=Task.objects.filter(
                service__isnull=False, recipe__isnull=False, state="Ready"
            ).values("service_id")
        ).exclude(customer__status__in=["Archived", "Do Not Engage"]),
        "Billing review": base.filter(kind="order", details__billing="Pending invoice"),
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
        counts={"All": base.count()} if (params.get("orders") or params.get("notes")) and name == "All"
        else {k: v.count() for k, v in queues.items()},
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
    if action not in {"new", "order", "convert", "follow", "note", "done"}:
        reason = audit_reason(actor, reason)
    if action == "complete":
        op.check(data.get("key"), "Missing completion identity.")
        previous = Record.objects.filter(kind="order", pk=data.get("id")).first()
        if previous and previous.details.get("completionKey") == str(data["key"]):
            require_new_business(previous.customer)
            if previous.details["completionFingerprint"] != op.fingerprint(
                [actor.pk, data]
            ):
                raise Conflict("Completion changed.")
            return previous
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
            details={k: data[k] for k in routing.CONTEXT if data.get(k)},
            priority=data.get("priority", "Standard"),
            assigned=actor,
        )
    row = get_object_or_404(Record.objects.select_for_update(), pk=data.get("id"))
    if action == "note" and data.get("key"):
        if row.customer_id:
            require_new_business(row.customer)
        prior = Event.objects.filter(
            record=row,
            actor=actor,
            action="note_added",
            request_key=data["key"],
        ).first()
        if prior:
            op.check(not row.archived, "Restore this record first.")
            if prior.reason != reason:
                raise Conflict("This note retry does not match the saved note.")
            return row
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
        if action == "archive":
            op.check(
                not op.commitments(row).exists() and not op.followup(row),
                "Resolve outstanding workflow actions before archiving.",
            )
        row.archived = not row.archived
        op.change(row, actor, action, reason)
        return row
    op.check(not row.archived, "Restore this record first.")
    if action == "done" and row.kind == "order":
        billing = row.details.get("billing")
        if billing == "Pending invoice":
            op.check(
                reason and op.followup(row),
                "Only a non-billable follow-up may be completed here.",
            )
            op.check(
                execution.payment_verified(row),
                "Verified provider payment is required to clear billing.",
            )
            op.finish_followup(row, actor, reason)
            row.details["billing"] = "Billing complete"
            op.change(row, actor, "followed_up", reason)
            return row
        op.check(
            billing == "Follow-up" and op.followup(row) and reason,
            "Only a non-billable follow-up may be completed here.",
        )
        op.finish_followup(row, actor, reason)
        row.details["billing"] = "Follow-up complete"
        op.change(row, actor, "followed_up", reason)
        return row
    if action == "finish":
        task = get_object_or_404(op.commitments(row), pk=data.get("target"))
        expect_version(task.version, data.get("targetVersion"))
        op.check(
            reason and task.state == "Ready", "Provide an outcome for a ready action."
        )
        op.engine.finish(task, actor, reason, now())
        op.change(row, actor, "action_completed", reason, task=task.pk)
        return row
    if action in ("attach", "detach"):
        context.update(row, actor, data, reason)
        return row
    if action == "coverage":
        execution.scope(row, actor, data.get("lines"), reason)
        return row
    if action in execution.STEPS:
        if action == "complete":
            row.details.update(
                completionKey=str(data["key"]),
                completionFingerprint=op.fingerprint([actor.pk, data]),
            )
        return execution.execute(row, actor, data, reason)
    if row.kind == "intake":
        op.check(row.status == "Needs review", "This request was already reviewed.")
        if action == "dismiss":
            op.check(reason, "Give a dismissal reason.")
            row.status = "Dismissed"
            op.change(row, actor, "dismissed", reason)
            return row
        if row.details.get("channel", "Service") != "Service":
            op.check(
                action == "route" and data.get("customer") and reason,
                "Select a customer and explain the qualification.",
            )
            return routing.route(row, actor, customer(data), reason)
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
                    k: row.details[k] for k in routing.CONTEXT if row.details.get(k)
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
        routing.release_files(row, ticket, actor)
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
        op.change(
            row, actor, "note_added", reason, request_key=data.get("key")
        )
    elif action == "revise" and row.kind == "order":
        op.check(
            row.status in ("Draft", "Awaiting Authorization", *execution.ACTIVE)
            and reason
            and data.get("description")
            and data["description"] != row.description,
            "Change the scope and explain the revision.",
        )
        for obsolete in ("approval", "scheduled", "lines"):
            row.details.pop(obsolete, None)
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
            for intake in row.linked.filter(
                kind="intake", details__heldFiles__isnull=False
            ):
                routing.release_files(intake, row, actor)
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
                deadline = local(data["deadline"], business_calendar.current())
            except (ValueError, OverflowError):
                raise ValidationError(
                    {"detail": "Choose a valid date and time in the business timezone."}
                )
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
    op.check(isinstance(request.data, dict), "Expected an object.")
    form = Input(data=request.data)
    form.is_valid(raise_exception=True)
    op.check(not set(request.data) - set(form.fields), "Unexpected fields.")
    lock()
    return Response(detail(write(form.validated_data, request.user)))
