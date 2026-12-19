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


def record(row, actor, action, reason="", **extra):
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
            revision=row.revision,
            archived=row.archived,
            details=row.details,
            **extra,
        )
    )
    return record_history(
        Event,
        record=row,
        customer=row.customer,
        actor=actor,
        version=row.version,
        action=action,
        reason=reason,
        snapshot=snapshot,
    )


def change(row, actor, action, reason="", **extra):
    row.version += 1
    row.save(
        update_fields=[
            "status",
            "assigned",
            "customer",
            "version",
            "updated",
            "ticket",
            "description",
            "revision",
            "archived",
            "details",
            "priority",
        ]
    )
    return record(row, actor, action, reason, **extra)


def followup(row):
    return Task.objects.filter(service=row, state="Ready").first()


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


def schedule(row, actor, event, deadline):
    signal = Signal.objects.create(
        service=row,
        actor=actor,
        origin="Service tickets",
        name="service.follow_up",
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
        title="Ticket follow-up",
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
    if row.kind == "order" and row.status == "Cancelled":
        return ("Draft",)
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
            not row.linked.filter(kind="order").exclude(status="Cancelled").exists(),
            "Cancel open orders before closing or resolving this ticket.",
        )
        finish_followup(row, actor, reason, True)
    row.status = status
    row.details["lastReason"] = reason
    change(row, actor, "status_changed", reason)


def transfer(source, target, actor, reason):
    # Tickets must move before their dependent orders.
    for kind in ("ticket", "order"):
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
        Record.objects.filter(kind="ticket", archived=False)
        .exclude(customer__status__in=["Archived", "Do Not Engage"])
        .filter(Q(status__in=ACTIVE) | Q(pk__in=due_ids()))
        .distinct()
    )


def attention():
    rows = (
        actionable()
        .filter(Q(priority="Critical", status__in=ACTIVE) | Q(pk__in=due_ids()))
        .order_by("updated")
    )
    return [dict(id=r.id, code=r.code, title=r.title) for r in rows[:6]]
