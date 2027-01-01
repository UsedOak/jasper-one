"""Stage 8.3 reporting center.

Read-only projections for the owner-confirmed initial BI metric catalog (O08,
2026-12-25). Every metric states its source, unit, date basis, business
timezone, exclusions and freshness. Missing provider data is unavailable,
never zero. Exact USD financial totals come only from linked Inkvoice invoice
snapshots; project and order records are never added to those totals.
"""

import re
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from configuration import calendar as business_calendar
from cryptography.exceptions import InvalidTag
from customers.models import Customer, Opportunity
from django.contrib.auth.models import User
from django.db.models import Q, Sum
from django.utils.timezone import now
from equipment.models import Asset, Warranty
from projects.models import Project
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from service.models import Record as ServiceRecord
from workflows import rules as R
from workflows.models import Task

from foundation.models import Business
from foundation.policy import DNE, BusinessAccess, is_owner

EXCLUDED_CUSTOMERS = ("Archived", DNE)
OPEN_TICKET_EXCLUDED = ("Resolved", "Closed", "Cancelled")
INVOICE_EXCLUDED_STATES = ("draft", "voided")
INVOICE_PURPOSES = ("invoice", "deposit", "balance")
AGREEMENT_PURPOSES = ("agreement",)
OPEN_STAGES_EXCLUDED = ("Deferred", "Lost", "Converted")
CLOSED_PROJECT_STATES = ("Completed", "Cancelled")
HISTORY_DEFAULT_DAYS = 30
HISTORY_MAX_DAYS = 366
HISTORY_EVENT_LIMIT = 12
PROVIDER_PURPOSE_LABELS = {
    "invoice": "Invoice",
    "deposit": "Deposit",
    "balance": "Balance",
    "agreement": "Agreement",
}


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


def _provider_records(stream, kind, purposes, *, scope=None):
    from core import provider_sync
    from core.inbox import reveal
    from core.models import ProviderLink

    records = []
    pending = 0
    freshness = None
    links = ProviderLink.objects.filter(stream=stream, active=True).select_related(
        "binding", "snapshot", "stream"
    ).order_by("pk")
    if scope is not None:
        links=links.filter(scope)
    from itertools import batched
    def checked_links():
        for batch in batched(links.iterator(chunk_size=128), 128):
            targets = provider_sync.report_targets(batch)
            for job in batch:
                yield job, targets

    for job, targets in checked_links():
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
        if not provider_sync.valid_target(job, data, targets=targets):
            if scope is not None:
                pending+=1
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
    basis = "Oldest successful check among contributing invoice snapshots"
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
        display=("Partial · " if pending else "") + _usd_display(amount),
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

    invoice_basis = "Oldest successful check among contributing invoice snapshots"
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
        freshness = None
        for _, facts, job in records:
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
            if not job.checked:
                pending += 1
                continue
            freshness = min(freshness, job.checked) if freshness else job.checked
            invoiced += total
            paid += payments
        if pending and freshness is None:
            raise Unavailable("Linked invoices are awaiting verification.")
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


def build_report(scope=None):
    cal = business_calendar.current()
    generated = now()
    today = business_calendar.today(cal)
    at = generated
    sources = (
        ("pipeline", "Pipeline", lambda: _pipeline_metrics(generated.isoformat(), cal)),
        ("work", "Projects and actions", lambda: _work_metrics(generated.isoformat(), cal, at)),
        ("service", "Service", lambda: _service_metrics(generated.isoformat(), cal, at)),
        ("equipment", "Equipment", lambda: [_warranty_metric(generated.isoformat(), cal, today)]),
        ("billing", "Agreements and billing", lambda: _agreement_billing_metrics(cal)),
        ("integrations", "Integration health", lambda: [_integration_health(generated.isoformat(), cal)]),
    )
    if scope is not None and scope not in {key for key, _, _ in sources}:
        raise ValidationError({"detail": "Unknown report section."})
    groups = [
        {"key": key, "label": label, "metrics": read() if scope in (None, key) else []}
        for key, label, read in sources
    ]
    return {
        "generatedAt": generated.isoformat(),
        "businessDate": today.isoformat(),
        "timezone": cal["timezone"],
        "timezoneLabel": cal["label"],
        "groups": groups,
    }


def _history_range(from_value, to_value, cal, today):
    def parse(value, label):
        if value is None or value == "":
            return None
        if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            raise ValidationError({"detail": f"Use YYYY-MM-DD for the {label} date."})
        try:
            return date.fromisoformat(value)
        except ValueError:
            raise ValidationError(
                {"detail": f"Use a valid calendar date for the {label} date."}
            ) from None

    start = parse(from_value, "start")
    end = parse(to_value, "end")
    if end is None:
        end = today
    if start is None:
        start = end - timedelta(days=HISTORY_DEFAULT_DAYS - 1)
    if start > end:
        raise ValidationError(
            {"detail": "The start date must not be after the end date."}
        )
    days = (end - start).days + 1
    if days > HISTORY_MAX_DAYS:
        raise ValidationError(
            {"detail": f"Reporting history is limited to {HISTORY_MAX_DAYS} days."}
        )
    zone = ZoneInfo(cal["timezone"])
    start_at = datetime.combine(start, time.min, tzinfo=zone)
    end_at = datetime.combine(end + timedelta(days=1), time.min, tzinfo=zone)
    return start, end, days, start_at, end_at


def _history_event_url(event):
    if event.entity == "service":
        return "/service/" + str(event.subject)
    if event.entity == "workflow":
        project = (
            event.metadata.get("project") if isinstance(event.metadata, dict) else None
        )
        return "/projects/" + str(project) if project else "/business"
    if event.entity == "project":
        return "/projects/" + str(event.subject)
    if event.entity == "equipment":
        return "/equipment/" + str(event.subject)
    if event.entity == "document":
        return "/files?record=" + str(event.subject)
    if event.entity in ("contact", "location", "opportunity"):
        tab = {
            "contact": "contacts",
            "location": "locations",
            "opportunity": "opportunities",
        }[event.entity]
        return (
            f"/customers/{event.customer_id}?tab={tab}"
            if event.customer_id
            else "/customers"
        )
    if event.entity == "customer":
        return f"/customers/{event.customer_id}" if event.customer_id else "/customers"
    return f"/customers/{event.customer_id}" if event.customer_id else "/"


def _history_event(event):
    label = event.action.replace(".", " ").replace("_", " ").strip()
    return {
        "id": str(event.id),
        "at": event.created.isoformat(),
        "action": event.action,
        "label": label[:1].upper() + label[1:],
        "entity": event.entity,
        "customer": event.customer.name
        if event.customer_id and getattr(event, "customer", None)
        else "",
        "url": _history_event_url(event),
    }


def _history_events(queryset):
    total = queryset.count()
    rows = queryset.select_related("customer").order_by("-position")[
        :HISTORY_EVENT_LIMIT
    ]
    return [_history_event(row) for row in rows], total


def _history_section(
    key,
    label,
    source,
    date_basis,
    exclusions,
    note,
    metrics,
    events,
    total_events,
    timezone,
    *,
    extra=None,
):
    unavailable = bool(metrics) and all(
        metric["status"] == "unavailable" for metric in metrics
    )
    reason = next(
        (
            metric["unavailableReason"]
            for metric in metrics
            if metric["status"] == "unavailable"
        ),
        "",
    )
    section = {
        "key": key,
        "label": label,
        "source": source,
        "dateBasis": date_basis,
        "exclusions": exclusions,
        "note": note,
        "status": "unavailable" if unavailable else "available",
        "unavailableReason": reason if unavailable else "",
        "metrics": metrics,
        "events": events,
        "totalEvents": total_events,
        "truncated": total_events > len(events),
    }
    if extra:
        section.update(extra)
    return section


def _history_customers(generated, cal, start_at, end_at):
    tz = cal["timezone"]
    created = Customer.objects.filter(
        created__gte=start_at,
        created__lt=end_at,
        retirement__isnull=True,
    ).count()
    metrics = [
        _count_metric(
            "history_new_customers",
            "Customers created in range",
            "Jasper One customers",
            "Customer creation time in business timezone",
            "Merged customer identifiers excluded; archived and restricted customers remain visible in this count.",
            generated,
            tz,
            created,
        )
    ]
    events, total = _history_events(
        Business.objects.filter(
            created__gte=start_at,
            created__lt=end_at,
            entity__in=("customer", "contact", "location"),
        )
    )
    return _history_section(
        "customers",
        "Customers",
        "Jasper One customers and safe business events",
        "Records and events within the selected business dates",
        "Merged customer identifiers excluded from new-customer counts; archived and restricted customers stay marked in event context.",
        "Recorded customer, contact and location activity. This view does not reconstruct a point-in-time customer snapshot.",
        metrics,
        events,
        total,
        tz,
    )


def _history_pipeline(generated, cal, start_at, end_at):
    tz = cal["timezone"]
    operating = _operating_customers()
    created = Opportunity.objects.filter(
        created__gte=start_at,
        created__lt=end_at,
        archived=False,
        customer__in=operating,
    ).count()
    metrics = [
        _count_metric(
            "history_new_opportunities",
            "Opportunities created in range",
            "Jasper One opportunities",
            "Opportunity creation time in business timezone",
            "Archived opportunities; archived, merged or Do Not Engage customers.",
            generated,
            tz,
            created,
        )
    ]
    events, total = _history_events(
        Business.objects.filter(
            created__gte=start_at, created__lt=end_at, entity="opportunity"
        )
    )
    return _history_section(
        "pipeline",
        "Pipeline",
        "Jasper One opportunities and safe business events",
        "Records and events within the selected business dates",
        "Archived opportunities; archived, merged or Do Not Engage customers.",
        "Recorded opportunity activity. Estimated opportunity values are not reconstructed historically.",
        metrics,
        events,
        total,
        tz,
    )


def _history_projects(generated, cal, start_at, end_at):
    tz = cal["timezone"]
    operating = _operating_customers()
    created = Project.objects.filter(
        created__gte=start_at,
        created__lt=end_at,
        archived=False,
        customer__in=operating,
    ).count()
    metrics = [
        _count_metric(
            "history_new_projects",
            "Projects created in range",
            "Jasper One projects",
            "Project creation time in business timezone",
            "Archived projects; archived, merged or Do Not Engage customers.",
            generated,
            tz,
            created,
        )
    ]
    events, total = _history_events(
        Business.objects.filter(
            created__gte=start_at, created__lt=end_at, entity="project"
        )
    )
    return _history_section(
        "projects",
        "Projects",
        "Jasper One projects and safe business events",
        "Records and events within the selected business dates",
        "Archived projects; archived, merged or Do Not Engage customers.",
        "Recorded project activity. This view does not reconstruct a point-in-time project status snapshot.",
        metrics,
        events,
        total,
        tz,
    )


def _history_service(generated, cal, start_at, end_at):
    tz = cal["timezone"]
    operating = _operating_customers()
    scope = (
        ServiceRecord.objects.filter(archived=False)
        .filter(Q(customer__isnull=True) | Q(customer__in=operating))
        .filter(created__gte=start_at, created__lt=end_at)
    )
    metrics = [
        _count_metric(
            "history_new_tickets",
            "Service tickets created in range",
            "Jasper One Service records",
            "Record creation time in business timezone",
            "Archived records; archived, merged or Do Not Engage customers.",
            generated,
            tz,
            scope.filter(kind="ticket").count(),
        ),
        _count_metric(
            "history_new_orders",
            "Service orders created in range",
            "Jasper One Service records",
            "Record creation time in business timezone",
            "Archived records; archived, merged or Do Not Engage customers.",
            generated,
            tz,
            scope.filter(kind="order").count(),
        ),
    ]
    events, total = _history_events(
        Business.objects.filter(
            created__gte=start_at, created__lt=end_at, entity="service"
        )
    )
    return _history_section(
        "service",
        "Service",
        "Jasper One Service records and safe business events",
        "Record creation and event times within the selected business dates",
        "Archived records; archived, merged or Do Not Engage customers; resolved, closed and cancelled tickets are included when created in range.",
        "Recorded Service activity and records created in range. This view does not reconstruct a point-in-time status snapshot.",
        metrics,
        events,
        total,
        tz,
    )


def _history_warranties(generated, cal, start_at, end_at, start, end):
    tz = cal["timezone"]
    assets = Asset.objects.filter(
        retired__isnull=True, customer__in=_operating_customers()
    )
    expiring = Warranty.objects.filter(
        asset__in=assets,
        expires__gte=start,
        expires__lte=end,
    ).count()
    metrics = [
        _count_metric(
            "history_warranties_expiring",
            "Warranties expiring in range",
            "Jasper One equipment warranties",
            f"Warranty end date from {start.isoformat()} through {end.isoformat()}",
            "Retired assets; archived, merged or Do Not Engage customers; warranties without an end date excluded.",
            generated,
            tz,
            expiring,
        )
    ]
    events, total = _history_events(
        Business.objects.filter(
            created__gte=start_at,
            created__lt=end_at,
            action="warranty.updated",
        )
    )
    return _history_section(
        "warranties",
        "Warranties",
        "Jasper One equipment warranties and safe business events",
        "Warranty end dates and recorded changes within the selected business dates",
        "Retired assets; archived, merged or Do Not Engage customers; warranties without an end date excluded from expiring counts.",
        "Recorded warranty changes and warranties whose end date falls in range.",
        metrics,
        events,
        total,
        tz,
    )


def _history_obligations(generated, cal, start_at, end_at):
    tz = cal["timezone"]
    operating = _operating_customers()
    projects = Project.objects.filter(archived=False, customer__in=operating)
    service = ServiceRecord.objects.filter(archived=False).filter(
        Q(customer__isnull=True) | Q(customer__in=operating)
    )
    actions = Task.objects.filter(
        Q(project__in=projects) | Q(service__in=service), config__type="Action"
    )
    metrics = [
        _count_metric(
            "history_actions_created",
            "Workflow actions created in range",
            "Jasper One workflow actions",
            "Task creation time in business timezone",
            "Only Action tasks on unarchived projects and Service records; archived, merged or Do Not Engage customers excluded.",
            generated,
            tz,
            actions.filter(created__gte=start_at, created__lt=end_at).count(),
        ),
        _count_metric(
            "history_actions_completed",
            "Workflow actions completed in range",
            "Jasper One workflow actions",
            "Task completion time in business timezone",
            "Only Action tasks on unarchived projects and Service records; archived, merged or Do Not Engage customers excluded.",
            generated,
            tz,
            actions.filter(completed__gte=start_at, completed__lt=end_at).count(),
        ),
        _count_metric(
            "history_actions_escalated",
            "Workflow actions escalated in range",
            "Jasper One workflow actions",
            "Task escalation time in business timezone",
            "Only Action tasks on unarchived projects and Service records; archived, merged or Do Not Engage customers excluded.",
            generated,
            tz,
            actions.filter(escalated__gte=start_at, escalated__lt=end_at).count(),
        ),
    ]
    events, total = _history_events(
        Business.objects.filter(
            created__gte=start_at, created__lt=end_at, entity="workflow"
        )
    )
    return _history_section(
        "obligations",
        "Obligations",
        "Jasper One workflow actions and safe workflow events",
        "Task timestamps and workflow events within the selected business dates",
        "Only Action tasks on unarchived projects and Service records; archived, merged or Do Not Engage customers excluded; Service workflow log entries without a project do not enter the business event ledger.",
        "Counts use task creation, completion and escalation timestamps. Event context uses safe workflow business events; this view does not reconstruct a point-in-time open-action total.",
        metrics,
        events,
        total,
        tz,
    )


def _safe_provider_binding(job):
    from core import provider_sync

    try:
        data = provider_sync.binding(job)
    except (InvalidTag, OSError, ValueError, KeyError, TypeError):
        raise Unavailable("A linked provider record could not be read.") from None
    if not isinstance(data, dict):
        raise Unavailable("A linked provider record could not be read.")
    return data


def _stored_provider_payload(job, item):
    from core.inbox import reveal

    try:
        payload = reveal(item, item.original)
    except (InvalidTag, OSError, ValueError, KeyError, TypeError):
        raise Unavailable("A linked provider record could not be read.") from None
    if not isinstance(payload, dict) or payload.get("binding") != str(job.binding_id):
        raise Unavailable("A linked provider record could not be read.")
    return payload


def _provider_facts_by_end(job, end_at):
    from core.inbox import digest
    from core.models import InboxItem

    items = InboxItem.objects.filter(
        stream=job.stream,
        thread=digest(str(job.pk)),
        kind="Provider change",
        created__lt=end_at,
    ).order_by("-created")
    for item in items:
        payload = _stored_provider_payload(job, item)
        facts = payload.get("facts")
        if isinstance(facts, dict) and facts:
            return facts, item
    return None, None


def _provider_history_events(
    job, data, provider_label, purpose_label, start_at, end_at
):
    from core.inbox import digest
    from core.models import InboxItem

    items = InboxItem.objects.filter(
        stream=job.stream,
        thread=digest(str(job.pk)),
        kind__in=["Provider change", "Document type"],
        created__gte=start_at,
        created__lt=end_at,
    ).order_by("-created")
    total = items.count()
    result = []
    for item in items[:HISTORY_EVENT_LIMIT]:
        payload = _stored_provider_payload(job, item)
        facts = payload.get("facts") if isinstance(payload.get("facts"), dict) else {}
        summary = (
            payload.get("summary") if isinstance(payload.get("summary"), str) else ""
        )
        action = {
            "sync.observed": "Provider observation",
            "sync.review": "Provider review",
            "refresh": "Provider refresh",
            "classify": "Document type",
        }.get(summary, "Provider change")
        state = facts.get("state") if isinstance(facts.get("state"), str) else ""
        detail = facts.get("detail") if isinstance(facts.get("detail"), str) else ""
        detail = re.sub(r"\s+", " ", detail).strip()[:80]
        parts = [purpose_label, state[:40], detail]
        context = " · ".join(part for part in parts if part)
        customer = data.get("customer") if isinstance(data.get("customer"), str) else ""
        customer_name = (
            Customer.objects.filter(pk=customer).values_list("name", flat=True).first()
            if customer
            else None
        )
        result.append(
            {
                "id": str(item.pk),
                "at": item.created.isoformat(),
                "action": "provider.observation",
                "label": f"{provider_label} {action.lower()}",
                "entity": "provider",
                "customer": customer_name or "",
                "url": f"/customers/{customer}" if customer else "/reports",
                "detail": context,
            }
        )
    return result, total


def _history_agreements(generated, cal, start_at, end_at):
    from core import provider_sync
    from core.models import ProviderLink

    tz = cal["timezone"]
    basis = "Latest saved observation on or before the range end date"
    exclusions = (
        "Only currently valid active linked DocuSeal submissions with purpose Agreement "
        "and state completed; coverage submissions, links failing current customer or "
        "scope checks and restricted targets excluded; saved observations only, no live "
        "provider call."
    )
    label = "Executed agreements at range end"
    key = "history_executed_agreements"
    stream, reason = _provider_stream("docuseal")
    if stream is None:
        return (
            _unavailable(
                key,
                label,
                "Linked DocuSeal agreements",
                "count",
                basis,
                exclusions,
                tz,
                reason,
            ),
            [],
            0,
        )
    try:
        completed = 0
        observed = 0
        pending = 0
        freshness = None
        events = []
        total_events = 0
        links = ProviderLink.objects.filter(stream=stream, active=True).select_related(
            "binding", "snapshot"
        )
        for job in links:
            data = _safe_provider_binding(job)
            if (
                data.get("kind") != "submission"
                or data.get("purpose") not in AGREEMENT_PURPOSES
            ):
                continue
            if not provider_sync.valid_target(job, data):
                continue
            if job.binding.created >= end_at:
                continue
            facts, item = _provider_facts_by_end(job, end_at)
            found, total = _provider_history_events(
                job,
                data,
                "DocuSeal",
                PROVIDER_PURPOSE_LABELS["agreement"],
                start_at,
                end_at,
            )
            events.extend(found)
            total_events += total
            if facts is None:
                pending += 1
                continue
            state = facts.get("state")
            if not isinstance(state, str):
                raise Unavailable("An agreement state could not be read.")
            observed += 1
            if item is not None and (freshness is None or item.created > freshness):
                freshness = item.created
            if state == "completed":
                completed += 1
        detail = f"{observed} linked agreement observation{'s' if observed != 1 else ''} by range end."
        if pending:
            detail += f" {pending} had no saved observation by range end."
        metric = _count_metric(
            key,
            label,
            "Linked DocuSeal agreements",
            basis,
            exclusions,
            freshness,
            tz,
            completed,
            detail,
        )
    except Unavailable as exc:
        metric = _unavailable(
            key,
            label,
            "Linked DocuSeal agreements",
            "count",
            basis,
            exclusions,
            tz,
            str(exc),
        )
        events = []
        total_events = 0
    events.sort(key=lambda row: row["at"], reverse=True)
    return metric, events[:HISTORY_EVENT_LIMIT], total_events


def _history_invoices(generated, cal, start_at, end_at):
    from core import provider_sync
    from core.models import ProviderLink

    tz = cal["timezone"]
    basis = "Latest saved observation on or before the range end date"
    exclusions = (
        "Draft and voided invoices; links failing current customer or scope checks; "
        "partial payments reduce outstanding; removed or reversed payments net out of "
        "paid; only currently valid active linked Inkvoice invoices; saved observations "
        "only, no live provider call."
    )
    source = "Linked Inkvoice invoice observations"
    items = (
        ("history_invoiced_usd", "Invoiced at range end"),
        ("history_paid_usd", "Paid at range end"),
        ("history_outstanding_usd", "Outstanding at range end"),
    )
    stream, reason = _provider_stream("inkvoice")
    if stream is None:
        return (
            [
                _unavailable(key, label, source, "USD", basis, exclusions, tz, reason)
                for key, label in items
            ],
            [],
            0,
        )
    try:
        invoiced = paid = 0
        observed = pending = 0
        freshness = None
        events = []
        total_events = 0
        links = ProviderLink.objects.filter(stream=stream, active=True).select_related(
            "binding", "snapshot"
        )
        for job in links:
            data = _safe_provider_binding(job)
            if (
                data.get("kind") != "invoice"
                or data.get("purpose") not in INVOICE_PURPOSES
            ):
                continue
            if not provider_sync.valid_target(job, data):
                continue
            if job.binding.created >= end_at:
                continue
            purpose = PROVIDER_PURPOSE_LABELS.get(data.get("purpose"), "Invoice")
            found, total = _provider_history_events(
                job, data, "Inkvoice", purpose, start_at, end_at
            )
            events.extend(found)
            total_events += total
            facts, item = _provider_facts_by_end(job, end_at)
            if facts is None:
                pending += 1
                continue
            state = facts.get("state")
            if not isinstance(state, str):
                raise Unavailable("An invoice state could not be read.")
            observed += 1
            if state in INVOICE_EXCLUDED_STATES:
                continue
            if item is not None and (freshness is None or item.created < freshness):
                freshness = item.created
            total_amount = facts.get("total")
            applied = facts.get("applied")
            if (
                type(total_amount) is not int
                or total_amount < 0
                or not isinstance(applied, dict)
            ):
                raise Unavailable("An invoice total could not be read.")
            payments = 0
            for amount in applied.values():
                if type(amount) is not int or amount < 0:
                    raise Unavailable("An invoice payment could not be read.")
                payments += amount
            if payments > total_amount:
                raise Unavailable("An invoice payment total needs review.")
            invoiced += total_amount
            paid += payments
        if pending and freshness is None:
            raise Unavailable("Linked invoices are awaiting verification.")
        outstanding = invoiced - paid
        detail = f"{observed} linked invoice observation{'s' if observed != 1 else ''} by range end."
        if pending:
            detail += f" {pending} had no saved observation by range end."
        metrics = [
            _metric(
                key,
                label,
                source,
                "USD",
                basis,
                exclusions,
                freshness,
                tz,
                value=str(amount),
                display=("Partial · " if pending else "") + _usd_display(amount),
                detail=detail,
            )
            for (key, label), amount in zip(
                items, (_usd(invoiced), _usd(paid), _usd(outstanding)), strict=True
            )
        ]
    except Unavailable as exc:
        metrics = [
            _unavailable(key, label, source, "USD", basis, exclusions, tz, str(exc))
            for key, label in items
        ]
        events = []
        total_events = 0
    events.sort(key=lambda row: row["at"], reverse=True)
    return metrics, events[:HISTORY_EVENT_LIMIT], total_events


def _history_financial(generated, cal, start_at, end_at):
    tz = cal["timezone"]
    agreements, agreement_events, agreement_total = _history_agreements(
        generated, cal, start_at, end_at
    )
    invoices, invoice_events, invoice_total = _history_invoices(
        generated, cal, start_at, end_at
    )
    events = sorted(
        agreement_events + invoice_events, key=lambda row: row["at"], reverse=True
    )[:HISTORY_EVENT_LIMIT]
    notes = (
        "Historical USD and agreement values use the latest saved provider snapshot "
        "on or before the range end for each currently valid active link. Older "
        "snapshots are never added together; project and order records are never added. "
        "Missing provider data is unavailable, not zero."
    )
    return _history_section(
        "financial",
        "Financial records",
        "Linked Inkvoice and DocuSeal saved provider observations",
        "Latest saved observation on or before the range end date, plus provider changes recorded in range",
        "Active valid links only; draft and voided invoices excluded; partial and reversed payments follow the current report rules; no live provider calls.",
        notes,
        [agreements, *invoices],
        events,
        agreement_total + invoice_total,
        tz,
    )


def _history_integrations(generated, cal, start_at, end_at):
    from core import mail_sync
    from core.models import InboxItem, InboxStream

    tz = cal["timezone"]
    health = _integration_health(generated, cal)
    current_by_name = {
        provider["name"]: provider for provider in health.get("providers", [])
    }
    rows = []
    total = 0
    configured = 0
    readable = 0
    for provider, label in (
        ("gmail", "Gmail"),
        ("inkvoice", "Inkvoice"),
        ("docuseal", "DocuSeal"),
    ):
        current = current_by_name.get(label, {})
        observation_label = (
            "Mail items recorded" if provider == "gmail" else "Provider observations"
        )
        row = {
            "name": label,
            "configured": bool(current.get("configured")),
            "currentStatus": current.get("status", "unavailable"),
            "lastSuccessfulSync": current.get("lastSuccessfulSync"),
            "openExceptions": current.get("openExceptions"),
            "reason": current.get("reason", ""),
            "observationsInRange": None,
            "observationLabel": observation_label,
            "lastObservationAt": None,
        }
        rows.append(row)
        if not row["configured"]:
            continue
        configured += 1
        _row, payload, reason = _setting(provider)
        stream = None
        if payload is None:
            row["reason"] = row["reason"] or reason
        elif provider == "gmail":
            try:
                account = mail_sync.mailbox(payload)
                stream = InboxStream.objects.filter(
                    provider="gmail", account=account
                ).first()
            except (KeyError, TypeError, ValueError):
                row["reason"] = row["reason"] or "Mailbox could not be read."
        else:
            stream, reason = _stream_from_payload(provider, payload)
            if stream is None:
                row["reason"] = row["reason"] or reason
        if stream is None:
            continue
        base = InboxItem.objects.filter(stream=stream)
        if provider == "gmail":
            base = base.filter(kind="Mail")
        else:
            base = base.filter(kind__in=["Provider change", "Document type"])
        count = base.filter(created__gte=start_at, created__lt=end_at).count()
        latest = (
            base.filter(created__lt=end_at)
            .order_by("-created")
            .values_list("created", flat=True)
            .first()
        )
        row["observationsInRange"] = count
        row["lastObservationAt"] = latest.isoformat() if latest else None
        total += count
        readable += 1
    if not configured:
        metric = _unavailable(
            "history_integration_observations",
            "Recorded provider activity in range",
            "Configured provider sync state",
            "count",
            "Saved provider observations recorded in range",
            "Only configured and verified providers with an active stream; historical configuration state is not reconstructed.",
            tz,
            "No verified integration is enabled.",
        )
    elif not readable:
        metric = _unavailable(
            "history_integration_observations",
            "Recorded provider activity in range",
            "Configured provider sync state",
            "count",
            "Saved provider observations recorded in range",
            "Only configured and verified providers with an active stream; historical configuration state is not reconstructed.",
            tz,
            "No configured integration has an active readable stream.",
        )
    else:
        metric = _count_metric(
            "history_integration_observations",
            "Recorded provider activity in range",
            "Configured provider sync state",
            "Saved mail items or provider change observations recorded in range",
            "Only configured and verified providers with an active stream; observation counts do not represent historical health; historical configuration state is not reconstructed.",
            generated,
            tz,
            total,
            f"{configured} configured integration{'s' if configured != 1 else ''}; current status shown separately.",
        )
    return _history_section(
        "integrations",
        "Integration health",
        "Configured provider sync state and saved provider observations",
        "Recorded observations in range and current provider status",
        "Only configured and verified providers; historical configuration state is not reconstructed. Current health is shown as of report generation.",
        "Observation counts come from saved mail items or provider change records in the range. Current configuration and link health are shown separately; past configuration is not reconstructed.",
        [metric],
        [],
        0,
        tz,
        extra={"providers": rows},
    )


def build_history(from_value=None, to_value=None):
    cal = business_calendar.current()
    generated_at = now()
    generated = generated_at.isoformat()
    today = business_calendar.today(cal)
    start, end, days, start_at, end_at = _history_range(
        from_value, to_value, cal, today
    )
    sections = [
        _history_customers(generated, cal, start_at, end_at),
        _history_pipeline(generated, cal, start_at, end_at),
        _history_projects(generated, cal, start_at, end_at),
        _history_service(generated, cal, start_at, end_at),
        _history_warranties(generated, cal, start_at, end_at, start, end),
        _history_obligations(generated, cal, start_at, end_at),
        _history_financial(generated, cal, start_at, end_at),
        _history_integrations(generated, cal, start_at, end_at),
    ]
    return {
        "generatedAt": generated,
        "businessDate": today.isoformat(),
        "from": start.isoformat(),
        "to": end.isoformat(),
        "days": days,
        "maxDays": HISTORY_MAX_DAYS,
        "timezone": cal["timezone"],
        "timezoneLabel": cal["label"],
        "sections": sections,
    }


@api_view(["GET"])
@permission_classes([BusinessAccess])
def report_endpoint(request):
    return Response(build_report(request.query_params.get("scope")))


@api_view(["GET"])
@permission_classes([BusinessAccess])
def report_history_endpoint(request):
    return Response(
        build_history(request.query_params.get("from"), request.query_params.get("to"))
    )
