"""Mutations run under the shared transaction lock used by customer transfers."""

from datetime import date
import re
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404 as get
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from configuration.calendar import zone, today
from customers.models import Customer
from equipment.api import uid, words
from files import storage
from foundation.policy import Conflict, expect_version, can_operate, require_new_business
from projects.models import Website, Project, Coverage, RenewalDecision, TermRevision
from .models import Allocation, Expense, Work, Mileage, Schedule, Occurrence
from .calculations import occurrence, local_time

CATEGORIES = [
    "Domains",
    "Hosting",
    "Processing fees",
    "Software",
    "Licenses",
    "Equipment",
    "Subcontractors",
    "Travel",
    "Advertising",
    "Office expenses",
    "Other",
]


def check(condition, message="Review the submitted fields."):
    if not condition:
        raise ValidationError(message)


def amount(value):
    check(
        isinstance(value, str) and re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,2})?", value),
        "Enter a positive amount with at most two decimal places.",
    )
    whole, _, fraction = value.partition(".")
    result = int(whole) * 100 + int((fraction + "00")[:2])
    check(result > 0, "Enter a positive value.")
    return result


def day(value, future=False):
    try:
        result = date.fromisoformat(value)
    except (ValueError, TypeError):
        raise ValidationError("Enter a valid calendar date.")
    check(1 < result.year < 9999 and (future or result <= today()), "Check the effective date.")
    return result


def select(model, key):
    row = get(model, pk=uid(key))
    require_new_business(row if model == Customer else row.customer)
    return row


def assign(d, row):
    project = select(Project, d["project"]) if d.get("project") else None
    customer = select(Customer, d["customer"]) if d.get("customer") else None
    check(
        not project or not customer or project.customer_id == customer.pk,
        "Check the project customer.",
    )
    row.project = project
    row.customer = customer or (project.customer if project else None)


def split_list(d):
    raw = d.get("splits", [])
    check(isinstance(raw, list) and len(raw) <= 100)
    result = {}
    for item in raw:
        check(isinstance(item, dict))
        kind = item.get("kind")
        check(kind in ("project", "site", "overhead"))
        key = (
            None
            if kind == "overhead"
            else select(Project if kind == "project" else Website, item.get("id")).pk
        )
        check((kind, key) not in result, "Combine repeated allocations.")
        result[kind, key] = amount(item.get("amount"))
    return result


def existing(row):
    return {
        (
            "project" if a.project_id else "site" if a.site_id else "overhead",
            a.project_id or a.site_id,
        ): a.cents
        for a in row.splits.filter(revision=row.version)
    }


def allocate(row, values):
    check(sum(values.values()) <= row.cents, "Allocations exceed the source amount.")
    if sum(values.values()) < row.cents:
        values = {**values, ("unallocated", None): row.cents - sum(values.values())}
    return values


def save_splits(row, values):
    source = row._meta.model_name
    Allocation.objects.bulk_create(
        [
            Allocation(
                **{source: row},
                revision=row.version,
                cents=n,
                project_id=key if kind == "project" else None,
                site_id=key if kind == "site" else None,
                overhead=kind == "overhead",
            )
            for (kind, key), n in values.items()
            if kind != "unallocated"
        ]
    )


def validate_scope(row, values, d):
    customers = {c for c in (row.customer_id,row.site.customer_id if row.site_id else None) if c}
    for model,kind in [(Project,"project"),(Website,"site")]:
        ids = [pk for k,pk in values if k==kind]
        if ids:
            customers.update(model.objects.filter(pk__in=ids).values_list("customer_id",flat=True))
    check(len(customers)<=1 or d.get("shared") is True, "Confirm a shared cost across customers.")
    if row.status=="Posted" and values.get(("unallocated",None)):
        check(d.get("allowRemainder") is True,"Confirm that the remainder stays unallocated.")


def credit_limits(source, values):
    balance = allocate(source, existing(source))
    for other in Expense.objects.filter(credit=source, status="Posted").prefetch_related("splits"):
        for key, n in allocate(other, existing(other)).items():
            balance[key] = balance.get(key, 0) - n
    check(
        all(n <= balance.get(key, 0) for key, n in values.items()),
        "Credit exceeds the remaining expense allocation.",
    )


def expense(d, reason):
    from .sources import bind, release, reserved
    from .models import SourceClaim
    if d["action"] in ("expense", "link"):
        for field in ("renewal", "occurrence"):
            if d.get(field):
                claim = SourceClaim.objects.filter(released=None, **{field:uid(d[field])}).first()
                if claim:
                    reserved(claim)

    def warn(matches):
        if words(d, "duplicateReason", 500).strip():
            return
        candidates = list(matches.order_by("pk").values("id", "reference", "status").distinct()[:5])
        if candidates:
            raise Conflict(dict(code="possible_duplicate", candidates=candidates,
                detail="Possible duplicate. Review existing entries or explain the separate charge."))
    action = d["action"]
    if action in ("expense", "credit"):
        row = Expense()
        row.reference = "EXP-" + row.pk.hex[:12].upper()
        if action == "credit":
            source = get(Expense, pk=uid(d.get("id")), status="Posted", credit=None)
            expect_version(source.version, d.get("version"))
            row.credit = source
            row.customer, row.site, row.service = source.customer, source.site, source.service
            row.category, row.vendor = source.category, source.vendor
    else:
        row = get(Expense.objects.select_for_update(), pk=uid(d.get("id")),discarded=False)
        expect_version(row.version, d.get("version"))
        check(row.status != "Reversed", "This entry has already been reversed.")
        values = existing(row)
        row.version += 1
        if action == "discard":
            check(row.status=="Draft" and reason, "Explain why you are discarding this draft.")
            row.discarded = True
            release(row)
            row.save()
            save_splits(row,values)
            return row
        if action == "link":
            check(row.status=="Posted" and not row.credit_id and bool(d.get("renewal")) != bool(d.get("occurrence")))
            check(not Expense.objects.filter(credit=row,status="Posted").exists(),"Review credited payments first.")
            check(not row.claims.filter(released=None, **{("renewal" if d.get("renewal") else "occurrence")+"__isnull":False}).exists())
            bind(row,d,values)
            save_splits(row, values)
            return row
        check(
            not Expense.objects.filter(credit=row, status="Posted").exists(),
            "Review linked credits first.",
        )
        if action == "reverse":
            check(
                row.status == "Posted" and reason, "Choose a posted entry and explain the reversal."
            )
            release(row)
            row.status = "Reversed"
            row.save()
            save_splits(row, values)
            return row
        check(action in ("correct", "post", "allocate") and not row.credit_id)
        if action == "allocate":
            check(row.status == "Posted" and reason, "Explain the allocation change.")
            values = allocate(row,split_list(d))
            bind(row,d,values)
            validate_scope(row,values,d)
            save_splits(row,values)
            return row
        check(
            (action == "post" and row.status == "Draft")
            or (action == "correct" and row.status == "Posted" and reason),
            "Select a draft to post or explain the correction.",
        )
    if action != "credit":
        row.vendor = words(d, "vendor", 180, True)
        row.category = words(d, "category", 48, True)
        check(row.category in CATEGORIES)
        if "customer" in d:
            row.customer = select(Customer, d["customer"]) if d["customer"] else None
        if "site" in d:
            row.site = select(Website, d["site"]) if d["site"] else None
        check(
            not row.site_id or not row.customer_id or row.site.customer_id == row.customer_id,
            "Check the site customer.",
        )
        if d.get("service"):
            check(row.site_id and not row.renewal_id)
            row.service = get(
                Coverage, site=row.site, service_id=uid(d["service"]), ended=None
            ).service
        if "service" in d and not d["service"] and not row.claims.filter(renewal__isnull=False).exists():
            row.service = None
    row.cents = amount(d.get("amount"))
    row.transaction = words(d, "transaction", 180)
    row.description = words(d, "description", 2000)
    row.status = "Draft" if action == "expense" and d.get("draft") is True else "Posted"
    row.paid = day(d.get("paid")) if row.status == "Posted" or d.get("paid") else None
    values = allocate(row, split_list(d))
    validate_scope(row,values,d)
    if row.status == "Posted":
        check(d.get("confirmed") is True, "Confirm the actual payment or credit.")
        if row.credit_id:
            check(
                row.paid >= source.paid and reason, "Check the credit date and explain the credit."
            )
            credit_limits(source, values)
        duplicates = Expense.objects.filter(
            status="Posted", vendor__iexact=row.vendor, credit_id=row.credit_id
        ).exclude(pk=row.pk)
        similar = Q(paid=row.paid, cents=row.cents)
        if row.transaction:
            similar |= Q(transaction__iexact=row.transaction)
        warn(duplicates.filter(similar))
    if not row.credit_id:
        if d.get("renewal") or d.get("occurrence"):
            possible = Expense.objects.filter(status="Draft",discarded=False,vendor__iexact=row.vendor,
                category=row.category,claims__released=None,claims__isnull=False).exclude(pk=row.pk)
            warn(possible)
        bind(row,d,values)
    else:
        row.save()
    save_splits(row, values)
    return row


def schedule(d):
    if d.get("id"):
        row = get(Schedule, pk=uid(d["id"]))
        expect_version(row.version, d.get("version"))
        values = existing(row)
        row.version += 1
        if d["action"] == "pause":
            check(type(d.get("paused")) is bool)
            row.paused = d["paused"]
        else:
            values = split_list(d)
            row.cents = amount(d.get("amount"))
    else:
        check(d["action"] == "schedule")
        anchor = day(d.get("anchor"), True)
        until = day(d["until"], True) if d.get("until") else None
        check(not until or until >= anchor)
        interval = d.get("interval")
        check(type(interval) is int and interval in (1, 3, 6, 12))
        row = Schedule(
            vendor=words(d, "vendor", 180, True),
            category=words(d, "category", 48, True),
            anchor=anchor,
            next_due=anchor,
            until=until,
            interval=interval,
            cents=amount(d.get("amount")),
        )
        check(row.category in CATEGORIES)
        values = split_list(d)
    row.save()
    save_splits(row, allocate(row, values))
    return row


@transaction.atomic
def periods():
    storage.lock()
    now = today()
    at = timezone.now()
    rows = Schedule.objects.filter(paused=False,next_due__lte=now).filter(
        Q(retry_at=None)|Q(retry_at__lte=at)).order_by("next_due","pk")
    for item in rows[:100]:
        try:
            with transaction.atomic():
                advance(item,now)
                if item.failures:
                    Schedule.objects.filter(pk=item.pk).update(failures=0,retry_at=None)
        except Exception:
            from datetime import timedelta
            Schedule.objects.filter(pk=item.pk).update(failures=item.failures+1,
                retry_at=at+timedelta(minutes=2**min(item.failures+1,9)))


def advance(item,now):
    values = existing(item)
    for _ in range(12):
        due = item.next_due
        if not due or due > now:
            break
        row, created = Occurrence.objects.get_or_create(
            schedule=item, nominal=due, defaults={"expected": item.cents}
        )
        if created:
            save_splits(row, values)
        index = (
            (due.year - item.anchor.year) * 12 + due.month - item.anchor.month
        ) // item.interval
        next_due = occurrence(item.anchor, item.interval, index + 1)
        item.next_due = None if item.until and next_due > item.until else next_due
    item.save(update_fields=["next_due"])
def labor(d, actor, reason):
    action = d["action"]
    at = timezone.now().replace(microsecond=0)
    tz = zone()
    if action == "mileage":
        trip = Mileage(
            actor=actor,
            day=day(d.get("day")),
            hundredths=amount(d.get("miles")),
            purpose=words(d, "purpose", 240, True),
            notes=words(d, "notes", 2000),
        )
        assign(d, trip)
        trip.save()
        return trip
    if action in ("stop", "switch", "adjust"):
        query = (
            Work.objects.all()
            if can_operate(actor) and action == "stop"
            else Work.objects.filter(actor=actor)
        )
        row = get(query, pk=uid(d.get("id")))
        if action == "stop" and row.end:
            return row
        expect_version(row.version, d.get("version"))
        row.version += 1
        if action != "adjust":
            check(row.seconds is None and at > row.start, "Timer has no elapsed time.")
            check(
                row.actor_id == actor.pk or (not row.actor.is_active and reason),
                "Explain stopping this disabled account’s timer.",
            )
            check(
                action != "switch" or d.get("confirmed") is True,
                "Confirm stopping the active timer.",
            )
            row.end = at
            row.seconds = int((at - row.start).total_seconds())
            row.save()
            if action == "stop":
                return row
        else:
            check(row.seconds and reason, "Explain the correction to this saved entry.")
    if action != "adjust":
        row = Work(actor=actor)
    row.project = select(Project, d.get("project"))
    row.category = words(d, "category", 100, True)
    row.notes = words(d, "notes", 2000)
    if action in ("start", "switch"):
        row.start = at
        row.end = row.seconds = None
    elif d.get("start") or d.get("end"):
        try:
            row.start = local_time(words(d, "start", 32, True), tz, d.get("startFold"))
            row.end = local_time(words(d, "end", 32, True), tz, d.get("endFold"))
        except (ValueError, OverflowError) as exc:
            raise ValidationError(str(exc))
        check(row.start < row.end <= at, "Check the start and end times.")
        row.seconds = int((row.end - row.start).total_seconds())
    else:
        row.day = day(d.get("day"))
        row.start = row.end = None
        row.seconds = d.get("seconds")
        check(type(row.seconds) is int and 0 < row.seconds <= 86400, "Use 1 to 86,400 seconds.")
        if (
            Work.objects.filter(
                actor=actor, project=row.project, start=None, day=row.day, seconds=row.seconds
            )
            .exclude(pk=row.pk)
            .exists()
        ):
            check(
                d.get("confirmed") is True, "Similar duration already saved. Confirm both entries."
            )
    if row.start:
        row.day = row.start.astimezone(tz).date()
        clashes = (
            Work.objects.filter(actor=actor, start__isnull=False)
            .exclude(pk=row.pk)
            .filter(Q(end=None) | Q(end__gt=row.start))
        )
        if row.end:
            clashes = clashes.filter(start__lt=row.end)
        if clashes.exists():
            raise Conflict("Work overlaps a saved interval or active timer.")
    row.save()
    return row


def payment_review(d, reason):
    from core.models import ProviderLink
    from .calculations import read_evidence
    from .models import PaymentReview, PaymentShare

    check(reason, "Explain the verified assignment.")
    snapshot = uid(d.get("snapshot"))
    get(ProviderLink.objects.select_for_update(), snapshot_id=snapshot, active=True)
    key = words(d, "identity", 64, True)
    source = next(
        (
            r
            for r in read_evidence(timezone.now())["payments"]
            if r["identity"] == key and r["snapshot"] == snapshot
        ),
        None,
    )
    if not source or source["stale"]:
        raise Conflict("Refresh the payment evidence before allocating.")
    expect_version(source["version"], d.get("version"))
    splits = split_list(d)
    check(
        source["cents"] > 0 and sum(splits.values()) <= source["cents"],
        "Shares exceed the verified amount.",
    )
    check(
        all(
            kind == "project"
            and Project.objects.filter(pk=pk, customer_id=source["customer"]).exists()
            for kind, pk in splits
        ),
        "Choose projects belonging to the verified customer.",
    )
    row = PaymentReview.objects.create(
        identity=key, snapshot_id=snapshot, cents=source["cents"], version=source["version"] + 1
    )
    PaymentShare.objects.bulk_create(
        [PaymentShare(review=row, project_id=pk, cents=n) for (_, pk), n in splits.items()]
    )
    return row
