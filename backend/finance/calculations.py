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
            margin = str((Decimal(contribution)*100/collections).quantize(Decimal(".01"), ROUND_HALF_UP))
        if seconds and not running:
            hourly = int((Decimal(contribution)*3600/seconds).quantize(Decimal(1), ROUND_HALF_UP))
    return dict(contribution=contribution,margin=margin,hourly=hourly)


def occurrence(anchor, interval, index):
    year,month = divmod(anchor.year*12+anchor.month-1+interval*index,12)
    return date(year,month+1,min(anchor.day,monthrange(year,month+1)[1]))


def local_time(value,zone,fold=None):
    wall = datetime.fromisoformat(value)
    if wall.tzinfo or wall.microsecond:
        raise ValueError("Use local time to the second.")
    choices = {}
    for n in (0,1):
        instant = wall.replace(tzinfo=zone,fold=n).astimezone(UTC)
        if instant.astimezone(zone).replace(tzinfo=None)==wall:
            choices[n]=instant
    if not choices:
        raise ValueError("This local time does not exist.")
    if choices[0]!=choices[1] and fold not in (0,1):
        raise ValueError("Choose the first or second occurrence of this local time.")
    return choices[fold or 0]


def midnight(day,zone):
    return datetime.combine(day,time.min,tzinfo=zone).astimezone(UTC)


def seconds_in_period(start,end,first,until,zone):
    duration = min(end.astimezone(UTC),midnight(until,zone))-max(start.astimezone(UTC),midnight(first,zone))
    return max(0,duration.days*86400+duration.seconds)


def evidence(account,records,origins,at):
    from core.provider_sync import CLOSED
    seen = {}
    conflicts = set()
    reasons = set()
    excluded = 0
    for binding,facts,job in records:
        if facts.get("trial") or facts.get("state") in ("draft","voided"):
            excluded+=1
            continue
        applied,total=facts.get("applied"),facts.get("total")
        if (binding.get("kind")!="invoice" or not facts.get("state") or not job.checked or job.checked>at
            or job.problem or job.failures or not isinstance(applied,dict) or type(total)!=int
            or any(not isinstance(key,str) or not key or type(n)!=int or n<0 for key,n in applied.items())
            or sum(applied.values())>total):
            excluded+=1
            reasons.add("verification_required")
            continue
        if at-job.checked>timedelta(minutes=35 if facts["state"] in CLOSED else 5):
            reasons.add("stale_observation")
        project = job.target if job.subject=="project" else None
        if job.subject=="opportunity":
            candidates=origins.get(job.target,[])
            if len(candidates)==1:
                project=candidates[0]
        for key,cents in applied.items():
            identity=salted_hmac("finance.payment",f"{account}:{job.identity}:{key}",algorithm="sha256").hexdigest()
            entry=dict(identity=identity,project=project,cents=cents,checked=job.checked,
                       snapshot=job.snapshot_id,invoice=job.identity,account=account)
            prior=seen.get(identity)
            if prior and (prior["cents"],prior["project"])!=(cents,project):
                conflicts.add(identity)
            if not prior or prior["checked"]<entry["checked"]:
                seen[identity]=entry
    for key in conflicts:
        del seen[key]
        reasons.add("conflicting_payment")
        excluded+=1
    payments=list(seen.values())
    if any(p["project"] is None for p in payments):
        reasons.add("allocation_review")
    if payments:
        reasons.update(["payment_date_missing","gross_basis_unknown","tax_unknown","refunds_unknown","fee_basis_unknown"])
    else:
        reasons.add("no_verified_payments")
    return dict(payments=payments,oldest=min((p["checked"] for p in payments),default=None),
                collections=None,undated=sum(p["cents"] for p in payments) if payments else None,
                reasons=sorted(reasons),excluded=excluded)


def read_evidence(at):
    from foundation.reporting import _provider_stream,_provider_records,INVOICE_PURPOSES,Unavailable
    from projects.models import Project
    stream,_ = _provider_stream("inkvoice")
    if not stream:
        return dict(evidence(None,[],{},at),reasons=["inkvoice_unavailable"])
    try:
        rows,_,pending=_provider_records(stream,"invoice",INVOICE_PURPOSES)
    except Unavailable:
        return dict(evidence(None,[],{},at),reasons=["verification_required"])
    targets={job.target for _,_,job in rows if job.subject=="opportunity"}
    origins={}
    from django.db.models import F
    for key,project in Project.objects.filter(origin_id__in=targets,customer_id=F("origin__customer_id")).values_list("origin_id","pk"):
        origins.setdefault(key,[]).append(project)
    result=evidence(stream.account,rows,origins,at)
    if pending:
        result["excluded"]+=pending
        result["reasons"].append("verification_pending")
    return result
