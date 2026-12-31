"""Action-center alert projection and reasoned override boundary.

Alerts are derived from existing workflow tasks, website verification gates and
Service records. Overrides hide only the current condition fingerprint. They
never change the source record or act as completion.
"""

from foundation.policy import justified
import json
from uuid import NAMESPACE_URL, UUID, uuid5

from core.kickoff import FRESH, READY, RELEASED, SYNTHETIC
from core.models import WebsiteGate
from django.db import IntegrityError, transaction
from django.utils.crypto import salted_hmac
from django.utils.timezone import now
from foundation.ledger import record_history
from foundation.policy import BusinessAccess, Conflict
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from service.models import Record as ServiceRecord
from service.operations import ACTIVE as SERVICE_ACTIVE
from workflows import rules as R
from workflows.engine import task_data
from workflows.models import Task

from .models import AlertOverride, NotificationLog

TASK_CONDITION = "task_urgent"
WEBSITE_CONDITION = "website_verification"
SERVICE_CONDITION = "service_critical"
URGENT_REASONS = ("Critical priority", "Overdue", "Escalation fired")
LANES = ("actionable", "waiting", "blocked")
PRIORITY_RANK = {name: index for index, name in enumerate(R.PRIORITIES)}
SOURCE_TYPES = ("task", "website", "service", "renewal")


def key_for(source_type, source_id, condition):
    return uuid5(
        NAMESPACE_URL, f"jasper-one:alert:{source_type}:{source_id}:{condition}"
    )


def fingerprint_for(**parts):
    return salted_hmac(
        "jo.alert",
        json.dumps(parts, sort_keys=True, default=str),
        algorithm="sha256",
    ).hexdigest()


def _customer_restriction(customer):
    if customer is None:
        return ""
    if hasattr(customer, "retirement"):
        return "Customer is restricted. Work remains open."
    if customer.status == "Do Not Engage":
        return "Customer is Do Not Engage. Review only. Work remains open."
    if customer.status == "Archived":
        return "Customer is archived. Work remains open."
    return ""


def _task_lane(task):
    restricted = ""
    hold_reason = ""
    project = task.project if task.project_id else None
    service = task.service if task.service_id else None
    if project is not None:
        restricted = _customer_restriction(project.customer)
        if project.status == "On hold":
            hold_reason = "Project is on hold."
    elif service is not None:
        restricted = _customer_restriction(service.customer)
    if restricted:
        return "blocked", restricted, True, ""
    if task.state == "On hold":
        return "blocked", "Action is on hold.", False, ""
    if hold_reason:
        return "blocked", hold_reason, False, ""
    if task.state == "Pending prerequisites":
        return "waiting", "Waiting for prerequisites.", False, ""
    if task.state == "Waiting":
        party = task.config.get("party", "Operator")
        return (
            "waiting",
            f"Waiting on {party}." if party != "Operator" else "Waiting.",
            False,
            "",
        )
    if task.config.get("party") != "Operator":
        return "waiting", f"Waiting on {task.config['party']}.", False, ""
    if task.state in ("Ready", "In progress"):
        return "actionable", "", False, ""
    return "waiting", "", False, ""


def _urgency(task, at, timing):
    reasons = []
    if task.config.get("priority") == "Critical":
        reasons.append("Critical priority")
    if task.deadline is not None and task.deadline <= at:
        reasons.append("Overdue")
    if task.escalated is not None:
        reasons.append("Escalation fired")
    if not reasons and timing == "Due today":
        reasons.append("Due today")
    return " · ".join(reasons)


def _open_tasks(at, customer=None):
    from django.db.models import Q
    scope = Q(project__customer=customer) | Q(service__customer=customer) if customer else Q()
    rows = (
        Task.objects.filter(scope, config__type="Action")
        .exclude(state__in=R.FINAL)
        .select_related(
            "project__customer__retirement", "service__customer__retirement", "signal__actor", "recipe"
        )
        .order_by("deadline", "created", "pk").iterator(chunk_size=300)
    )
    result = []
    for task in rows:
        if task.project_id:
            project = task.project
            if project.archived or project.status in ("Completed", "Cancelled"):
                continue
        elif task.service_id:
            service = task.service
            if service.archived or service.status in (
                "Resolved",
                "Closed",
                "Cancelled",
            ):
                continue
        else:
            continue
        result.append(task)
    return result


def _task_row(task, at):
    lane, reason, restricted, hold_reason = _task_lane(task)
    data = task_data(task, at)
    timing = data["timing"]
    action = data["nextAction"]
    if lane != "actionable":
        action = {
            "label": action.get("label", "Unavailable") if action else "Unavailable",
            "url": "",
            "blocked": True,
            "reason": reason or (action.get("reason", "") if action else ""),
        }
    elif not action or action.get("blocked"):
        action = action or {
            "label": "Unavailable",
            "url": "",
            "blocked": True,
            "reason": reason or "No permitted action is available.",
        }
    project = task.project if task.project_id else None
    service = task.service if task.service_id else None
    reference = project.code if project is not None else service.code
    return {
        "key": str(key_for("task", task.id, TASK_CONDITION)),
        "sourceType": "task",
        "sourceId": str(task.id),
        "condition": TASK_CONDITION,
        "summary": task.config["title"],
        "reference": reference,
        "priority": task.config.get("priority", "Standard"),
        "urgency": _urgency(task, at, timing),
        "timing": timing,
        "deadline": task.deadline,
        "state": task.state,
        "lane": lane,
        "reason": reason,
        "nextAction": action,
        "version": task.version,
        "escalated": task.escalated,
        "fingerprint": fingerprint_for(
            source_type="task",
            source_id=str(task.id),
            condition=TASK_CONDITION,
            version=task.version,
            deadline=task.deadline,
            escalated=task.escalated,
            priority=task.config.get("priority"),
            state=task.state,
            restricted=restricted,
            hold=hold_reason,
            project_hold=project.status == "On hold" if project is not None else False,
        ),
    }


def _task_alerts(at, tasks):
    alerts = []
    for task in tasks:
        urgent = (
            task.config.get("priority") == "Critical"
            or (task.deadline is not None and task.deadline <= at)
            or task.escalated is not None
        )
        if not urgent:
            continue
        alerts.append(_task_row(task, at))
    return alerts


def _website_alerts(customer=None):
    at = now()
    rows = (
        WebsiteGate.objects.select_related("opportunity__customer__retirement")
        .filter(opportunity__archived=False)
        .order_by("observed", "id")
    )
    alerts = []
    if customer is not None:
        rows=rows.filter(opportunity__customer=customer)
    for gate in rows.iterator(chunk_size=120):
        if (
            gate.state in (RELEASED, SYNTHETIC)
            and gate.observed is not None
            and gate.observed >= at - FRESH
        ):
            continue
        state = (
            "Refresh verification before release"
            if gate.state in (READY, RELEASED, SYNTHETIC)
            and gate.observed is not None
            and gate.observed < at - FRESH
            else gate.state
        )
        opportunity = gate.opportunity
        restricted = _customer_restriction(opportunity.customer)
        if restricted:
            lane = "blocked"
            action = {
                "label": "Unavailable",
                "url": "",
                "blocked": True,
                "reason": restricted,
            }
        else:
            lane = "actionable"
            action = {
                "label": "Review website verification",
                "url": f"/customers/{opportunity.customer_id}?tab=opportunities#{opportunity.pk}",
                "blocked": False,
                "reason": "",
            }
        alerts.append(
            {
                "key": str(key_for("website", opportunity.pk, WEBSITE_CONDITION)),
                "sourceType": "website",
                "sourceId": str(opportunity.pk),
                "condition": WEBSITE_CONDITION,
                "summary": opportunity.name,
                "reference": "Website verification",
                "priority": "Standard",
                "urgency": state,
                "timing": state,
                "deadline": None,
                "state": gate.state,
                "lane": lane,
                "reason": restricted,
                "nextAction": action,
                "version": gate.version,
                "escalated": None,
                "fingerprint": fingerprint_for(
                    source_type="website",
                    source_id=str(opportunity.pk),
                    condition=WEBSITE_CONDITION,
                    version=gate.version,
                    state=state,
                    observed=gate.observed,
                    restricted=bool(restricted),
                ),
            }
        )
    return alerts


def _service_alerts(customer=None):
    rows = (
        ServiceRecord.objects.filter(
            kind="ticket",
            status__in=SERVICE_ACTIVE,
            priority="Critical",
            archived=False,
        )
        .select_related("customer__retirement")
        .order_by("updated", "id")
    )
    alerts = []
    if customer is not None:
        rows=rows.filter(customer=customer)
    for record in rows.iterator(chunk_size=120):
        restricted = _customer_restriction(record.customer)
        if restricted:
            lane = "blocked"
            action = {
                "label": "Unavailable",
                "url": "",
                "blocked": True,
                "reason": restricted,
            }
        else:
            lane = "actionable"
            action = {
                "label": "Open service record",
                "url": f"/service/{record.pk}",
                "blocked": False,
                "reason": "",
            }
        alerts.append(
            {
                "key": str(key_for("service", record.pk, SERVICE_CONDITION)),
                "sourceType": "service",
                "sourceId": str(record.pk),
                "condition": SERVICE_CONDITION,
                "summary": record.title,
                "reference": record.code,
                "priority": record.priority,
                "urgency": "Critical priority",
                "timing": record.status,
                "deadline": None,
                "state": record.status,
                "lane": lane,
                "reason": restricted,
                "nextAction": action,
                "version": record.version,
                "escalated": None,
                "fingerprint": fingerprint_for(
                    source_type="service",
                    source_id=str(record.pk),
                    condition=SERVICE_CONDITION,
                    version=record.version,
                    priority=record.priority,
                    status=record.status,
                    restricted=bool(restricted),
                ),
            }
        )
    return alerts


def _order(alerts):
    def rank(alert):
        overdue = 0 if "Overdue" in alert["urgency"] else 1
        return (
            LANES.index(alert["lane"]),
            overdue,
            PRIORITY_RANK.get(alert["priority"], len(PRIORITY_RANK)),
            alert["summary"].casefold(),
        )

    return sorted(alerts, key=rank)


class AlertPage(list):
    total = 0


def projected_alerts(at=None, *, tasks=None, page=1, active=False, lookup=None):
    """Stream renewals in due/UUID order and apply overrides before paging."""
    from itertools import batched
    from projects.renewals import stream_alerts
    at = at or now()
    if tasks is None:
        tasks = _open_tasks(at)
    base = _order(_task_alerts(at, tasks) + _website_alerts() + _service_alerts())
    result = AlertPage()
    def collect(batch):
        if not batch:
            return
        stored = {(str(key), fp) for key, fp in AlertOverride.objects.filter(
            alert_key__in=[UUID(item["key"]) for item in batch]
        ).values_list("alert_key","fingerprint")}
        for item in batch:
            item["overridden"] = (item["key"],item["fingerprint"]) in stored
            if active and item["overridden"]:
                continue
            if (item["key"] == lookup if lookup else (page-1)*100 <= result.total < page*100):
                result.append(item)
            result.total += 1
    collect(base)
    for batch in batched(stream_alerts(at),200):
        collect(batch)
    result[:] = _order(result)
    return result


def required_alerts(at=None, *, tasks=None, page=1):
    return projected_alerts(at,tasks=tasks,page=page,active=True)


def dashboard_actions():
    """Use one open-task snapshot and evaluation time for both projections."""
    at = now()
    tasks = _open_tasks(at)
    alerts = required_alerts(at, tasks=tasks)
    return alerts, _action_center(at, tasks, alerts)


def _action_center(at, tasks, active):
    """Urgent alerts plus waiting and blocked open work, grouped for Overview."""
    rows = {lane: [] for lane in LANES}
    seen = set()
    for alert in active:
        row = {k: v for k, v in alert.items() if k not in ("overridden", "condition")}
        rows[alert["lane"]].append(row)
        seen.add(alert["sourceType"] + ":" + alert["sourceId"])
    for task in tasks:
        if "task:" + str(task.id) in seen:
            continue
        lane, reason, _restricted, _hold = _task_lane(task)
        if lane == "actionable":
            continue
        data = task_data(task, at)
        action = data["nextAction"]
        action = {
            "label": action.get("label", "Unavailable") if action else "Unavailable",
            "url": "",
            "blocked": True,
            "reason": reason or (action.get("reason", "") if action else ""),
        }
        project = task.project if task.project_id else None
        service = task.service if task.service_id else None
        rows[lane].append(
            {
                "key": str(key_for("task", task.id, "task_open")),
                "sourceType": "task",
                "sourceId": str(task.id),
                "summary": task.config["title"],
                "reference": project.code if project is not None else service.code,
                "priority": task.config.get("priority", "Standard"),
                "urgency": _urgency(task, at, data["timing"]),
                "timing": data["timing"],
                "deadline": task.deadline,
                "state": task.state,
                "lane": lane,
                "reason": reason,
                "nextAction": action,
            }
        )
    return rows


def customer_restriction(customer):
    return _customer_restriction(customer)


def task_lane(task):
    return _task_lane(task)


def task_urgency(task, at, timing):
    return _urgency(task, at, timing)


def _check(condition, message):
    if not condition:
        raise ValidationError({"detail": message})


@api_view(["GET", "POST"])
@permission_classes([BusinessAccess])
def alerts_endpoint(request):
    if request.method == "GET":
        raw = request.query_params.get("page","1")
        _check(raw.isascii() and raw.isdigit() and 0 < len(raw) <= 6 and int(raw)>0,"Invalid alert page.")
        active = required_alerts(page=int(raw))
        return Response({"alerts": active, "count": active.total})

    data = justified(request.user, request.data)
    _check(
        isinstance(data, dict)
        and set(data) == {"action", "key", "fingerprint", "reason"}
        and data.get("action") == "override",
        "Submit an alert override with a reason.",
    )
    reason = data.get("reason")
    _check(isinstance(reason, str), "Enter a reason to override this alert.")
    reason = reason.strip()
    _check(
        0 < len(reason) <= 500 and "\0" not in reason,
        "Enter a reason up to 500 characters.",
    )
    try:
        key = UUID(str(data.get("key")))
    except (ValueError, AttributeError):
        raise ValidationError({"detail": "Select a current alert."})
    fingerprint = data.get("fingerprint")
    _check(
        isinstance(fingerprint, str) and len(fingerprint) == 64,
        "Reload the current alert and try again.",
    )

    with transaction.atomic():
        current = {alert["key"]: alert for alert in projected_alerts(lookup=str(key))}
        alert = current.get(str(key))
        if alert is None or alert["fingerprint"] != fingerprint:
            raise Conflict("This alert changed. Reload and review it again.")
        if alert["overridden"]:
            raise Conflict(
                "This alert already has an override. Reload to see current work."
            )
        try:
            with transaction.atomic():
                override = AlertOverride.objects.create(
                    alert_key=key,
                    fingerprint=fingerprint,
                    source_type=alert["sourceType"],
                    source_id=UUID(alert["sourceId"]),
                    actor=request.user,
                    reason=reason,
                )
        except IntegrityError:
            raise Conflict(
                "This alert already has an override. Reload to see current work."
            )
        record_history(
            NotificationLog,
            actor=request.user,
            action="alert.overridden",
            subject=key,
            metadata={
                "alert": str(key),
                "source_type": alert["sourceType"],
                "source_id": alert["sourceId"],
                "fingerprint": fingerprint,
            },
        )
    active = required_alerts()
    return Response(
        {
            "override": {
                "id": str(override.pk),
                "key": str(override.alert_key),
                "fingerprint": override.fingerprint,
                "created": override.created,
            },
            "alerts": active,
            "count": active.total,
        }
    )
