"""One read path for internal reports and revalidated CSV downloads."""

from collections import defaultdict
import csv
from datetime import date, timedelta
import hashlib, json, re
from django.core import signing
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
from foundation.policy import Conflict, can_operate
from foundation.ledger import record_audit_event
from projects.models import Project, Website, Coverage
from .writes import check, CATEGORIES
from .models import SourceClaim, Allocation, Expense, Work, Mileage, Receipt, Revision, Schedule, Occurrence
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
            name=a.project.name+" · "+a.project.reference
            if a.project_id
            else a.site.name + " · " + a.site.domain
            if a.site_id
            else "Overhead",
            cents=a.cents,
        )
        for a in row.splits.all()
        if a.revision == (1 if isinstance(row,Occurrence) else row.version)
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
    renewal = d.get("renewal")
    if renewal:
        if not owner:
            raise PermissionDenied()
        from .sources import source, covered_projects
        decision, links = source(renewal, lock=False)
        sites = [link.site_id for link in links]
        eligible = covered_projects(sites)
    if kind == "expense" and owner:
        rows = (
            Expense.objects.filter(status="Posted", credit=None)
            .exclude(pk__in=Expense.objects.filter(credit__isnull=False,status="Posted").values("credit_id"))
            .exclude(pk__in=SourceClaim.objects.filter(released=None, **{
                ("occurrence" if d.get("occurrence") else "renewal")+"__isnull":False}).values("expense_id"))
            .prefetch_related(splits())
            .filter(Q(vendor__icontains=q) | Q(reference__icontains=q))
            .order_by("-paid", "pk")
        )
        if renewal:
            invalid = Allocation.objects.filter(revision=F("expense__version")).filter(
                Q(project__isnull=False) & ~Q(project__in=eligible) |
                Q(site__isnull=False) & ~Q(site_id__in=sites))
            rows = rows.filter(Q(service=None)|Q(service=decision.service)).exclude(
                pk__in=invalid.filter(expense__isnull=False).values("expense_id"))
        if d.get("site"):
            site=get(Website,pk=uid(d["site"]))
            rows=rows.filter(Q(site=None)|Q(site=site),Q(customer=None)|Q(customer_id=site.customer_id))
        return options(
            rows, lambda r: dict(id=r.pk, name=f"{r.reference} · {r.vendor} · {r.paid} · ${dollars(r.cents)} · " +
                (", ".join(s["name"]+" $"+dollars(s["cents"]) for s in split_data(r)) or "Unallocated"), version=r.version)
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
    if kind in ("project","customer"):
        match |= Q(reference__icontains=q)
    if kind == "site":
        match |= Q(domain__icontains=q)
    rows = models[kind].objects.filter(match).order_by("name", "pk")
    if renewal and kind in ("project","site"):
        rows=rows.filter(pk__in=eligible if kind=="project" else sites)
    if kind == "customer":
        rows = rows.filter(retirement=None).exclude(status__in=["Archived", "Do Not Engage"])
    else:
        rows = (
            rows.select_related("customer")
            .filter(customer__retirement=None)
            .exclude(customer__status__in=["Archived", "Do Not Engage"])
        )
    if d.get("customer") and kind in ("project","site"):
        rows=rows.filter(customer_id=uid(d["customer"]))
    return options(
        rows,
        lambda r: dict(
            customer=str(r.customer_id) if kind!="customer" else str(r.pk),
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
    records = hashlib.sha256()
    for pk, version in work.order_by("pk").values_list("pk","version").iterator():
        records.update(f"{pk}:{version};".encode())
    for pk in miles.order_by("pk").values_list("pk",flat=True).iterator():
        records.update(pk.bytes)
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

    entries, more = page(work.order_by("-day", "-created", "pk"), {"page":d.get("workPage",1)})
    journeys, more_miles = page(miles.order_by("-day", "-created", "pk"), {"page":d.get("tripPage",1)})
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
            more=more, moreTrips=more_miles, records=records.hexdigest(),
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
    if d.get("expense"):
        rows=rows.filter(pk=uid(d["expense"]))
    if first and not d.get("all") and not d.get("expense"):
        rows = rows.filter(Q(paid__gte=first, paid__lt=until) | Q(status="Draft"))
    if d.get("q"):
        q = words(d, "q", 120)
        rows = rows.filter(
            Q(vendor__icontains=q) | Q(reference__icontains=q) | Q(transaction__icontains=q)
        )
    rows, more = page(rows.order_by("-created", "pk"), d)
    renewals = dict(SourceClaim.objects.filter(expense__in=rows,released=None,
        renewal__isnull=False).values_list("expense_id","renewal_id"))
    limits = defaultdict(list)
    def amounts(row):
        shares=split_data(row)
        rest=row.cents-sum(s["cents"] for s in shares)
        if rest:
            shares.append(dict(kind="unallocated",id=None,name="Unallocated",cents=rest))
        return shares
    eligible={r.pk:r for r in rows if not r.credit_id and r.status=="Posted"}
    for pk,r in eligible.items():
        limits[pk]=amounts(r)
    for credit in Expense.objects.filter(credit_id__in=eligible.keys(),status="Posted").prefetch_related(splits()):
        for part in amounts(credit):
            for balance in limits[credit.credit_id]:
                if (balance["kind"],balance["id"])==(part["kind"],part["id"]):
                    balance["cents"]-=part["cents"]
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
                status="Discarded" if row.discarded else row.status,
                limits=limits[row.pk],
                renewal=renewals.get(row.pk), customerId=row.customer_id,siteId=row.site_id,serviceId=row.service_id,
                share=sum(a["cents"] for a in split_data(row) if a["id"]==project.pk) if project else None,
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
    def section(key):
        return {"page":d.get(key+"Page",1)}
    schedules, more = page(
        Schedule.objects.prefetch_related(splits()).order_by("next_due", "pk"), section("schedule")
    )
    due, more_due = page(
        Occurrence.objects.filter(state="Review")
        .select_related("schedule")
        .prefetch_related(splits())
        .order_by("nominal", "pk"),
        section("review"),
    )
    from projects.models import RenewalDecision

    from django.db.models import Subquery, OuterRef
    forecast, more_forecast = page(
        RenewalDecision.objects.filter(
            service__payer="Jasper", service__state="Active", coverage=None
        )
        .exclude(state="Resolved")
        .select_related("service")
        .annotate(site=Subquery(Coverage.objects.filter(service_id=OuterRef("service_id"),ended=None).order_by("pk").values("site_id")[:1]))
        .order_by("due", "pk"),
        section("forecast"),
    )
    history, more_history = page(
        Occurrence.objects.exclude(state="Review")
        .select_related("schedule")
        .order_by("-nominal", "pk"),
        section("history"),
    )
    from .sources import claims
    from django.db.models import Exists
    from django.db.models.functions import JSONArray, JSONObject
    from projects.models import TermRevision
    # Require the same uninterrupted membership as the renewed cycle. A later
    # addition to this service does not legitimize a historical mismatch.
    original = TermRevision.objects.filter(
        service_id=OuterRef("service_id"), action="Renewed",
        snapshot__contains=JSONObject(reviewed=JSONObject(id=OuterRef(OuterRef("renewal_id"))),
            coverage=JSONArray(JSONObject(id=OuterRef("pk"), ended=None))))
    members = Coverage.objects.filter(Exists(original), service_id=OuterRef("renewal__service_id"), ended=None)
    suspect = SourceClaim.objects.filter(released=None, renewal__isnull=False,
        expense__splits__revision=F("expense__version")).alias(
        project_id=F("expense__splits__project_id"), project_site=F("expense__splits__project__site_id"),
        owner_id=F("expense__splits__project__customer_id"), site_owner=F("expense__splits__project__site__customer_id"),
        site_id=F("expense__splits__site_id")).filter(
        Q(project_id__isnull=False) & (~Q(owner_id=F("site_owner")) |
            ~Exists(members.filter(site_id=OuterRef("project_site")))) |
        Q(site_id__isnull=False) & ~Exists(members.filter(site_id=OuterRef("site_id"))))
    flagged = Expense.objects.filter(pk__in=suspect.values("expense_id")).order_by("pk")
    flagged_page, more_flags = page(flagged, section("flags"))
    linked=claims("occurrence",[r.pk for r in due+history])
    return dict(
        mismatchCount=flagged.count(),
        mismatches=[dict(id=r.pk,reference=r.reference,status=r.status) for r in flagged_page],
        more=dict(flags=more_flags,schedule=more,review=more_due,forecast=more_forecast,history=more_history),
        history=[
            dict(id=r.pk, vendor=r.schedule.vendor, nominal=r.nominal, state=r.state,expense=linked.get(str(r.pk)))
            for r in history
        ],
        forecasts=[
            dict(
                id=r.pk,
                vendor=r.service.provider,
                category=r.service.category,
                cents=r.service.expected_cents,
                due=r.due, site=r.site,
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
                nominal=r.nominal,expense=linked.get(str(r.pk)),
                splits=split_data(r),
            )
            for r in due
        ],
    )


def summary(actor, d, project, first, until):
    at = timezone.now()
    tz = zone()
    owner = can_operate(actor)
    labor, hours, names = labor_data(actor, owner, project, first, until, tz, at, d)
    result = dict(
        labor=labor,
        administrator=actor.is_superuser, canManageFinances=owner,
        asOf=at,
        zone=str(tz),
        first=first,
        until=until,
        project=project.name if project else None,
    )
    if not owner:
        labor.pop("records")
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
    sites = {}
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
                sites.setdefault(str(s["id"]),dict(name=s["name"], cents=0))["cents"] += sign * n
            else:
                overhead += sign * n
        unallocated += sign * remainder
        value = applied if project else row.cents
        if value:
            total += sign * value
            breakdown[row.category] += sign * value
            basis.append(
                (row.reference, row.version, sign * value, row.paid, row.category, row.vendor, row.pk, sign*row.cents, bool(row.credit_id))
            )
    observed = read_evidence(at)
    # Only independently verified dated cash events can enter the cash calculation.
    from .cash import reconcile

    facts = tuple(observed.pop("cash", ()))
    # A dated event replaces the matching undated observation for this
    # identity, even when its effective day is outside the displayed month.
    if facts:
        from django.utils.crypto import salted_hmac
        dated = {salted_hmac("finance.payment", f"{item.account}:{item.invoice}:{item.identity}",
                            algorithm="sha256").hexdigest()
                 for item in facts if item.kind=="receipt" and item.effective is not None
                 and item.account and item.invoice and item.identity and item.currency=="USD"
                 and item.basis=="gross" and type(item.amount) is int and type(item.tax) is int
                 and 0 <= item.tax <= item.amount}
        observed["payments"] = [p for p in observed["payments"] if p["identity"] not in dated]
        observed["undated"] = sum(p["cents"] for p in observed["payments"]) if observed["payments"] else None
        observed["oldest"] = min((p["checked"] for p in observed["payments"]), default=None)
    cash = reconcile(
        facts,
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
        # Counts from unrelated business invoices are not project exclusions.
        observed["excluded"] = cash["excluded"]
        business_issues = {"allocation_review","allocation_changed","verification_pending",
                           "multi_invoice_payment_review","conflicting_payment","stale_observation"}
        issues = set(observed["reasons"]) - business_issues
        if any(p["stale"] for p in relevant):
            issues.add("stale_observation")
        if any(p["remainder"] for p in relevant):
            issues.add("allocation_review")
        observed["reasons"] = sorted(issues.union(cash["reasons"]))
        observed["payments"] = relevant
        observed["oldest"] = min((p["checked"] for p in relevant), default=None)
    result.update(
        categories=CATEGORIES,
        costs=total,
        breakdown=breakdown,
        source=basis,
        evidence=observed,
        basis="Posted USD expenses by payment date. " + (
            "Verified gross receipts less pass-through taxes and adjustments." if cash["collections"] is not None
            else "Cash evidence incomplete. Undated applications excluded from cash totals."),
        availability=dict(costs="recorded", collections="verified" if cash["collections"] is not None else "unavailable",
            undated="observed" if observed["undated"] is not None else "unavailable",
            contribution="unavailable" if cash["collections"] is None else "calculated",
            margin="calculated" if (cash["collections"] or 0)>0 else "unavailable",
            hourly="calculated" if cash["collections"] is not None and labor["seconds"] and not labor["running"] else "unavailable"),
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
            result["first"] or "Lifetime",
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
        for site in result["sites"].values():
            writer.writerow([text(site["name"]), dollars(site["cents"])])
    writer.writerow(["Undated applied USD","Verified at","Observation"])
    for payment in observed["payments"]:
        writer.writerow([dollars(payment["cents"]),payment["checked"],"Stale" if payment["stale"] else "Verified"])
    writer.writerow(["Reference", "Version", "Posted USD", "Date", "Category", "Vendor", "Parent USD","Entry"])
    for ref, version, n, paid, category, vendor, pk, parent, credit in result["source"]:
        writer.writerow([ref, version, dollars(n), paid, category, text(vendor), dollars(parent), "Credit" if credit else "Payment"])
    return response


def read(actor, d):
    owner = can_operate(actor)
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
        facts = {k:v for k,v in result.items() if k not in ("asOf","labor")}
        facts["projectId"] = project.pk if project else None
        facts["labor"] = {k:result["labor"][k] for k in ("seconds","miles","running","records")}
        result["labor"].pop("records")
        digest = storage.sha(
            json.dumps(
                facts,
                sort_keys=True,
                cls=DjangoJSONEncoder,
            ).encode()
        )
        if action == "download":
            try:
                original=signing.loads(words(d,"preview",500,True),salt="finance.preview")
            except signing.BadSignature:
                original={}
            if original.get("digest") != digest:
                raise Conflict("Report changed. Refresh the preview before downloading.")
            result["asOf"]=original["at"]
            response = download(result)
            record_audit_event(
                actor=actor,
                action="internal_report.exported",
                metadata={"format": "csv", "report": "operating", "preview": digest},
            )
            return response
        result["preview"] = signing.dumps(dict(digest=digest,at=DjangoJSONEncoder().default(result["asOf"])),salt="finance.preview")
        result["evidence"]["count"]=len(result["evidence"]["payments"])
        result["sourceCount"] = len(result["source"])
        result["source"], result["sourceMore"] = page(result["source"],{"page":d.get("sourcePage",1)})
        payments, more = page(result["evidence"]["payments"], d)
        result["evidence"].update(payments=payments, more=more)
    return Response(result)
