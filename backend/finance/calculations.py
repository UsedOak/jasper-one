"""Cash and observation bases are deliberately separate."""

from calendar import monthrange
from datetime import date, datetime, UTC, timedelta, time
from decimal import Decimal, ROUND_HALF_UP
from django.utils.crypto import salted_hmac


def summarize(collections, costs, seconds, running=False):
    contribution = margin = hourly = None
    if collections is not None and costs is not None:
        contribution = collections - costs
        if collections > 0:
            margin = str(
                (Decimal(contribution) * 100 / collections).quantize(Decimal(".01"), ROUND_HALF_UP)
            )
        if seconds and not running:
            hourly = int(
                (Decimal(contribution) * 3600 / seconds).quantize(Decimal(1), ROUND_HALF_UP)
            )
    return dict(contribution=contribution, margin=margin, hourly=hourly)


def occurrence(anchor, interval, index):
    year, month = divmod(anchor.year * 12 + anchor.month - 1 + interval * index, 12)
    return date(year, month + 1, min(anchor.day, monthrange(year, month + 1)[1]))


def local_time(value, zone, fold=None):
    wall = datetime.fromisoformat(value)
    if wall.tzinfo or wall.microsecond:
        raise ValueError("Use local time to the second.")
    choices = {}
    for n in (0, 1):
        instant = wall.replace(tzinfo=zone, fold=n).astimezone(UTC)
        if instant.astimezone(zone).replace(tzinfo=None) == wall:
            choices[n] = instant
    if not choices:
        raise ValueError("This local time does not exist.")
    if choices[0] != choices[1] and fold not in (0, 1):
        raise ValueError("Choose the first or second occurrence of this local time.")
    return choices[fold or 0]


def midnight(day, zone):
    return datetime.combine(day, time.min, tzinfo=zone).astimezone(UTC)


def seconds_in_period(start, end, first, until, zone):
    duration = min(end.astimezone(UTC), midnight(until, zone)) - max(
        start.astimezone(UTC), midnight(first, zone)
    )
    return max(0, duration.days * 86400 + duration.seconds)


def evidence(account, records, origins, at):
    from core.provider_sync import CLOSED

    applications = {}
    seen = {}
    conflicts = set()
    reasons = set()
    excluded = 0
    for binding, facts, job in records:
        if facts.get("trial") or facts.get("state") in ("draft", "voided"):
            excluded += 1
            continue
        applied, total = facts.get("applied"), facts.get("total")
        if (
            binding.get("kind") != "invoice"
            or not facts.get("state")
            or not job.checked
            or job.checked > at
            or job.problem
            or job.failures
            or not isinstance(applied, dict)
            or type(total) != int
            or any(
                not isinstance(key, str) or not key or type(n) != int or n < 0
                for key, n in applied.items()
            )
            or sum(applied.values()) > total
        ):
            excluded += 1
            reasons.add("verification_required")
            continue
        stale = at - job.checked > timedelta(minutes=35 if facts["state"] in CLOSED else 5)
        if stale:
            reasons.add("stale_observation")
        project = job.target if job.subject == "project" else None
        if job.subject == "opportunity":
            candidates = origins.get(job.target, [])
            if len(candidates) == 1:
                project = candidates[0]
        for key, cents in applied.items():
            applications.setdefault(key,set()).add(job.identity)
            if len(applications[key]) > 1:
                reasons.add("multi_invoice_payment_review")
            identity = salted_hmac(
                "finance.payment", f"{account}:{job.identity}:{key}", algorithm="sha256"
            ).hexdigest()
            entry = dict(
                identity=identity,
                stale=stale,
                customer=binding.get("customer"),
                project=project,
                cents=cents,
                checked=job.checked,
                snapshot=job.snapshot_id,
                invoice=job.identity,
                account=account,
            )
            prior = seen.get(identity)
            if prior and (prior["cents"], prior["project"]) != (cents, project):
                conflicts.add(identity)
            if not prior or prior["checked"] < entry["checked"]:
                seen[identity] = entry
    for key in conflicts:
        del seen[key]
        reasons.add("conflicting_payment")
        excluded += 1
    payments = list(seen.values())
    if any(p["project"] is None for p in payments):
        reasons.add("allocation_review")
    if payments:
        reasons.update(
            [
                "payment_date_missing",
                "gross_basis_unknown",
                "tax_unknown",
                "refunds_unknown",
                "fee_basis_unknown",
            ]
        )
    else:
        reasons.add("no_verified_payments")
    return dict(
        payments=payments,
        oldest=min((p["checked"] for p in payments), default=None),
        collections=None,
        undated=sum(p["cents"] for p in payments) if payments else None,
        reasons=sorted(reasons),
        excluded=excluded,
    )


def read_evidence(at):
    from foundation.reporting import _provider_records, INVOICE_PURPOSES, Unavailable
    from core.provider_sync import configuration
    from django.core.exceptions import PermissionDenied
    from projects.models import Project

    try:
        configured = configuration("inkvoice")
        stream = configured[1] if configured else None
        floor = stream.eligible_from if stream else None
    except (KeyError, ValueError, TypeError, PermissionDenied):
        stream = None
    if not stream or not floor:
        return dict(evidence(None, [], {}, at), reasons=["inkvoice_unavailable"])
    try:
        rows, _, pending = _provider_records(stream, "invoice", INVOICE_PURPOSES)
    except Unavailable:
        return dict(evidence(None, [], {}, at), reasons=["verification_required"])
    eligible = []
    for binding, facts, job in rows:
        try:
            created = datetime.fromisoformat(facts.get("created"))
            if (
                floor <= created <= at
                and job.snapshot.stream_id == stream.pk
                and job.snapshot.created >= floor
                and job.checked
                and floor <= job.checked <= at
            ):
                eligible.append((binding, facts, job))
                continue
        except (TypeError, ValueError):
            pass
        pending += 1
    rows = eligible
    targets = {job.target for _, _, job in rows if job.subject == "opportunity"}
    origins = {}
    from django.db.models import F

    for key, project in Project.objects.filter(
        origin_id__in=targets, customer_id=F("origin__customer_id")
    ).values_list("origin_id", "pk"):
        origins.setdefault(key, []).append(project)
    result = evidence(stream.account, rows, origins, at)
    if pending:
        result["excluded"] += pending
        result["reasons"].append("verification_pending")
    apply_reviews(result)
    return result


def apply_reviews(result):
    from .models import PaymentReview
    from django.db.models import Prefetch
    from .models import PaymentShare

    payments = {p["identity"]: p for p in result["payments"]}
    latest = (
        PaymentReview.objects.filter(identity__in=payments)
        .order_by("identity", "-version")
        .distinct("identity")
    )
    reviews = {
        r.identity: r
        for r in latest.prefetch_related(
            Prefetch(
                "shares", queryset=PaymentShare.objects.select_related("project").order_by("pk")
            )
        )
    }
    reasons = set(result["reasons"]) - {"allocation_review"}
    for key, p in payments.items():
        prior = reviews.get(key)
        p.update(version=prior.version if prior else 0, shares=[], remainder=0)
        if prior:
            p["project"] = None
            shares = list(prior.shares.all())
            if prior.snapshot_id != p["snapshot"] or prior.cents != p["cents"] or any(
                str(s.project.customer_id) != p["customer"] for s in shares
            ):
                reasons.add("allocation_changed")
            else:
                p["shares"] = [
                    dict(id=s.project_id, name=s.project.name, cents=s.cents, kind="project")
                    for s in shares
                ]
        if not p["project"]:
            p["remainder"] = p["cents"] - sum(s["cents"] for s in p["shares"])
            if p["remainder"]:
                reasons.add("allocation_review")
    result["reasons"] = sorted(reasons)
