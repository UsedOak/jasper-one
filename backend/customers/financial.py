"""Administrator-only linked observations. No sync, cash inference or customer matching."""
from datetime import datetime, timedelta
from django.db.models import Q, F, Sum, Case, When, Count
from django.utils import timezone
from django.core.exceptions import PermissionDenied
from core.provider_sync import CLOSED, configuration
from finance.models import Work, Mileage, Allocation
from foundation.reporting import _provider_records, INVOICE_PURPOSES, Unavailable
from service.models import Record


def route(customer, kind, key):
    if kind=="opportunity":
        return f"/customers/{customer.pk}?tab=opportunities#{key}"
    return f"/projects/{key}" if kind=="project" else f"/service/{key}"


def reconcile(rows,customer,day):
    seen, contested, payments = {},set(),{}
    excluded=0
    for row in rows:
        if row.get("trial") or row["state"] in ("draft","voided") or row["customer"]!=customer:
            excluded+=1
            continue
        key=row["key"]
        total=row["total"]
        applied=row["applied"]
        if (row.get("adjustments") or row.get("stale") or type(total)!=int or total<0 or
                row["state"] not in ("sent","viewed","partially_paid","paid","overdue","complete") or
                not isinstance(applied,dict) or any(type(v)!=int or v<0 or not k for k,v in applied.items())
                or sum(applied.values())>total or (row["state"]=="paid" and sum(applied.values())!=total)):
            contested.add(key)
            continue
        if key in seen and any(row[k]!=seen[key][k] for k in ("total","applied","state","due")):
            contested.add(key)
        for payment in applied:
            if payments.setdefault(payment,key)!=key:
                contested.update((key,payments[payment]))
        seen[key]=row
    invoices=[]
    for key,row in seen.items():
        if key in contested:
            continue
        applied=sum(row["applied"].values())
        invoices.append(dict(title=row["title"],url=row["url"],state=row["state"],checked=row["checked"],
                             total=row["total"],applied=applied,open=row["total"]-applied,due=row["due"]))
    can_date=invoices and all(not r["open"] or r["due"] for r in invoices)
    return dict(invoices=invoices,excluded=excluded+len(contested),
                invoiced=sum(r["total"] for r in invoices) if invoices else None,
                applied=sum(r["applied"] for r in invoices) if invoices else None,
                outstanding=sum(r["open"] for r in invoices) if invoices else None,
                pastDue=sum(r["open"] for r in invoices if r["due"] and r["due"]<day) if can_date else None,
                oldest=min((r["checked"] for r in invoices),default=None))


def metrics(customer,day,page):
    at=timezone.now()
    rows=[]
    pending=0
    floor=None
    reason=""
    try:
        cfg=configuration("inkvoice")
        stream=cfg[1] if cfg else None
        floor=stream.eligible_from if stream else None
        if not floor:
            raise Unavailable("No eligible Inkvoice stream.")
        scope=(Q(subject="project",target__in=customer.project_set.values("pk"))|
               Q(subject="opportunity",target__in=customer.opportunity_set.values("pk"))|
               Q(subject__in=["ticket","order"],target__in=Record.objects.filter(customer=customer).values("pk")))
        observations,_,pending=_provider_records(stream,"invoice",INVOICE_PURPOSES,scope=scope)
        for binding,facts,job in observations:
            try:
                created=datetime.fromisoformat(facts.get("created"))
                if not (floor<=created<=at and job.snapshot.stream_id==stream.pk and
                        floor<=job.snapshot.created<=at and job.checked and floor<=job.checked<=at):
                    pending+=1
                    continue
            except (TypeError,ValueError):
                pending+=1
                continue
            state=facts.get("state")
            stale=bool(job.problem or job.failures or at-job.checked>timedelta(minutes=35 if state in CLOSED else 5))
            if stale:
                reason="Stale or failed checks excluded"
            # Verification persists USD and applied amounts, not invoice dates or due dates.
            rows.append(dict(key=job.identity,customer=binding["customer"],title=binding.get("title") or "Linked invoice",
                             url=route(customer,job.subject,job.target),checked=job.checked,state=state,
                             total=facts.get("total"),applied=facts.get("applied"),trial=facts.get("trial"),
                             stale=stale,due=None))
    except (Unavailable,PermissionDenied,KeyError,ValueError,TypeError):
        reason="Inkvoice verification unavailable"
    result=reconcile(rows,str(customer.pk),day)
    result["excluded"]+=pending
    result["count"]=len(result["invoices"])
    result["invoices"]=result["invoices"][(page-1)*20:page*20]
    costs=Allocation.objects.filter(expense__status="Posted",revision=F("expense__version")).filter(
        Q(project__customer=customer)|Q(site__customer=customer))
    costs=costs.filter(Q(expense__customer=None)|Q(expense__customer=customer))
    signed=Case(When(expense__credit=None,then=F("cents")),default=-F("cents"))
    work=Work.objects.filter(project__customer=customer)
    distance=Mileage.objects.filter(Q(project__customer=customer)|Q(customer=customer,project=None))
    deals=customer.opportunity_set.filter(archived=False).exclude(stage__in=["Converted","Lost","Deferred"])
    result.update(floor=floor,asOf=at,reason=reason,allocated=costs.aggregate(n=Sum(signed,default=0))["n"],
                  labor=work.aggregate(running=Count("pk",filter=Q(seconds=None)),seconds=Sum("seconds",default=0)),
                  miles=distance.aggregate(n=Sum("hundredths",default=0))["n"],
                  pipeline=list(deals.values("stage").annotate(count=Count("pk"),known=Count("value"),total=Sum("value")).order_by("stage")))
    return result
