"""Durable inbox and action transitions, serialized with customer writes."""

import json
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timedelta

from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction
from django.db.models import Q
from django.utils.dateparse import parse_datetime
from django.utils.timezone import now
from files.storage import lock
from foundation.ledger import record_history
from foundation.policy import (
    Conflict,
    can_operate,
    expect_version,
    require_new_business,
)

from . import rules as R
from .models import Log, Recipe, Signal, Task

system_run = ContextVar("system_run", default=False)


def snapshot(data):
    return json.loads(json.dumps(data, cls=DjangoJSONEncoder))


def log(actor, action, subject, p=None, reason="", **changes):
    if system_run.get() or action in ("workflow.generated", "workflow.activated"):
        changes.update(system=True, initiated_by=actor.pk)
    return record_history(
        Log,
        project=p,
        customer=p.customer if p else None,
        subject=subject,
        actor=actor,
        action=action,
        reason=reason,
        changes=snapshot(changes),
    )


def latest():
    return Recipe.objects.order_by("series", "-version").distinct("series")


def recipe_calendar(recipe):
    if not recipe:
        return None
    return recipe.spec.get("calendar")


def task_calendar(task):
    if task.recipe_id:
        return recipe_calendar(task.recipe)
    return (task.config or {}).get("calendar")


def context(p):
    platform = ""
    if p.site_id:
        platform = (
            "WordPress"
            if p.site.wordpress
            else "Static"
            if p.site.platform.lower() in ("static", "static / custom website", "custom", "html")
            else "Other"
        )
    return dict(platform=platform, category=p.kind, classification=p.details.get("discipline", ""))


def allowed(p):
    return (
        not p.archived
        and p.status not in ("Completed", "Cancelled")
        and p.customer.status not in ("Archived", "Do Not Engage")
        and not hasattr(p.customer, "retirement")
    )


def applies(s, event, ctx):
    return (
        s["trigger"] == event
        and s["category"] in ("Any", ctx["category"])
        and (
            not s["classification"]
            or s["classification"].casefold() == ctx["classification"].casefold()
        )
        and (
            event != "Action completed"
            or not s["completedName"]
            or s["completedName"] == ctx.get("completed")
        )
        and R.matches(s["condition"], ctx)
    )


@dataclass(frozen=True)
class VerifiedEvent:
    source: str
    external_id: str
    kind: str
    occurred: datetime


@transaction.atomic
def ingest_verified(p, actor, envelope, facts):
    """Internal adapter boundary. No HTTP binding. Future adapters authenticate evidence first."""
    lock()
    p.refresh_from_db()
    require_new_business(p.customer)
    R.require(
        can_operate(actor)
        and allowed(p)
        and envelope.source in R.SOURCES
        and R.VERIFIED.get(envelope.kind) == envelope.source
    )
    return enqueue(
        p,
        actor,
        envelope.kind,
        envelope.source,
        envelope.source + ":" + R.text(envelope.external_id, 120),
        envelope.occurred,
        facts,
    )


def enqueue(p, actor, name, origin, token, occurred, facts=None, chain=None):
    R.require(name != R.KICKOFF, "Synthetic kickoff requires a bound opportunity.")
    R.require(name in R.TRIGGERS and occurred.tzinfo and occurred <= now())
    if name in R.VERIFIED:
        R.require(R.VERIFIED[name] == origin)
    prior = Signal.objects.filter(token=token).first()
    if prior:
        if prior.project_id != p.id or prior.name != name:
            raise Conflict("Event key already used.")
        return prior
    ctx = context(p)
    for key in ("domain", "hosting", "completed"):
        if facts and key in facts:
            ctx[key] = facts[key]
    revisions = [
        str(r.pk) for r in latest() if r.spec["enabled"] and applies(r.spec, name, ctx)
    ]
    signal = Signal.objects.create(
        project=p,
        actor=actor,
        name=name,
        origin=origin,
        token=token,
        occurred=occurred,
        context=ctx,
        chain=chain or [],
        recipes=revisions,
        retry=now(),
    )
    log(
        actor,
        "workflow.event",
        signal.pk,
        p,
        event=name,
        origin=origin,
        occurred=occurred,
        context=ctx,
        recipes=revisions,
    )
    return signal


def project_event(b, row):
    if b.action not in R.TRIGGERS or not allowed(row.project):
        return
    if row.project.origin_id:
        from core.inbox import reveal
        from core.models import WebsiteGate

        gate = WebsiteGate.objects.filter(opportunity_id=row.project.origin_id).first()
        if gate and "synthetic" in reveal(gate, gate.binding, "scope"):
            return
    if not any(r.spec["enabled"] and r.spec["trigger"] == b.action for r in latest()):
        return
    signal = enqueue(
        row.project, row.actor, b.action, "Projects", "ledger:" + str(b.id), b.created
    )
    attempt(signal)


def state(t):
    return dict(
        title=t.config["title"],
        party=t.config["party"],
        version=t.version,
        state=t.state,
        priority=t.config["priority"],
        deadline=t.deadline,
        original=t.original,
        completed=t.completed,
        activated=t.activated,
        recipe=t.recipe_id,
    )


def update(t, actor, before, reason, action="workflow.changed"):
    t.version += 1
    t.save(
        update_fields=[
            "state",
            "config",
            "activated",
            "original",
            "deadline",
            "completed",
            "version",
            "recipe",
        ]
    )
    log(actor, action, t.pk, t.project, reason, before=before, after=state(t))
    from notifications.center import task_changed

    task_changed(t, actor, before)


def generate(signal, recipe, row, actor, slot=None):
    t = Task.objects.create(
        project=signal.project,
        service=signal.service,
        signal=signal,
        recipe=recipe,
        slot=slot or str(recipe.series) + ":" + row["config"]["key"],
        original=row.get("deadline"),
        config=row["config"],
        state=row["state"],
        activated=row.get("activated"),
        deadline=row.get("deadline"),
    )
    log(
        actor,
        "workflow.generated",
        t.pk,
        t.project,
        after=state(t),
        config=t.config,
        signal=signal.pk,
    )
    from notifications.schedule import task_ready

    task_ready(t, actor)
    return t


def finish(t, actor, reason, at):
    reason = R.text(reason, 500)
    before = state(t)
    t.state = "Completed"
    t.completed = at
    update(t, actor, before, reason, "workflow.completed")
    if (
        t.project_id
        and t.signal.origin != "Synthetic test"
        and not t.project.details.get("execution")
    ):
        emit_completion(t, actor, at)
    activate_dependents(t, actor)


def emit_completion(t, actor, at):
    automatic = t.config["type"] == "Event"
    name = t.config["title"] if automatic else "Action completed"
    trail = t.signal.chain + [str(t.recipe.series) if t.recipe else str(t.pk)]
    facts = {**t.signal.context, "completed": t.config["title"]}
    child = enqueue(t.project, actor, name, "Workflow", "task:" + str(t.pk), at, facts, trail)
    attempt(child)


def activate_dependents(t, actor):
    peers = {
        a.config["key"]: a
        for a in Task.objects.filter(
            signal=t.signal, slot__startswith=t.slot.split(":")[0] + ":"
        )
    }
    for item in peers.values():
        cfg = item.config
        if item.state != "Pending prerequisites" or not all(
            k in peers and peers[k].state == "Completed" for k in cfg["deps"]
        ):
            continue
        old = state(item)
        item.state = "Ready"
        item.activated = now()
        if cfg["anchor"] != "Event" and cfg["unit"] != "Fixed":
            item.deadline = R.due(
                cfg,
                item.signal.occurred,
                item.activated,
                peers[cfg["base"]].completed if cfg["base"] else None,
                calendar=task_calendar(item),
            )
            if not item.original:
                item.original = item.deadline
        update(item, actor, old, "Prerequisites complete", "workflow.activated")


def process(s):
    R.require(len(s.chain) <= 12, "Maximum workflow depth.")
    if not allowed(s.project) or (not system_run.get() and not can_operate(s.actor)):
        raise ValueError("Restricted project")
    if s.name in R.VERIFIED and R.VERIFIED[s.name] == s.origin:
        for t in Task.objects.filter(
            project=s.project,
            config__criteria=s.name,
            activated__lte=s.occurred,
            state__in=["Ready", "In progress", "Waiting"],
        ):
            finish(t, s.actor, s.origin, s.occurred)
    budget = 96
    for recipe in Recipe.objects.filter(id__in=s.recipes):
        budget -= len(recipe.spec["rows"])
        R.require(budget >= 0, "Too many outcomes for one event.")
        R.require(str(recipe.series) not in s.chain, "Workflow loop.")
        for row in R.plan(recipe.spec, s.context, s.occurred, now()):
            generate(s, recipe, row, s.actor)
    s.processed = now()
    s.retry = None
    s.save(update_fields=["processed", "retry"])


def attempt(s):
    if s.processed:
        return
    try:
        with transaction.atomic():
            process(s)
    except Exception:
        s.refresh_from_db()
        s.failures += 1
        s.retry = now() + timedelta(minutes=2**s.failures) if s.failures < 5 else None
        s.save(update_fields=["failures", "retry"])
        log(s.actor, "workflow.failed", s.pk, s.project, attempt=s.failures)


@transaction.atomic
def drain():
    token = system_run.set(True)
    try:
        drain_batch()
        from notifications.schedule import run_notification_pass

        run_notification_pass()
    finally:
        system_run.reset(token)


def drain_batch():
    lock()
    for s in Signal.objects.filter(processed=None, retry__lte=now()).order_by("retry")[:25]:
        attempt(s)
    due = (
        Task.objects.filter(
            config__type="Event", state="Ready", deadline__lte=now(), project__archived=False
        )
        .exclude(project__customer__status__in=["Archived", "Do Not Engage"])
        .exclude(project__status__in=["Completed", "Cancelled", "On hold"])
    )
    for t in due.order_by("deadline")[:25]:
        if allowed(t.project):
            finish(t, t.signal.actor, "Scheduled internal event", max(t.deadline, t.activated))
    escalate_tasks()


def _escalation_floor(config):
    raw = (config or {}).get("escalation_after")
    value = parse_datetime(raw) if isinstance(raw, str) else None
    return value if value and value.tzinfo else None


def escalate_tasks():
    # Owner-confirmed O08 escalation rules (2026-12-25): no default escalation;
    # fire once only while open (holds pause it), and do not backfill past thresholds
    # after a recipe revision is applied to an existing task.
    at = now()
    from notifications.schedule import task_escalated, task_runnable

    # A published revision only changes future work. Existing tasks retain their
    # recipe and calendar until an explicit reviewed update changes them.
    candidates = (
        Task.objects.select_for_update(of=("self",))
        .select_related("project__customer__retirement", "service__customer__retirement",
                        "signal__actor", "recipe")
        .filter(
            escalated__isnull=True,
            state__in=["Pending prerequisites", "Ready", "In progress", "Waiting"],
            recipe__isnull=False,
            config__escalation__unit__isnull=False,
        )
        .order_by("deadline", "created", "pk")
    )
    remaining = 25
    for t in candidates.iterator(chunk_size=25):
        if not task_runnable(t):
            continue
        calendar = task_calendar(t)
        threshold = R.escalation_due(
            t.config,
            t.deadline,
            t.activated,
            calendar=calendar,
            holidays=t.config.get("holidays", []),
        )
        if threshold is None or threshold > at:
            continue
        floor = _escalation_floor(t.config)
        if floor and threshold <= floor:
            continue
        before = {"escalated": t.escalated, "version": t.version}
        t.escalated = at
        t.version += 1
        t.save(update_fields=["escalated", "version"])
        log(
            t.signal.actor,
            "workflow.escalated",
            t.pk,
            t.project,
            "Escalation threshold reached",
            before=before,
            after={"escalated": t.escalated, "version": t.version},
            escalation=t.config.get("escalation"),
            threshold=threshold,
        )
        task_escalated(t, t.signal.actor)
        remaining -= 1
        if not remaining:
            break


def edit(t, actor, d, reason):
    reason = R.text(reason, 500)
    if t.signal.name == "Website release verified" or t.signal.origin == "Synthetic test":
        from core.kickoff import require_current

        require_current(t.signal)
    expect_version(t.version, d.get("version"))
    R.require(t.state not in R.FINAL, "Closed action.")
    before = state(t)
    state_to = d.get("state", t.state)
    R.require(state_to in R.STATES[1:] or state_to == t.state)
    if t.state == "Pending prerequisites":
        R.require(
            state_to in ("Pending prerequisites", "Skipped", "Cancelled"),
            "Prerequisites are incomplete.",
        )
    if state_to == "Completed":
        R.require(
            t.config["criteria"] == "Manual" and t.config["type"] == "Action",
            "Requires authoritative verification.",
        )
        finish(t, actor, reason, now())
        return
    if "priority" in d:
        R.require(d["priority"] in R.PRIORITIES)
        t.config["priority"] = d["priority"]
    if "deadline" in d:
        R.require(t.activated, "Set deadlines on active actions only.")
        t.deadline = (
            R.local(d["deadline"], calendar=task_calendar(t)) if d["deadline"] else None
        )
    if "party" in d:
        R.require(d["party"] in R.PARTIES)
        t.config["party"] = d["party"]
    t.state = state_to
    update(t, actor, before, reason)


def _mode(t):
    automatic = t.config.get("type") == "Event" or t.config.get("criteria") != "Manual"
    return "Automatic" if automatic else "Manual"


def _source(t):
    actor = None
    if t.signal.actor_id:
        try:
            actor = t.signal.actor.username
        except Exception:
            actor = None
    workflow = t.recipe.spec.get("name", "") if t.recipe else ""
    origin = t.signal.origin
    return {
        "origin": origin,
        "actor": actor,
        "workflow": workflow,
        "revision": t.recipe.version if t.recipe else None,
        "signal": t.signal.name,
        "provider": origin if origin in ("Inkvoice", "DocuSeal", "Gmail") else "",
    }


def _next_action(t):
    if t.state in R.FINAL:
        return {
            "label": t.state,
            "url": "",
            "blocked": True,
            "reason": "This action is closed.",
        }
    if t.project_id:
        p = t.project
        if not allowed(p):
            return {
                "label": "Unavailable",
                "url": "",
                "blocked": True,
                "reason": "The project is restricted or closed.",
            }
        if p.status == "On hold" or t.state == "On hold":
            return {
                "label": "Resume action",
                "url": "",
                "blocked": True,
                "reason": "The action or project is on hold. Resume with a reason.",
            }
        url = f"/projects/{p.pk}"
    elif t.service_id:
        s = t.service
        restricted = s.archived or (
            s.customer_id
            and (
                s.customer.status in ("Archived", "Do Not Engage")
                or hasattr(s.customer, "retirement")
            )
        )
        if restricted:
            return {
                "label": "Unavailable",
                "url": "",
                "blocked": True,
                "reason": "The service record is restricted or archived.",
            }
        if t.state == "On hold":
            return {
                "label": "Resume action",
                "url": "",
                "blocked": True,
                "reason": "The action is on hold. Resume with a reason.",
            }
        url = f"/service/{s.pk}"
    else:
        url = ""
    if t.state == "Pending prerequisites":
        return {
            "label": "Waiting for prerequisite",
            "url": "",
            "blocked": True,
            "reason": "Complete prerequisites first.",
        }
    if t.config.get("type") == "Event":
        return {
            "label": "Scheduled internal event",
            "url": "",
            "blocked": True,
            "reason": "This event fires automatically when due.",
        }
    if t.config.get("party") != "Operator":
        return {
            "label": f"Waiting on {t.config['party']}",
            "url": "",
            "blocked": True,
            "reason": f"Waiting on {t.config['party']}.",
        }
    if t.state in ("Ready", "In progress"):
        return {"label": "Complete action", "url": url, "blocked": False, "reason": ""}
    return {"label": "Open action", "url": url, "blocked": False, "reason": ""}


def task_data(t, at):
    calendar = task_calendar(t)
    mode = _mode(t)
    policy = t.config.get("escalation")
    escalation = None
    if policy:
        threshold = R.escalation_due(
            t.config,
            t.deadline,
            t.activated,
            calendar=calendar,
            holidays=t.config.get("holidays", []),
        )
        floor = _escalation_floor(t.config)
        escalation = {
            "unit": policy.get("unit"),
            "amount": policy.get("amount"),
            "anchor": policy.get("anchor"),
            "due": threshold,
            "due_local": R.local_text(threshold, calendar),
            "fired": t.escalated is not None,
            "at": t.escalated,
            "active": bool(
                threshold
                and t.escalated is None
                and t.state not in R.FINAL
                and t.state != "On hold"
                and not (floor and threshold <= floor)
            ),
        }
    return dict(
        {**state(t)},
        id=t.id,
        party="Prerequisite" if t.state == "Pending prerequisites" else t.config["party"],
        type=t.config["type"],
        criteria=t.config["criteria"],
        serviceSetup=({"Needs domain":"Domain", "Needs hosting":"Hosting"}.get(t.config.get("condition"))
                      if t.project_id and t.project.site_id and t.config["type"]=="Action" else None),
        project=t.project_id,
        projectName=t.project.name if t.project_id else "",
        event=t.signal.name,
        origin=t.signal.origin,
        signal=t.signal_id,
        series=t.recipe.series if t.recipe else None,
        revision=t.recipe.version if t.recipe else None,
        created=t.created,
        occurred=t.signal.occurred,
        timing=R.timing(t.deadline, at, calendar) if t.state not in R.FINAL else "",
        notify=t.config.get("notify", False),
        mode=mode,
        manual=mode == "Manual",
        source=_source(t),
        nextAction=_next_action(t),
        waitingFor=[],
        dependents=[],
        hold=None,
        escalated=t.escalated,
        escalation=escalation,
    )


def overview():
    rows = (
        Task.objects.filter(project__archived=False, config__type="Action")
        .exclude(state__in=R.FINAL)
        .exclude(project__customer__status__in=["Archived", "Do Not Engage"])
        .exclude(project__status__in=["Cancelled", "Completed"])
    )
    at = now()
    active = rows.filter(state__in=["Ready", "In progress"], config__party="Operator").exclude(
        project__status="On hold"
    )
    urgent = active.filter(Q(deadline__lte=at + timedelta(minutes=1)) | Q(config__priority="Critical"))

    def top(qs):
        return [
            task_data(t, at)
            for t in qs.select_related(
                "project__customer", "signal__actor", "recipe", "service"
            ).order_by("deadline", "created")[:6]
        ]

    return dict(
        urgent=top(urgent),
        ready=top(active.exclude(id__in=urgent.values("pk"))),
        waiting=top(rows.exclude(id__in=active.values("pk"))),
    )
