"""Service transitions. All mutations run under the common customer write lock."""

import json
from hashlib import sha256

from django.db import connection
from django.db.models import Q, Subquery
from django.utils.timezone import now
from foundation.ledger import record_history
from foundation.policy import Conflict, can_operate
from rest_framework.exceptions import PermissionDenied, ValidationError
from workflows import engine, rules
from workflows.models import Signal, Task

from .models import PREFIX, Event, Record

WAIT = ("Awaiting Customer", "Awaiting Third Party")
END = ("Resolved", "Closed", "Cancelled")
ACTIVE = ("New", "In Review", "In Progress")
TRANSITIONS = {
    "New": ("In Review", "In Progress", *WAIT, "Resolved", "Cancelled"),
    "In Review": ("In Progress", *WAIT, "Resolved", "Cancelled"),
    "In Progress": ("In Review", *WAIT, "Resolved", "Cancelled"),
    "Work Order Created": ("In Review", "In Progress", *WAIT, "Resolved", "Cancelled"),
    "Awaiting Customer": (
        "In Review",
        "In Progress",
        "Awaiting Third Party",
        "Resolved",
        "Cancelled",
    ),
    "Awaiting Third Party": (
        "In Review",
        "In Progress",
        "Awaiting Customer",
        "Resolved",
        "Cancelled",
    ),
    "Resolved": ("Closed", "In Review"),
    "Closed": ("In Review",),
    "Cancelled": ("In Review",),
    "Draft": ("Awaiting Authorization", "Cancelled"),
    "Awaiting Authorization": ("Draft", "Cancelled"),
}


def check(condition, message):
    if not condition:
        raise ValidationError({"detail": message})


def fingerprint(data):
    return sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()


def existing(intent, data):
    row = Record.objects.filter(intent=intent).first()
    if row and row.fingerprint != fingerprint(data):
        raise Conflict(
            "This request identity was already used with different information."
        )
    return row


def create(kind, actor, intent, data, **values):
    if not can_operate(actor):
        raise PermissionDenied()
    check(kind in PREFIX, "Unknown service record.")
    with connection.cursor() as cur:
        cur.execute("SELECT nextval(%s::regclass)", ["service_" + kind + "_seq"])
        number = cur.fetchone()[0]
    row = Record.objects.create(
        kind=kind, number=number, intent=intent, fingerprint=fingerprint(data), **values
    )
    record(row, actor, kind + "_created")
    return row


def record(row, actor, action, reason="", request_key=None, **extra):
    snapshot = engine.snapshot(
        dict(
            title=row.title,
            requester=row.requester,
            source=row.source,
            description=row.description,
            status=row.status,
            priority=row.priority,
            assigned=row.assigned_id,
            ticket=row.ticket_id,
            opportunity=row.opportunity_id,
            revision=row.revision,
            archived=row.archived,
            details=row.details,
            **extra,
        )
    )
    event = record_history(
        Event,
        record=row,
        customer=row.customer,
        actor=actor,
        version=row.version,
        action=action,
        reason=reason,
        snapshot=snapshot,
        request_key=request_key,
    )

    dispatch(row, event)
    return event


def dispatch(row, event):
    """Materialize local review obligations in the business transaction."""
    trigger = {
        "ticket_created": "Ticket created",
        "follow_up": "Follow-up scheduled",
        "order_created": "Order drafted",
        "order_approve": "Authorization verified",
        "order_schedule": "Order scheduled",
        "order_complete": "Work completed",
    }.get(event.action)
    if event.action == "order_created" and row.kind != "order":
        return
    if event.action == "intake_linked" and event.snapshot.get("deadline"):
        trigger = "Follow-up scheduled"
    if event.action == "intake_created" and row.details.get("review"):
        trigger = "Intake review"
    if event.action == "status_changed":
        if row.status in WAIT:
            trigger = "Ticket waiting"
        if row.status == "Awaiting Authorization":
            trigger = "Authorization requested"
    if not trigger:
        return
    triggers = [trigger]
    if trigger == "Work completed" and row.details.get("billing") == "Pending invoice":
        triggers.append("Billing review")
    for name in triggers:
        recipes = [
            r
            for r in engine.latest()
            if r.spec["enabled"]
            and r.spec["module"] == "Service"
            and r.spec["trigger"] == name
        ]
        if not recipes:
            continue
        signal = Signal.objects.create(
            service=row,
            actor=event.actor,
            name=name,
            origin="Work orders" if row.kind == "order" else "Service tickets",
            token=f"service:{event.id}:{name}",
            occurred=event.created,
            processed=now(),
            context={"version": row.version},
            chain=[],
            recipes=[str(r.pk) for r in recipes],
        )
        for recipe in recipes:
            for item in rules.plan(recipe.spec, {}, event.created, signal.processed):
                engine.generate(signal, recipe, item, event.actor)


def commitments(row):
    return Task.objects.filter(service=row, recipe__isnull=False).exclude(
        state__in=rules.FINAL
    )


def change(row, actor, action, reason="", request_key=None, **extra):
    row.version += 1
    row.save(
        update_fields=[
            "status",
            "assigned",
            "customer",
            "version",
            "updated",
            "ticket",
            "opportunity",
            "description",
            "revision",
            "archived",
            "details",
            "priority",
        ]
    )
    event = record(row, actor, action, reason, request_key=request_key, **extra)
    from notifications.center import service_changed

    service_changed(row, actor)
    return event


def followup(row):
    return Task.objects.filter(service=row, state="Ready", recipe=None).first()


def finish_followup(row, actor, reason, cancel=False):
    task = followup(row)
    if task:
        before = engine.state(task)
        task.state = "Cancelled" if cancel else "Completed"
        task.completed = now()
        engine.update(
            task,
            actor,
            before,
            reason,
            "workflow.cancelled" if cancel else "workflow.completed",
        )


def schedule(row, actor, event, deadline, title="Ticket follow-up"):
    signal = Signal.objects.create(
        service=row,
        actor=actor,
        origin="Service tickets" if row.kind == "ticket" else "Work orders",
        name="service.billing_review"
        if title == "Billing review"
        else "service.follow_up",
        token="service:" + str(event.id),
        occurred=event.created,
        processed=event.created,
        context={"record": str(row.id), "version": row.version},
        chain=[],
        recipes=[],
    )
    cfg = dict(
        type="Action",
        party="Operator",
        priority=row.priority,
        title=title,
        criteria="Manual",
        key="follow-up",
        notify=False,
        deps=[],
        unit="Fixed",
        fixed=deadline.isoformat(),
    )
    engine.generate(
        signal,
        None,
        dict(
            config=cfg,
            state="Ready",
            deadline=rules.due(cfg, signal.occurred, signal.occurred),
            activated=signal.occurred,
        ),
        actor,
        "follow-up",
    )


def choices(row):
    if row.kind == "order" and row.status not in ("Draft", "Awaiting Authorization"):
        return ("Draft",) if row.status == "Cancelled" else ()
    return TRANSITIONS.get(row.status, ())


def transition(row, actor, status, reason):
    if row.kind == "order" and status not in (
        "Draft",
        "Awaiting Authorization",
        "Cancelled",
    ):
        raise PermissionDenied(
            "External approval is unavailable. Scheduling and work remain blocked."
        )
    check(status in choices(row), "This transition is unavailable.")
    check(reason, "Record a reason, resolution or waiting detail.")
    if row.kind == "ticket" and status in END:
        check(
            not row.linked.filter(kind="order")
            .exclude(status__in=["Cancelled", "Closed"])
            .exists(),
            "Close or cancel open orders before closing or resolving this ticket.",
        )
        finish_followup(row, actor, reason, True)
    row.status = status
    row.details["lastReason"] = reason
    change(row, actor, "status_changed", reason)


def transfer(source, target, actor, reason):
    # Tickets must move before their dependent orders.
    for kind in ("ticket", "order", "intake"):
        for row in Record.objects.filter(customer=source, kind=kind).order_by("id"):
            row.customer = target
            change(row, actor, "customer_merged", reason, previous=source.pk)


def due_ids():
    return Subquery(
        Task.objects.filter(
            service__isnull=False, state="Ready", deadline__lte=now()
        ).values("service_id")
    )


def actionable():
    return (
        Record.objects.filter(archived=False)
        .exclude(customer__status__in=["Archived", "Do Not Engage"])
        .filter(Q(kind="ticket", status__in=ACTIVE) | Q(pk__in=due_ids()))
        .distinct()
    )


def attention():
    rows = (
        actionable()
        .filter(Q(priority="Critical", status__in=ACTIVE) | Q(pk__in=due_ids()))
        .order_by("updated")
    )
    return [dict(id=r.id, code=r.code, title=r.title) for r in rows[:6]]
