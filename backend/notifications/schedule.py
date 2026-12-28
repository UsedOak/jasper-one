"""Notification generation hooks and the bounded scheduler pass.

Task-ready and escalation notices are created inside the source transaction.
The existing process_workflows run calls the bounded pass for reminder and
overdue notices and to repair missed source resolutions. Nothing here sends
network requests or changes source work.
"""

from datetime import UTC, timedelta

from configuration import calendar as business_calendar
from django.utils.timezone import now
from workflows import rules as R

from .alerts import customer_restriction, task_lane
from .center import eligible_accounts, emit, reconcile_notifications
from .models import Notification
from .preferences import view as preference_view

MAX_PASS_TASKS = 500
MAX_PASS_CREDENTIALS = 500
CREDENTIAL_ADVANCE_DAYS = 30


def _accounts():
    return list(eligible_accounts())


def _task_open(task):
    if task.state in R.FINAL:
        return False
    if task.project_id:
        project = task.project
        if project.archived or project.status in ("Completed", "Cancelled"):
            return False
        if customer_restriction(project.customer):
            return False
    elif task.service_id:
        service = task.service
        if service.archived:
            return False
        if service.kind != "intake" and service.status in (
            "Resolved",
            "Closed",
            "Cancelled",
        ):
            return False
        if service.kind == "intake" and service.status == "Dismissed":
            return False
        if service.customer_id and customer_restriction(service.customer):
            return False
    else:
        return False
    return True


def _task_held(task):
    return bool(
        task.state == "On hold"
        or (task.project_id and task.project.status == "On hold")
        or (task.service_id and task.service.status == "On Hold")
    )


def task_runnable(task):
    """Shared source eligibility for reminders and escalation."""
    return _task_open(task) and not _task_held(task)


def _title(task):
    title = (
        task.config.get("title", "Work item") if isinstance(task.config, dict) else ""
    )
    if not isinstance(title, str) or not title.strip():
        title = "Work item"
    return title.strip()[:160]


def _reference(task):
    target = task.project if task.project_id else task.service
    code = getattr(target, "code", "") if target is not None else ""
    return str(code or "")[:32]


def _target(task):
    if task.project_id:
        return f"/projects/{task.project_id}"
    if task.service_id:
        return f"/service/{task.service_id}"
    return ""


def _priority(task):
    value = (
        task.config.get("priority", "Standard")
        if isinstance(task.config, dict)
        else "Standard"
    )
    return value if value in R.PRIORITIES else "Standard"


def _emit(task, accounts, kind, dedupe_key, actor=None):
    if not accounts:
        return []
    actor = actor or task.signal.actor
    return emit(
        kind=kind,
        priority=_priority(task),
        source_type="task",
        source_id=task.pk,
        subject=_title(task),
        reference=_reference(task),
        target=_target(task),
        source_version=task.version,
        dedupe_key=dedupe_key,
        accounts=accounts,
        actor=actor,
    )


def _manual_followup(task):
    return task.recipe_id is None and task.service_id is not None


def task_ready(task, actor=None):
    """Create one ready notice when a task becomes eligible operator work."""
    if task.state not in ("Ready", "In progress"):
        return []
    if task.config.get("type") != "Action":
        return []
    if not task_runnable(task):
        return []
    lane, _reason, _restricted, _hold = task_lane(task)
    if lane != "actionable":
        return []
    if _manual_followup(task):
        accounts = [
            account
            for account in _accounts()
            if preference_view(account)["categories"]["service_followups"]
        ]
        return _emit(
            task,
            accounts,
            "service_followup",
            f"service_followup:{task.pk}",
            actor,
        )
    if task.config.get("notify") is not True:
        return []
    return _emit(task, _accounts(), "task_ready", f"task_ready:{task.pk}", actor)


def task_escalated(task, actor=None):
    """Create one escalation notice per opted-in eligible account."""
    if not task_runnable(task):
        return []
    accounts = [
        account for account in _accounts() if preference_view(account)["escalations"]
    ]
    return _emit(
        task,
        accounts,
        "work_escalated",
        f"work_escalated:{task.pk}",
        actor,
    )


def _deadline_key(deadline):
    aware = deadline
    if aware.tzinfo is None:
        aware = aware.replace(tzinfo=UTC)
    return aware.astimezone(UTC).strftime("%Y%m%dT%H%M%S%f")


def _observed_at(task):
    """When the current task deadline was observed, including later edits."""
    observed = task.activated or task.created
    from workflows.models import Log

    rows = (
        Log.objects.filter(
            subject=task.pk,
            action__in=("workflow.changed", "workflow.revised", "workflow.activated"),
        )
        .order_by("-created")
        .values_list("created", "changes")[:10]
    )
    for created, changes in rows:
        if not isinstance(changes, dict):
            continue
        before = (
            changes.get("before") if isinstance(changes.get("before"), dict) else {}
        )
        after = changes.get("after") if isinstance(changes.get("after"), dict) else {}
        if before.get("deadline") != after.get("deadline"):
            observed = max(observed, created)
            break
    return observed


def _existing_reminder_offsets(task, account, token):
    prefix = f"reminder:{task.pk}:{token}:"
    offsets = []
    for key in Notification.objects.filter(
        account=account,
        source_type="task",
        source_id=task.pk,
        kind="reminder",
        dedupe_key__startswith=prefix,
    ).values_list("dedupe_key", flat=True):
        tail = key.rsplit(":", 1)[-1]
        if tail.isdigit():
            offsets.append(int(tail))
    return offsets


def _schedule_account(task, account, preferences, at, actor=None):
    if task.deadline is None:
        return []
    token = _deadline_key(task.deadline)
    if at > task.deadline:
        return _emit(
            task,
            [account],
            "overdue",
            f"overdue:{task.pk}:{token}",
            actor,
        )
    observed = _observed_at(task)
    existing = _existing_reminder_offsets(task, account, token)
    nearest_existing = min(existing) if existing else None
    due = []
    for offset in preferences["reminders"]:
        moment = task.deadline - timedelta(minutes=offset)
        if moment < observed:
            continue
        if at >= moment:
            due.append(offset)
    candidates = [
        offset
        for offset in sorted(due)
        if nearest_existing is None or offset < nearest_existing
    ]
    if not candidates:
        return []
    offset = candidates[0]
    return _emit(
        task,
        [account],
        "reminder",
        f"reminder:{task.pk}:{token}:{offset}",
        actor,
    )


def _schedule_credentials(accounts, at, actor=None, limit=MAX_PASS_CREDENTIALS):
    """Emit one 30-day and one expired notice per active credential expiry."""
    from credentials.models import Entry

    if not accounts:
        return
    day = at.astimezone(business_calendar.zone()).date()
    horizon = day + timedelta(days=CREDENTIAL_ADVANCE_DAYS)
    entries = (
        Entry.objects.select_related("customer__retirement").defer("sealed")
        .filter(archived=False, expiry__isnull=False, expiry__lte=horizon)
        .order_by("expiry", "created", "pk")
    )
    for entry in entries.iterator(chunk_size=max(1, min(int(limit), 1000))):
        if customer_restriction(entry.customer):
            continue
        token = entry.expiry.strftime("%Y%m%d")
        if entry.expiry < day:
            suffix = "expired"
            subject = f"Credential for {entry.customer.name} expired {entry.expiry.isoformat()}"
        else:
            suffix = "30d"
            subject = f"Credential for {entry.customer.name} expires {entry.expiry.isoformat()}"
        emit(
            kind="vault_expiry",
            priority="Standard",
            source_type="credential",
            source_id=entry.pk,
            subject=subject[:160],
            reference=entry.expiry.isoformat(),
            target="/vault",
            source_version=entry.version,
            dedupe_key=f"vault_expiry:{entry.pk}:{token}:{suffix}",
            accounts=accounts,
            actor=actor,
        )


def run_notification_pass(at=None, actor=None, limit=MAX_PASS_TASKS):
    """Traverse open work in bounded fetches so earlier rows cannot starve later ones."""
    from workflows.models import Task

    at = at or now()
    limit = max(1, min(int(limit), 1000))
    accounts = _accounts()
    prefs = {account.pk: preference_view(account) for account in accounts}
    tasks = (
        Task.objects.select_related(
            "project__customer__retirement", "service__customer__retirement", "recipe", "signal__actor"
        )
        .filter(deadline__isnull=False)
        .exclude(state__in=R.FINAL)
        .order_by("deadline", "created", "pk")
    )
    for task in tasks.iterator(chunk_size=limit):
        if not isinstance(task.config, dict) or task.config.get("type") != "Action":
            continue
        if not task_runnable(task):
            continue
        if _manual_followup(task):
            recipients = [
                account
                for account in accounts
                if prefs[account.pk]["categories"]["service_followups"]
            ]
        elif task.config.get("notify") is True:
            recipients = accounts
        else:
            continue
        for account in recipients:
            _schedule_account(task, account, prefs[account.pk], at, actor)
    _schedule_credentials(accounts, at, actor)
    from projects.renewals import run
    run(at, limit)
    reconcile_notifications(actor=actor, at=at, limit=limit)
    return True
