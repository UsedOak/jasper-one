"""One read path for internal reports and revalidated CSV downloads."""

from collections import defaultdict
import csv
from datetime import date, timedelta
import json, re
from django.core.serializers.json import DjangoJSONEncoder
from django.db.models import Q, F, Sum, Prefetch
from django.http import HttpResponse
from django.shortcuts import get_object_or_404 as get
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from configuration.calendar import zone, today
from customers.models import Customer
from equipment.api import uid, words
from files import storage
from foundation.policy import Conflict, is_owner
from foundation.ledger import record_audit_event
from projects.models import Project, Website, Coverage
from .writes import check, CATEGORIES
from .models import Allocation, Expense, Work, Mileage, Receipt, Revision, Schedule, Occurrence
from .calculations import occurrence, midnight, seconds_in_period, summarize, read_evidence


def page(rows, d, size=25):
    index = d.get("page", 1)
    check(type(index) is int and 1 <= index <= 100000)
    result = list(rows[(index - 1) * size : index * size + 1])
    return result[:size], len(result) > size


def split_data(row):
    return [
        dict(
            kind="project" if a.project_id else "site" if a.site_id else "overhead",
            id=a.project_id or a.site_id,
            name=a.project.name
            if a.project_id
            else a.site.name + " · " + a.site.domain
            if a.site_id
            else "Overhead",
            cents=a.cents,
        )
        for a in row.splits.all()
        if a.revision == row.version
    ]


def splits():
    return Prefetch(
        "splits",
        queryset=Allocation.objects.select_related("project", "site").order_by("created", "pk"),
    )


def choices(d, owner):
    q = words(d, "q", 180)
    index = d.get("page", 1)
    check(type(index) is int and 1 <= index <= 100000)

    def options(rows, render):
        return dict(
            count=rows.count(), items=[render(r) for r in rows[(index - 1) * 24 : index * 24]]
        )

    kind = words(d, "kind", 20)
    models = {"project": Project, "customer": Customer, "site": Website}
    if kind == "expense" and owner:
        rows = (
            Expense.objects.filter(status="Posted", credit=None, renewal=None, occurrence=None)
            .filter(Q(vendor__icontains=q) | Q(reference__icontains=q))
            .order_by("-paid", "pk")
        )
        return options(
            rows, lambda r: dict(id=r.pk, name=f"{r.reference} · {r.vendor}", version=r.version)
        )
    if kind == "service" and owner:
        rows = (
            Coverage.objects.filter(site_id=uid(d.get("site")), ended=None)
            .filter(
                Q(service__provider__icontains=q)
                | Q(service__resource__icontains=q)
                | Q(service__category__icontains=q)
            )
            .select_related("service")
            .order_by("pk")
        )
        return options(
            rows,
            lambda c: dict(
                id=c.service_id,
                name=f"{c.service.category} · {c.service.provider} · {c.service.resource}",
            ),
        )
    check(kind in models)
    match = Q(name__icontains=q)
    if kind == "site":
        match |= Q(domain__icontains=q)
    rows = models[kind].objects.filter(match).order_by("name", "pk")
    if kind == "customer":
        rows = rows.filter(retirement=None).exclude(status__in=["Archived", "Do Not Engage"])
    else:
        rows = (
            rows.select_related("customer")
            .filter(customer__retirement=None)
            .exclude(customer__status__in=["Archived", "Do Not Engage"])
        )
    return options(
        rows,
        lambda r: dict(
            id=r.pk,
            name=r.name
            + " · "
            + (
                r.reference
                if kind == "customer"
                else r.customer.name + " · " + (r.reference if kind == "project" else r.domain)
            ),
        ),
    )


def scoped(d):
    project = get(Project, pk=uid(d["project"])) if d.get("project") else None
    first = until = None
    if d.get("month") or not project:
        try:
            first = date.fromisoformat((words(d, "month", 7) or today().isoformat()[:7]) + "-01")
            until = occurrence(first, 1, 1)
            check(1 < first.year < 9999)
        except ValueError:
            raise ValidationError("Check the month.")
    return project, first, until


def period(rows, first, until, field="day"):
    return rows.filter(**{field + "__gte": first, field + "__lt": until}) if first else rows


def labor_data(actor, owner, project, first, until, tz, at, d):
    work = Work.objects.select_related("project", "actor")
    miles = Mileage.objects.select_related("project", "actor")
    if not owner:
        work = work.filter(actor=actor)
        miles = miles.filter(actor=actor)
    active = work.filter(seconds=None)
    if project:
        work = work.filter(project=project)
        miles = miles.filter(project=project)
    miles = period(miles, first, until)
    if first:
        work = work.filter(
            Q(start=None, day__gte=first, day__lt=until)
            | (Q(start__lt=midnight(until, tz)) & (Q(end__gt=midnight(first, tz)) | Q(end=None)))
        )
    running = work.filter(seconds=None).exists()
    work = work.exclude(seconds=None)
    grouped = defaultdict(int)
    names = {}
    for row in work.iterator(chunk_size=300):
        grouped[str(row.project_id)] += (
            seconds_in_period(row.start, row.end, first, until, tz)
            if first and row.start
            else row.seconds
        )
        names[str(row.project_id)] = row.project.name

    def show(r):
        return dict(
            id=r.pk,
            version=r.version,
            project=r.project_id,
            name=r.project.name,
            category=r.category,
            actor=r.actor.username,
            own=r.actor_id == actor.pk,
            disabled=not r.actor.is_active,
            day=r.day,
            start=r.start,
            end=r.end,
            seconds=r.seconds,
            periodSeconds=(
                seconds_in_period(r.start, r.end, first, until, tz)
                if first and r.start and r.end
                else r.seconds
            ),
            notes=r.notes,
            long=bool(r.start and (r.end or at) - r.start > timedelta(hours=12)),
        )

    entries, more = page(work.order_by("-day", "-created", "pk"), d)
    journeys, more_miles = page(miles.order_by("-day", "-created", "pk"), d)
    timer = active.filter(actor=actor).first()
    return (
        dict(
            seconds=sum(grouped.values()),
            miles=miles.aggregate(n=Sum("hundredths"))["n"] or 0,
            running=running,
            timer=show(timer) if timer else None,
            abandoned=[show(r) for r in active.filter(actor__is_active=False)[:50]]
            if owner
            else [],
            work=[show(r) for r in entries],
            trips=[
                dict(
                    id=r.pk,
                    day=r.day,
                    purpose=r.purpose,
                    actor=r.actor.username,
                    hundredths=r.hundredths,
                    project=r.project.name if r.project else None,
                )
                for r in journeys
            ],
            more=more or more_miles,
        ),
        grouped,
        names,
    )


def register(d, project, first, until):
    rows = Expense.objects.select_related("site", "customer", "service", "credit").prefetch_related(
        splits(), Prefetch("receipts", queryset=Receipt.objects.order_by("-number"))
    )
    if project:
        rows = rows.filter(
            pk__in=Allocation.objects.filter(
                project=project, revision=F("expense__version")
            ).values("expense_id")
        )
    if first and not d.get("all"):
        rows = rows.filter(Q(paid__gte=first, paid__lt=until) | Q(status="Draft"))
    if d.get("q"):
        q = words(d, "q", 120)
        rows = rows.filter(
            Q(vendor__icontains=q) | Q(reference__icontains=q) | Q(transaction__icontains=q)
        )
    rows, more = page(rows.order_by("-created", "pk"), d)
    result = []
    for row in rows:
        result.append(
            dict(
                id=row.pk,
                version=row.version,
                reference=row.reference,
                category=row.category,
                vendor=row.vendor,
                paid=row.paid,
                cents=row.cents,
                description=row.description,
                transaction=row.transaction,
                status=row.status,
                credit=row.credit.reference if row.credit_id else None,
                customer=row.customer.name if row.customer_id else None,
                site=row.site.name if row.site_id else None,
                service=row.service.provider if row.service_id else None,
                splits=split_data(row),
                receipts=[dict(id=r.pk, name=r.name, number=r.number) for r in row.receipts.all()],
            )
        )
    return dict(items=result, more=more)


def review(d):
    schedules, more = page(
        Schedule.objects.prefetch_related(splits()).order_by("next_due", "pk"), d
    )
    due, more_due = page(
        Occurrence.objects.filter(state="Review")
        .select_related("schedule")
        .prefetch_related(splits())
        .order_by("nominal", "pk"),
        d,
    )
    from projects.models import RenewalDecision

    forecast, more_forecast = page(
        RenewalDecision.objects.filter(
            service__payer="Jasper", service__state="Active", coverage=None
        )
        .exclude(state="Resolved")
        .select_related("service")
        .order_by("due", "pk"),
        d,
    )
    history, more_history = page(
        Occurrence.objects.exclude(state="Review")
        .select_related("schedule")
        .order_by("-nominal", "pk"),
        d,
    )
    return dict(
        more=more or more_due or more_forecast or more_history,
        history=[
            dict(id=r.pk, vendor=r.schedule.vendor, nominal=r.nominal, state=r.state)
            for r in history
        ],
        forecasts=[
            dict(
                id=r.pk,
                vendor=r.service.provider,
                category=r.service.category,
                cents=r.service.expected_cents,
                due=r.due,
            )
            for r in forecast
        ],
        schedules=[
            dict(
                id=r.pk,
                version=r.version,
                vendor=r.vendor,
                category=r.category,
                cents=r.cents,
                anchor=r.anchor,
                interval=r.interval,
                next=r.next_due,
                paused=r.paused,
                until=r.until,
                splits=split_data(r),
            )
            for r in schedules
        ],
        occurrences=[
            dict(
                id=r.pk,
                version=r.version,
                vendor=r.schedule.vendor,
                category=r.schedule.category,
                cents=r.expected,
                nominal=r.nominal,
                splits=split_data(r),
            )
            for r in due
        ],
    )


def summary(actor, d, project, first, until):
    at = timezone.now()
    tz = zone()
    owner = is_owner(actor)
    labor, hours, names = labor_data(actor, owner, project, first, until, tz, at, d)
    result = dict(
        labor=labor,
        administrator=owner,
        asOf=at,
        zone=str(tz),
        first=first,
        until=until,
        project=project.name if project else None,
    )
    if not owner:
        return result
    rows = period(Expense.objects.filter(status="Posted"), first, until, "paid").prefetch_related(
        splits()
    )
    if project:
        rows = rows.filter(
            pk__in=Allocation.objects.filter(
                project=project, revision=F("expense__version")
            ).values("expense_id")
        )
    breakdown = defaultdict(int)
    sites = defaultdict(int)
    costs = defaultdict(int)
    unallocated = overhead = total = 0
    basis = []
    for row in rows.order_by("pk").iterator(chunk_size=300):
        sign = -1 if row.credit_id else 1
        remainder = row.cents
        applied = 0
        for s in split_data(row):
            n = s["cents"]
            remainder -= n
            if s["kind"] == "project":
                names[str(s["id"])] = s["name"]
                costs[str(s["id"])] += sign * n
                if project and s["id"] == project.pk:
                    applied += n
            elif s["kind"] == "site":
                sites[s["name"]] += sign * n
            else:
                overhead += sign * n
        unallocated += sign * remainder
        value = applied if project else row.cents
        if value:
            total += sign * value
            breakdown[row.category] += sign * value
            basis.append(
                (row.reference, row.version, sign * value, row.paid, row.category, row.vendor)
            )
    observed = read_evidence(at)
    # Only independently verified dated cash events can enter the cash calculation.
    from .cash import reconcile

    cash = reconcile(
        observed.pop("cash", ()),
        complete=observed.pop("complete", False),
        first=first,
        until=until,
        project=project.pk if project else None,
    )
    observed["collections"] = cash["collections"]
    observed["known"] = cash["known"]
    observed["excluded"] += cash["excluded"]
    observed["reasons"] = sorted(set(observed["reasons"] + cash["reasons"]))
    if project:
        relevant = []
        for payment in observed["payments"]:
            share = (
                payment["cents"]
                if payment["project"] == project.pk
                else sum(s["cents"] for s in payment["shares"] if s["id"] == project.pk)
            )
            if share:
                relevant.append(dict(payment, cents=share))
        observed["undated"] = sum(p["cents"] for p in relevant) if relevant else None
        observed["payments"] = relevant
        observed["oldest"] = min((p["checked"] for p in relevant), default=None)
    result.update(
        categories=CATEGORIES,
        costs=total,
        breakdown=breakdown,
        source=basis,
        evidence=observed,
        basis="Posted USD expenses by payment date. Inkvoice applications are undated.",
        **summarize(observed["collections"], total, labor["seconds"], labor["running"]),
    )
    if not project:
        result.update(
            sites=sites,
            unallocated=unallocated,
            overhead=overhead,
            comparisons=[
                dict(id=k, name=names[k], costs=costs[k], seconds=hours[k]) for k in sorted(names)
            ],
        )
    return result


def dollars(n):
    return ("-" if n < 0 else "") + f"{abs(n) // 100}.{abs(n) % 100:02}"


def download(result):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="operating-report.csv"'
    writer = csv.writer(response)

    def text(value):
        s = str(value or "")
        return (
            "'" + s
            if re.match(r"^[\s\x00-\x1f]*[=+@-]", s) or s.startswith(("\t", "\r", "\n"))
            else s
        )

    writer.writerow(["Scope", "From", "Until (exclusive)", "Timezone", "As of", "Basis"])
    writer.writerow(
        [
            text(result["project"] or "Business"),
            result["first"],
            result["until"],
            result["zone"],
            result["asOf"],
            result["basis"],
        ]
    )
    writer.writerow(
        ["Posted USD", "Seconds", "Miles", "Collections", "Contribution", "Evidence review"]
    )
    writer.writerow(
        [
            dollars(result["costs"]),
            result["labor"]["seconds"],
            dollars(result["labor"]["miles"]),
            dollars(result["evidence"]["collections"])
            if result["evidence"]["collections"] is not None
            else "Unavailable",
            dollars(result["contribution"])
            if result["contribution"] is not None
            else "Unavailable",
            ", ".join(result["evidence"]["reasons"]),
        ]
    )
    writer.writerow(
        [
            "Verified undated applications USD",
            "Oldest verification",
            "Excluded",
            "Hourly USD",
            "Margin %",
        ]
    )
    observed = result["evidence"]
    writer.writerow(
        [
            dollars(observed["undated"]) if observed["undated"] is not None else "Unavailable",
            observed["oldest"],
            observed["excluded"],
            dollars(result["hourly"]) if result["hourly"] is not None else "Unavailable",
            result["margin"] if result["margin"] is not None else "Unavailable",
        ]
    )
    if not result["project"]:
        writer.writerow(["Overhead USD", "Unallocated USD"])
        writer.writerow([dollars(result["overhead"]), dollars(result["unallocated"])])
        writer.writerow(["Project", "Cost USD", "Labor seconds"])
        for item in result["comparisons"]:
            writer.writerow([text(item["name"]), dollars(item["costs"]), item["seconds"]])
        writer.writerow(["Website operations", "Cost USD"])
        for name, n in result["sites"].items():
            writer.writerow([text(name), dollars(n)])
    writer.writerow(["Reference", "Version", "Posted USD", "Date", "Category", "Vendor"])
    for ref, version, n, paid, category, vendor in result["source"]:
        writer.writerow([ref, version, dollars(n), paid, category, text(vendor)])
    return response


def read(actor, d):
    owner = is_owner(actor)
    action = d["action"]
    if action == "choices":
        return Response(choices(d, owner))
    if action != "summary" and not owner:
        raise PermissionDenied()
    if action == "history":
        rows, more = page(
            Revision.objects.filter(subject=uid(d.get("id")))
            .select_related("actor")
            .order_by("-created"),
            d,
        )
        return Response(
            dict(
                items=[
                    dict(
                        action=r.action,
                        created=r.created,
                        actor=r.actor.username,
                        reason=r.reason,
                        snapshot=r.snapshot,
                    )
                    for r in rows
                ],
                more=more,
            )
        )
    if action == "review":
        return Response(review(d))
    project, first, until = scoped(d)
    if action == "register":
        return Response(register(d, project, first, until))
    if action == "download":
        storage.lock()
    result = summary(actor, d, project, first, until)
    if owner:
        digest = storage.sha(
            json.dumps(
                {k: v for k, v in result.items() if k != "asOf"},
                sort_keys=True,
                cls=DjangoJSONEncoder,
            ).encode()
        )
        if action == "download":
            if d.get("preview") != digest:
                raise Conflict("Report changed. Refresh the preview before downloading.")
            response = download(result)
            record_audit_event(
                actor=actor,
                action="internal_report.exported",
                metadata={"format": "csv", "report": "operating", "preview": digest},
            )
            return response
        result["preview"] = digest
        result["source"] = result["source"][:25]
        payments, more = page(result["evidence"]["payments"], d)
        result["evidence"].update(payments=payments, more=more)
    return Response(result)
