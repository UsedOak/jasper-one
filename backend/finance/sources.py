"""Claims live as long as a draft or posting. Never overwrite original provenance."""
from django.db.models import Q
from django.utils import timezone
from django.shortcuts import get_object_or_404 as get

from equipment.api import uid
from foundation.policy import Conflict, expect_version, require_new_business
from projects.models import Coverage, RenewalDecision, TermRevision
from .models import SourceClaim, Occurrence
from .writes import check


def source(key):
    decision = get(RenewalDecision.objects.select_for_update(), pk=uid(key),
                   state="Resolved", coverage=None)
    revision = get(TermRevision, service=decision.service, action="Renewed",
                   snapshot__reviewed__id=str(decision.pk))
    snapshot = revision.snapshot
    check(snapshot["service"]["payer"] == "Jasper", "Only Jasper-paid renewals are eligible.")
    sites = {str(r["site_id"]) for r in snapshot["coverage"] if not r["ended"]}
    active = Coverage.objects.filter(service=decision.service, ended=None, site_id__in=sites).select_related("site__customer")
    return decision, list(active)


def bind(row, d):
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
            if SourceClaim.objects.filter(**fields,released=None).exists():
                raise Conflict("Already reserved. Resume the draft or open the linked expense.")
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
