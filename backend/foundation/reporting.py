"""Stage 8.3 reporting center.

Read-only projections for the owner-confirmed initial BI metric catalog (O08,
2026-12-25). Every metric states its source, unit, date basis, business
timezone, exclusions and freshness. Missing provider data is unavailable,
never zero. Exact USD financial totals come only from linked Inkvoice invoice
snapshots; project and order records are never added to those totals.
"""

from datetime import timedelta
from decimal import Decimal

from configuration import calendar as business_calendar
from cryptography.exceptions import InvalidTag
from customers.models import Customer, Opportunity
from django.contrib.auth.models import User
from django.db.models import Q, Sum
from django.utils.timezone import now
from equipment.models import Asset, Warranty
from projects.models import Project
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from service.models import Record as ServiceRecord
from workflows import rules as R
from workflows.models import Task

from foundation.policy import DNE, BusinessAccess, is_owner

EXCLUDED_CUSTOMERS = ("Archived", DNE)
OPEN_TICKET_EXCLUDED = ("Resolved", "Closed", "Cancelled")
INVOICE_EXCLUDED_STATES = ("draft", "voided")
INVOICE_PURPOSES = ("invoice", "deposit", "balance")
AGREEMENT_PURPOSES = ("agreement",)
OPEN_STAGES_EXCLUDED = ("Deferred", "Lost", "Converted")
CLOSED_PROJECT_STATES = ("Completed", "Cancelled")


class Unavailable(Exception):
    """Provider data cannot be read safely; do not show a zero."""


def _usd(cents):
    return (Decimal(cents) / Decimal(100)).quantize(Decimal("0.01"))


def _usd_display(amount):
    return f"USD {amount:,.2f}"


def _metric(
    key,
    label,
    source,
    unit,
    date_basis,
    exclusions,
    freshness,
    timezone,
    *,
    status="available",
    value=None,
    display=None,
    detail="",
    reason="",
    extra=None,
):
    if freshness is not None and not isinstance(freshness, str):
        freshness = freshness.isoformat()
    result = {
        "key": key,
        "label": label,
        "source": source,
        "unit": unit,
        "dateBasis": date_basis,
        "timezone": timezone,
        "exclusions": exclusions,
        "freshness": freshness,
        "status": status,
        "value": value,
        "display": display if display is not None else "",
        "detail": detail,
        "unavailableReason": reason,
    }
    if extra:
        result.update(extra)
    return result


def _unavailable(key, label, source, unit, date_basis, exclusions, timezone, reason):
    return _metric(
        key,
        label,
        source,
        unit,
        date_basis,
        exclusions,
        None,
        timezone,
        status="unavailable",
        value=None,
        display="Unavailable",
        reason=reason,
    )


def _count_metric(
    key,
    label,
    source,
    date_basis,
    exclusions,
    freshness,
    timezone,
    count,
    detail="",
):
    return _metric(
        key,
        label,
        source,
        "count",
        date_basis,
        exclusions,
        freshness,
        timezone,
        value=count,
        display=f"{count:,}",
        detail=detail,
    )


def _operating_customers():
    return Customer.objects.filter(retirement__isnull=True).exclude(
        status__in=EXCLUDED_CUSTOMERS
    )


def _project_scope():
    return Project.objects.filter(
        archived=False, customer__in=_operating_customers()
    ).exclude(status__in=CLOSED_PROJECT_STATES)


def _service_scope():
    return (
        ServiceRecord.objects.filter(archived=False)
        .filter(Q(customer__isnull=True) | Q(customer__in=_operating_customers()))
        .exclude(status__in=OPEN_TICKET_EXCLUDED)
    )


def _pipeline_metrics(generated, cal):
    tz = cal["timezone"]
    deals = Opportunity.objects.filter(
        archived=False, customer__in=_operating_customers()
    )
    open_deals = deals.exclude(stage__in=OPEN_STAGES_EXCLUDED)
    totals = open_deals.aggregate(total=Sum("value"))
    missing = open_deals.filter(value__isnull=True).count()
    amount = (totals["total"] or Decimal("0.00")).quantize(Decimal("0.01"))
    common_basis = "Current stage when the report loads"
    common_exclusions = (
        "Archived opportunities; archived, merged or Do Not Engage customers."
    )
    pipeline_detail = (
        f"{missing} open opportunit{'y has' if missing == 1 else 'ies have'} no value."
        if missing
        else ""
    )
    return [
        _count_metric(
            "open_opportunities",
            "Open opportunities",
            "Jasper One opportunities",
            common_basis,
            "Deferred, Lost and Converted stages; Accepted stays open until "
            "converted; " + common_exclusions,
            generated,
            tz,
            open_deals.count(),
            pipeline_detail,
        ),
        _metric(
            "open_pipeline_usd",
            "Open opportunity value",
            "Jasper One opportunity values",
            "USD",
            common_basis,
            "Estimated opportunity values only, not provider financial totals; "
            "empty values are not treated as zero; Deferred, Lost and Converted "
            "stages; Accepted stays open until converted; " + common_exclusions,
            generated,
            tz,
            value=str(amount),
            display=_usd_display(amount),
            detail=pipeline_detail,
        ),
        _count_metric(
            "accepted_opportunities",
            "Accepted opportunities",
            "Jasper One opportunities",
            common_basis,
            "Only the Accepted stage; " + common_exclusions,
            generated,
            tz,
            deals.filter(stage="Accepted").count(),
        ),
        _count_metric(
            "converted_opportunities",
            "Converted opportunities",
            "Jasper One opportunities",
            common_basis,
            "Only the Converted stage; " + common_exclusions,
            generated,
            tz,
            deals.filter(stage="Converted").count(),
        ),
    ]


def _work_metrics(generated, cal, at):
    tz = cal["timezone"]
    projects = _project_scope()
    open_tasks = Task.objects.filter(
        Q(project__in=projects) | Q(service__in=_service_scope()),
        config__type="Action",
    ).exclude(state__in=R.FINAL)
    overdue = Task.objects.filter(
        project__in=projects, config__type="Action", deadline__lt=at
    ).exclude(state__in=R.FINAL)
    project_exclusions = (
        "Archived projects; Completed and Cancelled projects; archived, merged or "
        "Do Not Engage customers."
    )
    return [
        _count_metric(
            "active_projects",
            "Active projects",
            "Jasper One projects",
            "Current status when the report loads",
            project_exclusions,
            generated,
            tz,
            projects.count(),
        ),
        _count_metric(
            "open_overdue_actions",
            "Open overdue project actions",
            "Jasper One workflow actions",
            "Current deadlines in the business timezone",
            "Only open project actions past their deadline; " + project_exclusions,
            generated,
            tz,
            overdue.count(),
        ),
        _count_metric(
            "open_workflow_actions",
            "Open workflow actions",
            "Jasper One workflow actions",
            "Current state when the report loads",
            "Open project actions on active projects and open Service actions on "
            "unarchived, unresolved records; closed, skipped and cancelled actions "
            "excluded; archived, merged or Do Not Engage customers excluded.",
            generated,
            tz,
            open_tasks.count(),
        ),
    ]


def _service_metrics(generated, cal, at):
    tz = cal["timezone"]
    service = _service_scope()
    open_tickets = service.filter(kind="ticket")
    overdue_followups = Task.objects.filter(
        service__in=service,
        recipe__isnull=True,
        signal__name="service.follow_up",
        state="Ready",
        deadline__lt=at,
    )
    billing_review = service.filter(kind="order", details__billing="Pending invoice")
    exclusions = (
        "Archived records; archived, merged or Do Not Engage customers; "
        "Resolved, Closed and Cancelled tickets."
    )
    return [
        _count_metric(
            "service_open_tickets",
            "Open Service tickets",
            "Jasper One Service records",
            "Current status when the report loads",
            exclusions,
            generated,
            tz,
            open_tickets.count(),
        ),
        _count_metric(
            "service_overdue_followups",
            "Overdue Service follow-ups",
            "Jasper One Service follow-up tasks",
            "Current deadlines in the business timezone",
            "Only unfinished Service follow-up actions past their deadline; "
            "archived, resolved, closed and cancelled records excluded; archived, "
            "merged or Do Not Engage customers excluded.",
            generated,
            tz,
            overdue_followups.count(),
        ),
        _count_metric(
            "service_billing_review",
            "Orders waiting for billing review",
            "Jasper One Service orders",
            "Current order billing state when the report loads",
            "Only unarchived orders with billing state Pending invoice, including "
            "completed orders awaiting verified payment; archived, merged or Do Not "
            "Engage customers excluded.",
            generated,
            tz,
            billing_review.count(),
        ),
    ]


def _warranty_metric(generated, cal, today):
    tz = cal["timezone"]
    assets = Asset.objects.filter(
        retired__isnull=True, customer__in=_operating_customers()
    )
    end = today + timedelta(days=30)
    due = Warranty.objects.filter(
        asset__in=assets,
        expires__gte=today,
        expires__lte=end,
    ).exclude(start__gt=today)
    return _count_metric(
        "warranties_expiring_30_days",
        "Warranties expiring within 30 days",
        "Jasper One equipment warranties",
        f"Business date {today.isoformat()} through {end.isoformat()}",
        "Retired assets; archived, merged or Do Not Engage customers; warranties "
        "already expired or not yet started.",
        generated,
        tz,
        due.count(),
    )


def _setting(provider):
    from core import integrations
    from core.models import IntegrationSetting

    row = IntegrationSetting.objects.filter(provider=provider).first()
    if not row or not row.version:
        return None, None, "Not configured."
    try:
        payload = integrations.unseal(row)
    except (InvalidTag, OSError, ValueError, KeyError, TypeError):
        return row, None, "Setup data could not be read."
    if (
        not isinstance(payload, dict)
        or not payload.get("settings")
        or not payload.get("verified")
    ):
        return row, None, "Not verified."
    return row, payload, ""


def _stream_from_payload(provider, payload):
    from core.models import InboxStream

    monitor = payload.get("monitor")
    if not isinstance(monitor, dict):
        return None, "Development sync is not enabled."
    actor = User.objects.filter(pk=monitor.get("actor")).first()
    if not is_owner(actor):
        return None, "Integration owner is not active."
    stream = InboxStream.objects.filter(
        pk=monitor.get("stream"),
        provider=provider,
        account=monitor.get("account"),
        activation__isnull=False,
    ).first()
    if not stream:
        return None, "Provider stream is not active."
    return stream, ""


def _provider_stream(provider):
    _, payload, reason = _setting(provider)
    if payload is None:
        return None, reason
    return _stream_from_payload(provider, payload)


def _provider_records(stream, kind, purposes):
    from core import provider_sync
    from core.inbox import reveal
    from core.models import ProviderLink

    records = []
    pending = 0
    freshness = None
    links = ProviderLink.objects.filter(stream=stream, active=True).select_related(
        "binding", "snapshot"
    )
    for job in links:
        try:
            data = provider_sync.binding(job)
        except (InvalidTag, OSError, ValueError, KeyError, TypeError):
            raise Unavailable("A linked provider record could not be read.") from None
        if (
            not isinstance(data, dict)
            or data.get("kind") != kind
            or data.get("purpose") not in purposes
        ):
            continue
        if not provider_sync.valid_target(job, data):
            continue
        if job.checked and (freshness is None or job.checked > freshness):
            freshness = job.checked
        if not job.snapshot_id:
            pending += 1
            continue
        try:
            observation = reveal(job.snapshot, job.snapshot.original)
        except (InvalidTag, OSError, ValueError, KeyError, TypeError):
            raise Unavailable("A linked provider record could not be read.") from None
        facts = observation.get("facts") if isinstance(observation, dict) else None
        if not isinstance(facts, dict):
            raise Unavailable("A linked provider record could not be read.")
        records.append((data, facts, job))
    return records, freshness, pending


def _invoice_metric(key, label, cal, amount, freshness, pending):
    tz = cal["timezone"]
    exclusions = (
        "Draft and voided invoices; links failing current customer or scope checks; "
        "partial payments reduce outstanding; removed or reversed payments net out "
        "of paid. Only linked Inkvoice invoice totals are used; projects and orders "
        "are never added."
    )
    basis = "Latest successful provider check per linked invoice"
    source = "Linked Inkvoice invoice observations"
    detail = ""
    if pending:
        detail = (
            f"{pending} linked invoice{'s' if pending != 1 else ''} not checked yet."
        )
    return _metric(
        key,
        label,
        source,
        "USD",
        basis,
        exclusions,
        freshness,
        tz,
        value=str(amount),
        display=_usd_display(amount),
        detail=detail,
    )


def _agreement_billing_metrics(cal):
    tz = cal["timezone"]
    metrics = []
    agreement_basis = "Latest successful provider check per linked agreement"
    agreement_exclusions = (
        "Only linked DocuSeal submissions with purpose Agreement and state completed; "
        "service coverage submissions and links failing current customer or scope "
        "checks excluded; each active link counted once."
    )
    stream, reason = _provider_stream("docuseal")
    if stream is None:
        metrics.append(
            _unavailable(
                "executed_agreements",
                "Executed agreements",
                "Linked DocuSeal agreements",
                "count",
                agreement_basis,
                agreement_exclusions,
                tz,
                reason,
            )
        )
    else:
        try:
            records, freshness, pending = _provider_records(
                stream, "submission", AGREEMENT_PURPOSES
            )
            count = 0
            for _, facts, _ in records:
                state = facts.get("state")
                if not isinstance(state, str):
                    raise Unavailable("An agreement state could not be read.")
                if state == "completed":
                    count += 1
            detail = (
                f"{len(records)} linked agreement{'s' if len(records) != 1 else ''}."
            )
            if pending:
                detail += f" {pending} not checked yet."
            metrics.append(
                _count_metric(
                    "executed_agreements",
                    "Executed agreements",
                    "Linked DocuSeal agreements",
                    agreement_basis,
                    agreement_exclusions,
                    freshness,
                    tz,
                    count,
                    detail,
                )
            )
        except Unavailable as exc:
            metrics.append(
                _unavailable(
                    "executed_agreements",
                    "Executed agreements",
                    "Linked DocuSeal agreements",
                    "count",
                    agreement_basis,
                    agreement_exclusions,
                    tz,
                    str(exc),
                )
            )

    invoice_basis = "Latest successful provider check per linked invoice"
    invoice_exclusions = (
        "Draft and voided invoices; links failing current customer or scope checks; "
        "partial payments reduce outstanding; removed or reversed payments net out "
        "of paid. Only linked Inkvoice invoice totals are used; projects and orders "
        "are never added."
    )
    stream, reason = _provider_stream("inkvoice")
    if stream is None:
        for key, label in (
            ("invoiced_usd", "Invoiced USD"),
            ("paid_usd", "Paid USD"),
            ("outstanding_usd", "Outstanding balance"),
        ):
            metrics.append(
                _unavailable(
                    key,
                    label,
                    "Linked Inkvoice invoice observations",
                    "USD",
                    invoice_basis,
                    invoice_exclusions,
                    tz,
                    reason,
                )
            )
        return metrics
    try:
        records, freshness, pending = _provider_records(
            stream, "invoice", INVOICE_PURPOSES
        )
        invoiced = paid = 0
        for _, facts, _ in records:
            state = facts.get("state")
            if not isinstance(state, str):
                raise Unavailable("An invoice state could not be read.")
            if state in INVOICE_EXCLUDED_STATES:
                continue
            total = facts.get("total")
            applied = facts.get("applied")
            if type(total) is not int or total < 0 or not isinstance(applied, dict):
                raise Unavailable("An invoice total could not be read.")
            payments = 0
            for amount in applied.values():
                if type(amount) is not int or amount < 0:
                    raise Unavailable("An invoice payment could not be read.")
                payments += amount
            if payments > total:
                raise Unavailable("An invoice payment total needs review.")
            invoiced += total
            paid += payments
        outstanding = invoiced - paid
        for key, label, amount in (
            ("invoiced_usd", "Invoiced USD", _usd(invoiced)),
            ("paid_usd", "Paid USD", _usd(paid)),
            ("outstanding_usd", "Outstanding balance", _usd(outstanding)),
        ):
            metrics.append(_invoice_metric(key, label, cal, amount, freshness, pending))
    except Unavailable as exc:
        for key, label in (
            ("invoiced_usd", "Invoiced USD"),
            ("paid_usd", "Paid USD"),
            ("outstanding_usd", "Outstanding balance"),
        ):
            metrics.append(
                _unavailable(
                    key,
                    label,
                    "Linked Inkvoice invoice observations",
                    "USD",
                    invoice_basis,
                    invoice_exclusions,
                    tz,
                    str(exc),
                )
            )
    return metrics


def _integration_health(generated, cal):
    from core import discovery_jobs, mail_sync
    from core.models import (
        DiscoveryScan,
        InboxItem,
        InboxStream,
        MailSchedule,
        ProviderLink,
    )

    tz = cal["timezone"]
    providers = []
    configured = 0
    attention = 0
    ok = 0
    exceptions_total = 0
    latest = None
    for provider, label in (
        ("gmail", "Gmail"),
        ("inkvoice", "Inkvoice"),
        ("docuseal", "DocuSeal"),
    ):
        entry = {
            "name": label,
            "configured": False,
            "status": "unavailable",
            "lastSuccessfulSync": None,
            "openExceptions": None,
            "reason": "",
        }
        row, payload, reason = _setting(provider)
        if payload is None:
            entry["reason"] = reason
            providers.append(entry)
            continue
        entry["configured"] = True
        configured += 1
        if provider == "gmail":
            schedule = MailSchedule.objects.filter(setting=row).first()
            if not schedule or not schedule.enabled:
                entry["reason"] = "Mail sync is not enabled."
                if schedule and schedule.checked:
                    entry["lastSuccessfulSync"] = schedule.checked.isoformat()
                providers.append(entry)
                continue
            reviews = 0
            try:
                account = mail_sync.mailbox(payload)
                stream = InboxStream.objects.filter(
                    provider="gmail", account=account
                ).first()
                if stream:
                    reviews = InboxItem.objects.filter(
                        stream=stream, status="Review"
                    ).count()
            except (KeyError, TypeError, ValueError):
                reviews = 0
            exceptions = reviews + (1 if schedule.problem else 0)
            entry["openExceptions"] = exceptions
            if schedule.checked:
                entry["lastSuccessfulSync"] = schedule.checked.isoformat()
                if latest is None or schedule.checked > latest:
                    latest = schedule.checked
            if exceptions:
                entry["status"] = "attention"
                entry["reason"] = schedule.problem or "Mail needs review."
                attention += 1
                exceptions_total += exceptions
            else:
                entry["status"] = "ok"
                ok += 1
            providers.append(entry)
            continue
        stream, reason = _stream_from_payload(provider, payload)
        if stream is None:
            entry["reason"] = reason
            providers.append(entry)
            continue
        links = ProviderLink.objects.filter(stream=stream, active=True)
        exceptions = links.exclude(problem="").count()
        monitor = payload.get("monitor") or {}
        if monitor.get("discovery"):
            exceptions += discovery_jobs.pending([str(stream.pk)]).count()
            exceptions += (
                DiscoveryScan.objects.filter(stream=stream).exclude(problem="").count()
            )
        last = links.order_by("-checked").values_list("checked", flat=True).first()
        scan_last = (
            DiscoveryScan.objects.filter(stream=stream, checked__isnull=False)
            .order_by("-checked")
            .values_list("checked", flat=True)
            .first()
        )
        candidates = [value for value in (last, scan_last) if value is not None]
        if candidates:
            latest_for_provider = max(candidates)
            entry["lastSuccessfulSync"] = latest_for_provider.isoformat()
            if latest is None or latest_for_provider > latest:
                latest = latest_for_provider
        entry["openExceptions"] = exceptions
        if exceptions:
            entry["status"] = "attention"
            entry["reason"] = "Open provider or discovery exceptions."
            attention += 1
            exceptions_total += exceptions
        else:
            entry["status"] = "ok"
            ok += 1
        providers.append(entry)
    if not configured:
        return _metric(
            "integration_health",
            "Integration health",
            "Configured provider sync state",
            "status",
            "Last successful sync per configured integration",
            "Unconfigured integrations are unavailable, not healthy or zero.",
            None,
            tz,
            status="unavailable",
            value=None,
            display="Unavailable",
            reason="No verified integration is enabled.",
            extra={"providers": providers},
        )
    if attention:
        status = "attention"
        display = "Needs attention"
    elif ok:
        status = "ok"
        display = "Healthy"
    else:
        status = "unavailable"
        display = "Unavailable"
    return _metric(
        "integration_health",
        "Integration health",
        "Configured provider sync state",
        "status",
        "Last successful sync per configured integration",
        "Unconfigured integrations are unavailable, not healthy or zero.",
        latest.isoformat() if latest else None,
        tz,
        status=status,
        value=status,
        display=display,
        detail=(
            f"{exceptions_total} open exception"
            f"{'s' if exceptions_total != 1 else ''} across configured integrations."
            if attention
            else f"{configured} configured integration{'s' if configured != 1 else ''}."
        ),
        reason="" if status != "unavailable" else "No verified integration is ready.",
        extra={"providers": providers},
    )


def build_report():
    cal = business_calendar.current()
    generated = now()
    today = business_calendar.today(cal)
    at = generated
    groups = [
        {
            "key": "pipeline",
            "label": "Pipeline",
            "metrics": _pipeline_metrics(generated.isoformat(), cal),
        },
        {
            "key": "work",
            "label": "Projects and actions",
            "metrics": _work_metrics(generated.isoformat(), cal, at),
        },
        {
            "key": "service",
            "label": "Service",
            "metrics": _service_metrics(generated.isoformat(), cal, at),
        },
        {
            "key": "equipment",
            "label": "Equipment",
            "metrics": [_warranty_metric(generated.isoformat(), cal, today)],
        },
        {
            "key": "billing",
            "label": "Agreements and billing",
            "metrics": _agreement_billing_metrics(cal),
        },
        {
            "key": "integrations",
            "label": "Integration health",
            "metrics": [_integration_health(generated.isoformat(), cal)],
        },
    ]
    return {
        "generatedAt": generated.isoformat(),
        "businessDate": today.isoformat(),
        "timezone": cal["timezone"],
        "timezoneLabel": cal["label"],
        "groups": groups,
    }


@api_view(["GET"])
@permission_classes([BusinessAccess])
def report_endpoint(request):
    return Response(build_report())
