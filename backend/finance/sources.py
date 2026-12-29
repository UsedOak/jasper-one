"""Claims live as long as a draft or posting. Never overwrite original provenance."""
from django.db.models import F
from django.utils import timezone
from django.shortcuts import get_object_or_404 as get

from equipment.api import uid
from foundation.policy import Conflict, expect_version, require_new_business
from projects.models import Coverage, RenewalDecision, TermRevision, Project, Website
from .models import SourceClaim, Occurrence
from .writes import check


def source(key, lock=True):
    rows = RenewalDecision.objects
    if lock:
        rows = rows.select_for_update()
    decision = get(rows, pk=uid(key),
                   state="Resolved", coverage=None)
    revision = get(TermRevision, service=decision.service, action="Renewed",
                   snapshot__reviewed__id=str(decision.pk))
    snapshot = revision.snapshot
    check(snapshot["service"]["payer"] == "Jasper", "Only Jasper-paid renewals are eligible.")
    memberships = {str(r["id"]) for r in snapshot["coverage"] if not r["ended"]}
    active = Coverage.objects.filter(service=decision.service, ended=None, pk__in=memberships).select_related("site__customer")
    if lock:
        active = active.select_for_update(of=("self", "site")).order_by("site_id")
    links = list(active)
    check(links and decision.service.state == "Active", "Review the current service coverage.")
    for link in links:
        require_new_business(link.site.customer)
    return decision, links


def covered_projects(ids):
    return Project.objects.filter(site_id__in=ids, customer_id=F("site__customer_id"))


def reserved(claim):
    row = claim.expense
    raise Conflict(dict(code="source_reserved", detail="Already reserved. Review the linked expense.",
                        candidates=[dict(id=str(row.pk), reference=row.reference, status=row.status)]))


def bind(row, d, values):
    """Called only under the customer/storage lock, inside the expense transaction."""
    existing = {("renewal" if c.renewal_id else "occurrence"): c
                for c in row.claims.filter(released=None)}
    pending = []
    for kind in ("renewal","occurrence"):
        old = existing.get(kind)
        key = d.get(kind)
        if not old and not key:
            continue
        check(not row.credit_id)
        check(old or d["action"] in ("expense","link"),"Use the source’s link action.")
        if old:
            previous = getattr(old, kind+"_id")
            check(not key or uid(key) == previous, "Review the linked source.")
            key = str(previous)
        if kind == "renewal":
            decision, links = source(key)
            check(not row.service_id or row.service_id == decision.service_id, "Check the service.")
            if d.get("site"):
                check(not row.site_id or row.site_id == uid(d["site"]), "Review the website.")
            permitted = [c.site for c in links if (not row.site_id or row.site_id == c.site_id)
                         and (not row.customer_id or row.customer_id == c.site.customer_id)
                         and (not d.get("site") or uid(d["site"]) == c.site_id)]
            check(permitted, "Review coverage for the original renewal.")
            site_ids = {link.site_id for link in links}
            customer_ids = {link.site.customer_id for link in links}
            for kind_name, model in (("project",Project),("site",Website)):
                ids={pk for k,pk in values if k==kind_name}
                if ids:
                    matches=model.objects.filter(pk__in=ids,customer_id__in=customer_ids)
                    if model is Website:
                        matches=matches.filter(pk__in=site_ids)
                    else:
                        matches=covered_projects(site_ids).filter(pk__in=ids)
                    locked = list(matches.order_by("pk").select_for_update(of=("self",)))
                    check(len(locked)==len(ids),"Check the renewal allocation against the covered sites.")
            for site in permitted:
                require_new_business(site.customer)
            row.service = decision.service
            if len(links)==1 and not row.site_id:
                row.site = permitted[0]
            target = decision
        else:
            target = get(Occurrence.objects.select_for_update(),pk=uid(key))
            if not old:
                if target.state != "Review":
                    raise Conflict("Occurrence already handled. Refresh Upcoming.")
                expect_version(target.version,d.get("occurrenceVersion"))
            if not old or d["action"]=="post":
                target.state = "Recorded" if row.status=="Posted" else "Review"
                target.version += 1
                target.save()
        if not old:
            fields = {kind:target}
            if claim := SourceClaim.objects.filter(**fields,released=None).first():
                reserved(claim)
            pending.append(SourceClaim(expense=row,**fields))
    if row.service_id and row.site_id:
        check(Coverage.objects.filter(service=row.service,site=row.site,ended=None).exists(),
              "Check the service website.")
    row.save()
    SourceClaim.objects.bulk_create(pending)


def release(row):
    for claim in row.claims.filter(released=None).order_by("pk"):
        if claim.occurrence_id:
            period = Occurrence.objects.select_for_update().get(pk=claim.occurrence_id)
            period.version += 1
            period.state = "Review"
            period.save()
        claim.released = timezone.now()
        claim.save(update_fields=["released"])


def claims(field, ids):
    result = {}
    for claim in SourceClaim.objects.filter(**{field+"_id__in":ids}).select_related("expense").order_by("created","pk"):
        row = claim.expense
        result[str(getattr(claim,field+"_id"))] = dict(id=row.pk,reference=row.reference,
            status="Discarded" if row.discarded else row.status,version=row.version)
    return result
