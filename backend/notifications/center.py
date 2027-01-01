"""Personal notification center: own-inbox list, search, read state and source resolution.

Notifications carry safe subjects and server-issued links only. Reading or
dismissing changes personal state; it never completes or edits source work.
"""

import re
from uuid import UUID

from django.db import IntegrityError, transaction
from django.db.models import Case, Q, When
from django.shortcuts import get_object_or_404
from django.utils.timezone import now
from foundation.ledger import record_history
from foundation.policy import PersonalAccess, can_use_vault, expect_version
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import JSONParser
from rest_framework.response import Response
from workflows import rules as R

from .alerts import customer_restriction, task_lane, task_urgency
from .models import (
    NOTIFICATION_KINDS,
    NOTIFICATION_RESOLUTIONS,
    NOTIFICATION_SOURCE_TYPES,
    Notification,
    NotificationLog,
    PushDelivery,
)

PAGE_SIZE = 24
VIEWS = ("open", "unread", "all", "resolved", "dismissed")
KIND_LABELS = {
    "task_ready": "Task ready",
    "reminder": "Reminder",
    "overdue": "Overdue",
    "work_escalated": "Work escalated",
    "service_followup": "Service follow-up",
    "correspondence": "New correspondence",
    "vault_expiry": "Credential expiry",
    "backup_health": "Backup health",
    "test": "Test notification",
}
RESOLUTION_LABELS = {
    "source_closed": "Source closed",
    "source_cancelled": "Source cancelled",
    "source_skipped": "Source skipped",
    "condition_cleared": "Condition ended",
    "deadline_changed": "Deadline changed",
    "restricted": "Restricted",
}
DELIVERY_LABELS = {
    "queued": "Queued",
    "sent": "Sent",
    "failed": "Failed",
    "cancelled": "Cancelled",
}
FAILURE_LABELS = {
    "network": "Network error",
    "rate_limited": "Rate limited",
    "provider_error": "Push service error",
    "rejected": "Rejected",
    "expired": "Expired",
}
FAILURE_GUIDANCE = {
    "network": "The connection failed. Check the network and retry later.",
    "rate_limited": "The push service rate limited this device. Retry later.",
    "provider_error": "The push service returned an error. Retry later.",
    "rejected": "The push service rejected this device. Register it again.",
    "expired": "This subscription expired. Register the device again.",
}
ALLOWED_PATH = re.compile(
    r"^/(?:projects/[0-9a-f-]{36}|service/[0-9a-f-]{36}"
    r"|(?:projects/)?websites/[0-9a-f-]{36}\?decision=[0-9a-f-]{36}"
    r"|correspondence\?inbox=(?:linked|open)&message=[0-9a-f-]{36}"
    r"|vault|admin/recovery"
    r"|customers/[0-9a-f-]{36}\?tab=opportunities#[0-9a-f-]{36})$"
)


def _check(condition, message):
    if not condition:
        raise ValidationError({"detail": message})


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _safe_text(value, limit, label, required=False):
    _require(
        isinstance(value, str)
        and len(value) <= limit
        and "\x00" not in value
        and (not required or bool(value.strip())),
        f"Invalid {label}.",
    )
    return value.strip()


def _valid_target(value):
    return (
        isinstance(value, str)
        and 0 < len(value.strip()) <= 200
        and "\x00" not in value
        and value.strip().startswith("/")
        and not value.strip().startswith("//")
        and "://" not in value
        and "\\" not in value
    )


def _blocked(label, reason):
    return {"label": label, "url": "", "blocked": True, "reason": reason}


def _log(actor, action, row, status):
    record_history(
        NotificationLog,
        actor=actor,
        action=action,
        subject=row.pk,
        metadata={
            "kind": row.kind,
            "priority": row.priority,
            "status": status,
            "source_type": row.source_type,
            "source_id": str(row.source_id),
        },
    )


def _eligible_accounts():
    from core.models import Account

    return (
        Account.objects.select_related("user")
        .filter(retired=False, required=False, user__is_active=True)
        .filter(
            Q(user__is_superuser=True, user__is_staff=True)
            | Q(user__is_superuser=False, user__is_staff=False)
        )
    )


def eligible_accounts():
    return _eligible_accounts()


def emit(
    *,
    kind,
    priority,
    source_type,
    source_id,
    subject,
    reference="",
    target="",
    source_version=None,
    dedupe_key,
    accounts=None,
    actor=None,
    internal_only=False,
):
    """Server-only creation helper. Never accepts client recipients or targets."""
    _require(kind in NOTIFICATION_KINDS, "Invalid notification kind.")
    _require(priority in R.PRIORITIES, "Invalid notification priority.")
    _require(source_type in NOTIFICATION_SOURCE_TYPES, "Invalid source type.")
    try:
        source = UUID(str(source_id))
    except (ValueError, TypeError, AttributeError):
        raise ValueError("Invalid source identifier.") from None
    subject = _safe_text(subject, 160, "subject", required=True)
    reference = _safe_text(reference, 32, "reference")
    if source_type == "test":
        _require(target == "", "Invalid notification target.")
    else:
        _require(_valid_target(target), "Invalid notification target.")
    target = target.strip()
    dedupe_key = _safe_text(dedupe_key, 240, "dedupe key", required=True)
    _require(
        source_version is None or (type(source_version) is int and source_version > 0),
        "Invalid source version.",
    )
    if accounts is None:
        recipients = list(_eligible_accounts())
    else:
        from core.models import Account

        keys = []
        for item in accounts:
            if isinstance(item, Account):
                keys.append(item.pk)
            else:
                try:
                    keys.append(UUID(str(item)))
                except (ValueError, TypeError, AttributeError):
                    raise ValueError("Invalid notification recipient.") from None
        recipients = [
            account
            for account in Account.objects.select_related("user").filter(pk__in=keys)
            if not account.retired
            and not account.required
            and account.user.is_active
            and account.user.is_staff == account.user.is_superuser
        ]
    created = []
    for account in recipients:
        if source_type == "platform" and not account.user.is_superuser:
            continue
        if source_type == "credential" and not can_use_vault(account.user):
            continue
        try:
            with transaction.atomic():
                from .preferences import push_gate
                row, made = Notification.objects.get_or_create(
                    account=account,
                    dedupe_key=dedupe_key,
                    defaults={
                        "push_gate": "Internal only" if internal_only else push_gate(account,kind,priority),
                        "kind": kind,
                        "priority": priority,
                        "source_type": source_type,
                        "source_id": source,
                        "subject": subject,
                        "reference": reference,
                        "target": target,
                        "source_version": source_version,
                    },
                )
        except IntegrityError:
            row = Notification.objects.filter(
                account=account, dedupe_key=dedupe_key
            ).first()
            made = False
        if made:
            _log(actor, "notification.created", row, "created")
            from .preferences import queue_deliveries

            if not internal_only:
                queue_deliveries(row)
            created.append(row)
    return created


def _cancel_queued(notification_ids):
    ids = list(notification_ids)
    if not ids:
        return 0
    queued = list(
        PushDelivery.objects.filter(
            notification_id__in=ids, status="queued"
        ).values_list("pk", flat=True)
    )
    if not queued:
        return 0
    return PushDelivery.objects.filter(pk__in=queued, status="queued").update(
        status="cancelled", next_attempt=None, lease_owner=None, lease_expires=None
    )


def _resolve_rows(rows, code, actor=None, at=None):
    _require(code in NOTIFICATION_RESOLUTIONS, "Invalid resolution code.")
    at = at or now()
    changed = 0
    for row in list(rows.filter(resolved_at__isnull=True)):
        row.resolved_at = at
        row.resolution = code
        row.version += 1
        row.save(update_fields=["resolved_at", "resolution", "version"])
        _cancel_queued([row.pk])
        _log(actor, "notification.resolved", row, code)
        changed += 1
    return changed


def task_changed(task, actor, before):
    """Resolve notifications after a task state save inside the same transaction."""
    if task.state in R.FINAL:
        code = {
            "Completed": "source_closed",
            "Cancelled": "source_cancelled",
            "Skipped": "source_skipped",
        }[task.state]
        _resolve_rows(
            Notification.objects.filter(source_type="task", source_id=task.pk),
            code,
            actor,
        )
        return
    if isinstance(before, dict) and before.get("deadline") != task.deadline:
        _resolve_rows(
            Notification.objects.filter(
                source_type="task",
                source_id=task.pk,
                kind__in=("reminder", "overdue"),
            ),
            "deadline_changed",
            actor,
        )
    from .schedule import task_ready

    task_ready(task, actor)


def service_changed(record, actor):
    """Resolve linked notifications after a Service record change."""
    from workflows.models import Task

    tasks = Task.objects.filter(service_id=record.pk).values_list("pk", flat=True)
    rows = Notification.objects.filter(
        Q(source_type="service", source_id=record.pk)
        | Q(source_type="task", source_id__in=list(tasks))
    )
    if record.archived:
        _resolve_rows(rows, "condition_cleared", actor)
    elif record.status in ("Resolved", "Closed"):
        _resolve_rows(rows, "source_closed", actor)
    elif record.status == "Cancelled":
        _resolve_rows(rows, "source_cancelled", actor)
    elif record.kind == "intake" and record.status == "Dismissed":
        _resolve_rows(rows, "condition_cleared", actor)
    elif record.customer_id:
        from customers.models import Customer

        customer = Customer.objects.filter(pk=record.customer_id).first()
        if customer is not None and customer_restriction(customer):
            _resolve_rows(rows, "restricted", actor)


def project_changed(project, actor=None, before=None, after=None):
    """Resolve task notifications when the project closes, archives or resumes."""
    from workflows.models import Task

    task_ids = list(
        Task.objects.filter(project_id=project.pk).values_list("pk", flat=True)
    )
    if not task_ids:
        return 0
    rows = Notification.objects.filter(source_type="task", source_id__in=task_ids)
    if project.status == "Cancelled":
        return _resolve_rows(rows, "source_cancelled", actor)
    if project.archived or project.status == "Completed":
        return _resolve_rows(rows, "source_closed", actor)
    if project.customer_id:
        from customers.models import Customer

        customer = Customer.objects.filter(pk=project.customer_id).first()
        if customer is not None and customer_restriction(customer):
            return _resolve_rows(rows, "restricted", actor)
    if (
        isinstance(before, dict)
        and isinstance(after, dict)
        and before.get("status") == "On hold"
        and after.get("status") not in ("On hold", "Completed", "Cancelled")
    ):
        from .schedule import task_ready

        tasks = Task.objects.select_related(
            "project__customer", "service__customer", "signal__actor", "recipe"
        ).filter(project_id=project.pk, state__in=("Ready", "In progress"))
        for task in tasks:
            task_ready(task, actor)
    return 0


def restrict_customer(customer, actor=None):
    """Resolve open notifications linked to a restricted or archived customer."""
    from credentials.models import Entry as CredentialEntry
    from customers.models import Opportunity
    from service.models import Record as ServiceRecord
    from workflows.models import Task

    tasks = list(
        Task.objects.filter(
            Q(project__customer_id=customer.pk) | Q(service__customer_id=customer.pk)
        ).values_list("pk", flat=True)
    )
    services = list(
        ServiceRecord.objects.filter(customer_id=customer.pk).values_list(
            "pk", flat=True
        )
    )
    opportunities = list(
        Opportunity.objects.filter(customer_id=customer.pk).values_list("pk", flat=True)
    )
    credentials = list(
        CredentialEntry.objects.filter(customer_id=customer.pk).values_list(
            "pk", flat=True
        )
    )
    from projects.models import RenewalDecision
    renewals = RenewalDecision.objects.filter(
        Q(coverage__site__customer=customer) |
        Q(coverage=None,service__coverage__site__customer=customer,service__coverage__ended=None)
    ).values("pk")
    from configuration.calendar import today
    RenewalDecision.objects.filter(pk__in=renewals, follow_up__isnull=False).exclude(
        state="Resolved").update(next_check=today())
    rows = Notification.objects.filter(resolved_at__isnull=True).filter(
        Q(source_type="renewal", source_id__in=renewals)
        | Q(source_type="correspondence", source_id__in=customer.inboxitem_set.values("pk"))
        | Q(source_type="task", source_id__in=tasks)
        | Q(source_type="service", source_id__in=services)
        | Q(source_type="website", source_id__in=opportunities)
        | Q(source_type="credential", source_id__in=credentials)
    )
    return _resolve_rows(rows, "restricted", actor)


def resolve_credential_notifications(entry_id, code, actor=None):
    """Resolve open credential reminders after archive or expiry change."""
    return _resolve_rows(
        Notification.objects.filter(
            source_type="credential", source_id=entry_id, resolved_at__isnull=True
        ),
        code,
        actor=actor,
    )


def reconcile_notifications(actor=None, at=None, limit=500):
    """Repair missed source resolutions from the current shared projections."""
    changed = {}
    rows = Notification.objects.filter(resolved_at__isnull=True).order_by("created", "pk")
    for row in rows.iterator(chunk_size=max(1, min(limit, 1000))):
        state = source_state(row, at)
        code = state.get("resolution", "")
        if not code:
            continue
        count = _resolve_rows(
            Notification.objects.filter(pk=row.pk, resolved_at__isnull=True),
            code,
            actor,
            at,
        )
        if count:
            changed[code] = changed.get(code, 0) + count
    return changed


def _task_state(source_id, notification, at):
    from workflows.models import Task

    task = (
        Task.objects.select_related(
            "project__customer", "service__customer", "signal__actor", "recipe"
        )
        .filter(pk=source_id)
        .first()
    )
    if task is None:
        reason = "The source record is no longer available."
        return {
            "resolution": "condition_cleared",
            "reason": reason,
            "nextAction": _blocked("Unavailable", reason),
            "state": "Unavailable",
            "timing": "No source",
            "urgency": "",
        }
    if task.project_id:
        project = task.project
        if project.archived or project.status in ("Completed", "Cancelled"):
            code = (
                "source_cancelled" if project.status == "Cancelled" else "source_closed"
            )
            reason = (
                "The project is archived."
                if project.archived
                else f"The project is {project.status.lower()}."
            )
            return {
                "resolution": code,
                "reason": reason,
                "nextAction": _blocked("Unavailable", reason),
                "state": task.state,
                "timing": "Closed source",
                "urgency": "",
            }
    elif task.service_id:
        service = task.service
        if service.archived or service.status in (
            "Resolved",
            "Closed",
            "Cancelled",
        ):
            code = (
                "source_cancelled" if service.status == "Cancelled" else "source_closed"
            )
            reason = (
                "The service record is archived."
                if service.archived
                else f"The service record is {service.status.lower()}."
            )
            return {
                "resolution": code,
                "reason": reason,
                "nextAction": _blocked("Unavailable", reason),
                "state": task.state,
                "timing": "Closed source",
                "urgency": "",
            }
    if task.state in R.FINAL:
        code = {
            "Completed": "source_closed",
            "Cancelled": "source_cancelled",
            "Skipped": "source_skipped",
        }[task.state]
        reason = f"The action is {task.state.lower()}."
        return {
            "resolution": code,
            "reason": reason,
            "nextAction": _blocked("Unavailable", reason),
            "state": task.state,
            "timing": "Closed source",
            "urgency": "",
        }
    from workflows.engine import task_data

    data = task_data(task, at)
    timing = data["timing"]
    action = data["nextAction"]
    urgency = task_urgency(task, at, timing)
    lane, reason, restricted, _hold = task_lane(task)
    if restricted:
        return {
            "resolution": "restricted",
            "reason": restricted,
            "nextAction": _blocked("Unavailable", restricted),
            "state": task.state,
            "timing": timing,
            "urgency": urgency,
        }
    if lane != "actionable":
        label = action.get("label", "Unavailable") if action else "Unavailable"
        if label in ("Complete action", "Open action"):
            label = "Unavailable"
        why = (
            reason
            or (action.get("reason", "") if action else "")
            or "No permitted action is available."
        )
        return {
            "reason": why,
            "nextAction": _blocked(label, why),
            "state": task.state,
            "timing": timing,
            "urgency": urgency,
        }
    if not action or action.get("blocked") or not _valid_path(action.get("url")):
        why = (action or {}).get("reason") or "No permitted action is available."
        return {
            "reason": why,
            "nextAction": _blocked((action or {}).get("label", "Unavailable"), why),
            "state": task.state,
            "timing": timing,
            "urgency": urgency,
        }
    return {
        "nextAction": {
            "label": action["label"],
            "url": action["url"],
            "blocked": False,
            "reason": "",
        },
        "state": task.state,
        "timing": timing,
        "urgency": urgency,
    }


def _service_state(source_id, notification, at):
    from service.models import Record as ServiceRecord

    record = (
        ServiceRecord.objects.select_related("customer").filter(pk=source_id).first()
    )
    if record is None:
        reason = "The source record is no longer available."
        return {
            "resolution": "condition_cleared",
            "reason": reason,
            "nextAction": _blocked("Unavailable", reason),
            "state": "Unavailable",
            "timing": "No source",
            "urgency": "",
        }
    if record.archived:
        reason = "The service record is archived."
        return {
            "resolution": "condition_cleared",
            "reason": reason,
            "nextAction": _blocked("Unavailable", reason),
            "state": record.status,
            "timing": "Archived",
            "urgency": "",
        }
    if record.kind != "intake":
        if record.status in ("Resolved", "Closed"):
            reason = f"The service record is {record.status.lower()}."
            return {
                "resolution": "source_closed",
                "reason": reason,
                "nextAction": _blocked("Unavailable", reason),
                "state": record.status,
                "timing": record.status,
                "urgency": "",
            }
        if record.status == "Cancelled":
            reason = "The service record is cancelled."
            return {
                "resolution": "source_cancelled",
                "reason": reason,
                "nextAction": _blocked("Unavailable", reason),
                "state": record.status,
                "timing": record.status,
                "urgency": "",
            }
    elif record.status == "Dismissed":
        reason = "The request was dismissed."
        return {
            "resolution": "condition_cleared",
            "reason": reason,
            "nextAction": _blocked("Unavailable", reason),
            "state": record.status,
            "timing": record.status,
            "urgency": "",
        }
    urgency = []
    if record.priority == "Critical":
        urgency.append("Critical priority")
    if notification.kind == "overdue":
        urgency.append("Overdue")
    if notification.kind == "work_escalated":
        urgency.append("Escalation fired")
    text = " · ".join(urgency)
    restricted = customer_restriction(record.customer)
    if restricted:
        return {
            "resolution": "restricted",
            "reason": restricted,
            "nextAction": _blocked("Unavailable", restricted),
            "state": record.status,
            "timing": record.status,
            "urgency": text,
        }
    url = f"/service/{record.pk}"
    if not _valid_path(url):
        reason = "No permitted action is available."
        return {
            "reason": reason,
            "nextAction": _blocked("Unavailable", reason),
            "state": record.status,
            "timing": record.status,
            "urgency": text,
        }
    return {
        "nextAction": {
            "label": "Open service record",
            "url": url,
            "blocked": False,
            "reason": "",
        },
        "state": record.status,
        "timing": record.status,
        "urgency": text,
    }


def _website_state(source_id, notification, at):
    from core.kickoff import FRESH, READY, RELEASED, SYNTHETIC
    from core.models import WebsiteGate
    from customers.models import Opportunity

    opportunity = (
        Opportunity.objects.select_related("customer").filter(pk=source_id).first()
    )
    if opportunity is None or opportunity.archived:
        reason = "The website verification item is no longer active."
        return {
            "resolution": "condition_cleared",
            "reason": reason,
            "nextAction": _blocked("Unavailable", reason),
            "state": "Unavailable",
            "timing": "No source",
            "urgency": "",
        }
    gate = WebsiteGate.objects.filter(opportunity=opportunity).first()
    restricted = customer_restriction(opportunity.customer)
    if restricted:
        return {
            "resolution": "restricted",
            "reason": restricted,
            "nextAction": _blocked("Unavailable", restricted),
            "state": gate.state if gate else opportunity.stage,
            "timing": gate.state if gate else opportunity.stage,
            "urgency": gate.state if gate else "",
        }
    if gate is None:
        reason = "The website verification item is no longer active."
        return {
            "resolution": "condition_cleared",
            "reason": reason,
            "nextAction": _blocked("Unavailable", reason),
            "state": opportunity.stage,
            "timing": opportunity.stage,
            "urgency": "",
        }
    if (
        gate.state in (RELEASED, SYNTHETIC)
        and gate.observed is not None
        and gate.observed >= at - FRESH
    ):
        reason = "Website verification is complete."
        return {
            "resolution": "condition_cleared",
            "reason": reason,
            "nextAction": _blocked("Unavailable", reason),
            "state": gate.state,
            "timing": gate.state,
            "urgency": "",
        }
    state = (
        "Refresh verification before release"
        if gate.state in (READY, RELEASED, SYNTHETIC)
        and gate.observed is not None
        and gate.observed < at - FRESH
        else gate.state
    )
    url = f"/customers/{opportunity.customer_id}?tab=opportunities#{opportunity.pk}"
    if not _valid_path(url):
        reason = "No permitted action is available."
        return {
            "reason": reason,
            "nextAction": _blocked("Unavailable", reason),
            "state": gate.state,
            "timing": state,
            "urgency": state,
        }
    return {
        "nextAction": {
            "label": "Review website verification",
            "url": url,
            "blocked": False,
            "reason": "",
        },
        "state": gate.state,
        "timing": state,
        "urgency": state,
    }


def _credential_state(source_id, notification, at):
    from configuration import calendar as business_calendar
    from credentials.models import Entry

    entry = Entry.objects.select_related("customer").filter(pk=source_id).first()
    if entry is None:
        reason = "The credential is no longer available."
        return {
            "resolution": "condition_cleared",
            "reason": reason,
            "nextAction": _blocked("Unavailable", reason),
            "state": "Unavailable",
            "timing": "",
            "urgency": "",
        }
    if entry.archived:
        reason = "The credential is archived."
        return {
            "resolution": "source_closed",
            "reason": reason,
            "nextAction": _blocked("Unavailable", reason),
            "state": "Archived",
            "timing": "",
            "urgency": "",
        }
    restricted = customer_restriction(entry.customer)
    if restricted:
        return {
            "resolution": "restricted",
            "reason": restricted,
            "nextAction": _blocked("Unavailable", restricted),
            "state": "Restricted",
            "timing": "",
            "urgency": "",
        }
    expiry = entry.expiry.isoformat() if entry.expiry else ""
    if notification.reference != expiry:
        reason = "The credential expiry date changed."
        return {
            "resolution": "deadline_changed",
            "reason": reason,
            "nextAction": _blocked("Unavailable", reason),
            "state": "Changed",
            "timing": "",
            "urgency": "",
        }
    day = at.astimezone(business_calendar.zone()).date()
    state, timing, urgency = "Current", "", ""
    if entry.expiry is not None:
        if entry.expiry < day:
            days = (day - entry.expiry).days
            suffix = "" if days == 1 else "s"
            state = "Expired"
            timing = f"Expired {days} day{suffix} ago"
            urgency = "Expired"
        else:
            days = (entry.expiry - day).days
            suffix = "" if days == 1 else "s"
            timing = f"Expires in {days} day{suffix}"
            if days <= 30:
                state = "Due soon"
                urgency = "Credential expiry"
    return {
        "nextAction": {
            "label": "Open credential vault",
            "url": "/vault",
            "blocked": False,
            "reason": "",
        },
        "state": state,
        "timing": timing,
        "urgency": urgency,
    }


def _valid_path(value):
    return isinstance(value, str) and bool(ALLOWED_PATH.fullmatch(value))


def source_state(notification, at=None):
    """Current shared source projection for one notification. Never mutates."""
    at = at or now()
    if notification.source_type == "correspondence":
        from core.correspondence import notification_state
        return notification_state(notification)
    if notification.source_type == "renewal":
        from projects.renewals import delivery_state
        return delivery_state(notification, at)
    if notification.source_type == "platform":
        from core.models import Observation
        restored = Observation.objects.filter(name="backup",status="verified",success__gt=notification.created).exists()
        return dict(resolution="condition_cleared" if restored else "",reason="",
                    state="Recovered" if restored else "Review required",timing="",urgency="",
                    nextAction=dict(label="Backup and recovery",url="/admin/recovery",blocked=False,reason=""))
    if notification.source_type == "test":
        reason = "This is a test notification. It does not link to work."
        return {
            "resolution": "",
            "reason": reason,
            "nextAction": _blocked("Test notification", reason),
            "state": "Test",
            "timing": "",
            "urgency": "",
        }
    if notification.source_type == "task":
        return _task_state(notification.source_id, notification, at)
    if notification.source_type == "service":
        return _service_state(notification.source_id, notification, at)
    if notification.source_type == "credential":
        return _credential_state(notification.source_id, notification, at)
    return _website_state(notification.source_id, notification, at)


def _delivery_guidance(delivery):
    if delivery.status == "queued":
        return (
            "Queued for a later delivery run when permitted by the delivery "
            "window. Sent means the push service accepted it."
        )
    if delivery.status == "sent":
        return (
            "The push service accepted this message. It does not prove the "
            "device showed it."
        )
    if delivery.status == "failed":
        return FAILURE_GUIDANCE.get(
            delivery.failure,
            "Delivery failed. Check the device and register it again if needed.",
        )
    return "Cancelled because the notification was read, dismissed or resolved."


def _delivery_summary(rows):
    rows = list(rows)
    if not rows:
        return {"summary": "In-app only", "devices": []}
    counts = {name: 0 for name in DELIVERY_LABELS}
    devices = []
    for delivery in rows:
        counts[delivery.status] = counts.get(delivery.status, 0) + 1
        devices.append(
            {
                "label": delivery.subscription.label,
                "status": delivery.status,
                "statusLabel": DELIVERY_LABELS[delivery.status],
                "failure": delivery.failure,
                "failureLabel": FAILURE_LABELS.get(delivery.failure, ""),
                "guidance": _delivery_guidance(delivery),
            }
        )
    parts = []
    if counts["sent"]:
        parts.append(
            f"Sent to {counts['sent']} device{'s' if counts['sent'] != 1 else ''}"
        )
    if counts["queued"]:
        parts.append(
            f"Queued on {counts['queued']} device{'s' if counts['queued'] != 1 else ''}"
        )
    if counts["failed"]:
        parts.append(
            f"Failed on {counts['failed']} device{'s' if counts['failed'] != 1 else ''}"
        )
    if counts["cancelled"]:
        parts.append(
            f"Cancelled on {counts['cancelled']} "
            f"device{'s' if counts['cancelled'] != 1 else ''}"
        )
    return {"summary": " · ".join(parts), "devices": devices}


def _delivery_rows(ids):
    grouped = {key: [] for key in ids}
    if not ids:
        return grouped
    rows = (
        PushDelivery.objects.filter(notification_id__in=ids)
        .select_related("subscription")
        .order_by("subscription__label", "id")
    )
    for row in rows:
        grouped.setdefault(row.notification_id, []).append(row)
    return grouped


def serialize(notification, deliveries=None):
    state = source_state(notification)
    if deliveries is None:
        deliveries = list(
            PushDelivery.objects.filter(notification=notification).select_related(
                "subscription"
            )
        )
    resolved = notification.resolved_at is not None
    if resolved:
        label = RESOLUTION_LABELS.get(notification.resolution, "Resolved")
        next_action = _blocked("Resolved", f"Resolved because {label.lower()}.")
    else:
        next_action = state.get("nextAction") or _blocked(
            "Unavailable", "No permitted action is available."
        )
        if not next_action.get("blocked") and not _valid_path(next_action.get("url")):
            next_action = _blocked(
                next_action.get("label", "Unavailable"),
                "No permitted action is available.",
            )
    return {
        "id": str(notification.pk),
        "kind": notification.kind,
        "kindLabel": KIND_LABELS[notification.kind],
        "priority": notification.priority,
        "subject": notification.subject,
        "reference": notification.reference,
        "sourceType": notification.source_type,
        "sourceId": str(notification.source_id),
        "created": notification.created,
        "read": notification.read_at is not None,
        "readAt": notification.read_at,
        "dismissed": notification.dismissed_at is not None,
        "dismissedAt": notification.dismissed_at,
        "resolved": resolved,
        "resolvedAt": notification.resolved_at,
        "resolution": notification.resolution if resolved else "",
        "resolutionLabel": (
            RESOLUTION_LABELS.get(notification.resolution, "") if resolved else ""
        ),
        "state": state.get("state", ""),
        "timing": state.get("timing", ""),
        "urgency": state.get("urgency", ""),
        "reason": state.get("reason", ""),
        "nextAction": next_action,
        "version": notification.version,
        "delivery": _delivery_summary(deliveries),
    }


def _account_notifications(account):
    rows = Notification.objects.filter(account=account)
    if not account.user.is_superuser:
        rows = rows.exclude(source_type="platform")
    return rows if can_use_vault(account.user) else rows.exclude(source_type="credential")


def _counts(account):
    rows = _account_notifications(account)
    return {
        "open": rows.filter(
            resolved_at__isnull=True, dismissed_at__isnull=True
        ).count(),
        "unread": rows.filter(
            resolved_at__isnull=True,
            dismissed_at__isnull=True,
            read_at__isnull=True,
        ).count(),
        "all": rows.count(),
        "resolved": rows.filter(resolved_at__isnull=False).count(),
        "dismissed": rows.filter(
            resolved_at__isnull=True, dismissed_at__isnull=False
        ).count(),
    }


def _summary(account):
    rows = _account_notifications(account)
    open_rows = rows.filter(resolved_at__isnull=True, dismissed_at__isnull=True)
    return {
        "unread": open_rows.filter(read_at__isnull=True).count(),
        "open": open_rows.count(),
        "urgent": open_rows.filter(read_at__isnull=True)
        .filter(Q(priority="Critical") | Q(kind__in=("overdue", "work_escalated")))
        .count(),
    }


def _view_queryset(rows, view):
    if view == "open":
        return rows.filter(resolved_at__isnull=True, dismissed_at__isnull=True)
    if view == "unread":
        return rows.filter(
            resolved_at__isnull=True,
            dismissed_at__isnull=True,
            read_at__isnull=True,
        )
    if view == "resolved":
        return rows.filter(resolved_at__isnull=False)
    if view == "dismissed":
        return rows.filter(resolved_at__isnull=True, dismissed_at__isnull=False)
    return rows


def _parse_query(params):
    allowed = {"q", "view", "priority", "kind", "page", "focus"}
    _check(set(params) <= allowed, "Unknown notification filter.")
    for key in params:
        _check(len(params.getlist(key)) == 1, "Send each filter once.")
    q = params.get("q", "")
    _check(
        isinstance(q, str) and len(q) <= 160 and "\x00" not in q, "Search is too long."
    )
    q = q.strip()
    view = params.get("view", "open") or "open"
    _check(view in VIEWS, "Choose a valid notification view.")
    priority = params.get("priority", "") or ""
    _check(priority == "" or priority in R.PRIORITIES, "Choose a valid priority.")
    kind = params.get("kind", "") or ""
    _check(
        kind == "" or kind in NOTIFICATION_KINDS, "Choose a valid notification kind."
    )
    page = params.get("page", "1") or "1"
    _check(
        isinstance(page, str)
        and page.isascii()
        and page.isdigit()
        and len(page) <= 6
        and int(page) > 0,
        "Invalid page.",
    )
    focus = params.get("focus", "") or ""
    if focus:
        try:
            focus = str(UUID(focus))
        except (ValueError, TypeError, AttributeError):
            raise ValidationError({"detail": "Choose a current notification."})
    return q, view, priority, kind, int(page), focus


def _search_filter(rows, q):
    if not q:
        return rows
    needle = q.casefold()
    kinds = [code for code, label in KIND_LABELS.items() if needle in label.casefold()]
    priorities = [name for name in R.PRIORITIES if needle in name.casefold()]
    match = Q(subject__icontains=q) | Q(reference__icontains=q)
    if kinds:
        match |= Q(kind__in=kinds)
    if priorities:
        match |= Q(priority__in=priorities)
    return rows.filter(match)


def listing(account, params):
    q, view, priority, kind, page, focus = _parse_query(params)
    rows = _account_notifications(account)
    counts = _counts(account)
    if focus:
        row = rows.filter(pk=UUID(focus)).first()
        items = [row] if row else []
        delivery_map = _delivery_rows([row.pk for row in items if row])
        return {
            "items": [serialize(item, delivery_map.get(item.pk, [])) for item in items],
            "page": 1,
            "pages": 1,
            "total": len(items),
            "more": False,
            "counts": counts,
            "view": view,
        }
    rows = _view_queryset(rows, view)
    if priority:
        rows = rows.filter(priority=priority)
    if kind:
        rows = rows.filter(kind=kind)
    rows = _search_filter(rows, q)
    total = rows.count()
    pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
    offset = (page - 1) * PAGE_SIZE
    # Reading an unresolved critical notice must not bury it behind routine updates.
    order = ["-created", "-id"]
    if view == "open":
        order.insert(0, Case(When(priority="Critical", then=0), default=1))
    items = list(rows.order_by(*order)[offset : offset + PAGE_SIZE])
    delivery_map = _delivery_rows([row.pk for row in items])
    return {
        "items": [serialize(row, delivery_map.get(row.pk, [])) for row in items],
        "page": page,
        "pages": pages,
        "total": total,
        "more": page < pages,
        "counts": counts,
        "view": view,
    }


@api_view(["GET"])
@permission_classes([PersonalAccess])
def notifications_summary(request):
    return Response(_summary(request.user.account))


def _parse_body(data):
    _check(isinstance(data, dict), "Expected an object.")
    action = data.get("action")
    _check(isinstance(action, str), "Choose a notification action.")
    if action == "read_all":
        _check(set(data) == {"action"}, "Unexpected notification fields.")
        return action, None, None
    _check(
        action in ("read", "dismiss", "restore"),
        "Choose a valid notification action.",
    )
    _check(
        set(data) == {"action", "id", "version"},
        "Send an action, notification id and version.",
    )
    try:
        key = UUID(str(data.get("id")))
    except (ValueError, TypeError, AttributeError):
        raise ValidationError({"detail": "Choose a current notification."})
    version = data.get("version")
    _check(
        type(version) is int and version >= 1,
        "Reload this notification and try again.",
    )
    return action, key, version


def _change(notification, action, actor, at):
    if action == "read":
        if notification.read_at is None:
            notification.read_at = at
            notification.version += 1
            notification.save(update_fields=["read_at", "version"])
            _cancel_queued([notification.pk])
            _log(actor, "notification.read", notification, "read")
    elif action == "dismiss":
        if notification.dismissed_at is None:
            notification.dismissed_at = at
            notification.version += 1
            notification.save(update_fields=["dismissed_at", "version"])
            _cancel_queued([notification.pk])
            _log(actor, "notification.dismissed", notification, "dismissed")
    else:
        if notification.dismissed_at is not None:
            notification.dismissed_at = None
            notification.version += 1
            notification.save(update_fields=["dismissed_at", "version"])
            _log(actor, "notification.restored", notification, "restored")


@api_view(["GET", "POST"])
@permission_classes([PersonalAccess])
@parser_classes([JSONParser])
@transaction.atomic
def notifications_endpoint(request):
    account = request.user.account
    if request.method == "GET":
        return Response(listing(account, request.query_params))
    action, key, version = _parse_body(request.data)
    at = now()
    if action == "read_all":
        rows = list(
            _account_notifications(account).select_for_update()
            .filter(account=account, read_at__isnull=True)
            .order_by("created")
        )
        for row in rows:
            row.read_at = at
            row.version += 1
            row.save(update_fields=["read_at", "version"])
            _log(request.user, "notification.read", row, "read")
        if rows:
            _cancel_queued([row.pk for row in rows])
        return Response({"updated": len(rows), "summary": _summary(account)})
    notification = get_object_or_404(
        _account_notifications(account).select_for_update(),
        pk=key,
        account=account,
    )
    expect_version(
        notification.version,
        version,
        "This notification changed. Reload and try again.",
    )
    _change(notification, action, request.user, at)
    delivery_map = _delivery_rows([notification.pk])
    return Response(serialize(notification, delivery_map.get(notification.pk, [])))
