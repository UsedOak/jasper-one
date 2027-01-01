"""Merge bounded, policy-filtered source windows without copying sensitive payloads."""
from datetime import datetime, time, timedelta
from django.core import signing
from django.db.models import F, Q, OuterRef, Subquery
from django.shortcuts import get_object_or_404
from django.utils.timezone import now
from rest_framework import serializers as s
from rest_framework.decorators import api_view, permission_classes
from django.core.exceptions import PermissionDenied
from rest_framework.response import Response
from configuration.calendar import zone
from core.models import InboxChange
from equipment.models import Event as Installation
from finance.models import Expense, Revision
from foundation.policy import BusinessAccess, can_operate
from projects.models import Event as Step, SiteEvent, TermRevision, Coverage
from service.models import Event as Visit, Context
from workflows.models import Log, Task, Signal
from .financial import eligible, scope_for, stale_check, route
from .knowledge import family
from .models import Activity, Customer, Guidance
from .serializers import History


def observations(c, admin, wanted, project, missing):
    from core.provider_sync import configuration
    from foundation.reporting import _provider_records, INVOICE_PURPOSES, Unavailable
    seen=set()
    at=now()
    for kind, provider, resource, purposes in [
        ("Agreement","docuseal","submission",("agreement","coverage")),
        ("Quote","inkvoice","quote",("quote",)),
        ("Invoice","inkvoice","invoice",INVOICE_PURPOSES),
    ]:
        if wanted and kind!=wanted or kind=="Invoice" and not admin:
            continue
        try:
            cfg=configuration(provider)
            if not cfg or not cfg[1].eligible_from:
                missing.add(kind)
                continue
            stream=cfg[1]
            scope=scope_for(c)
            if project:
                scope &= Q(subject="project",target=project)
            rows,_,pending=_provider_records(stream,resource,purposes,scope=scope)
            if pending:
                missing.add(kind)
            for _,facts,job in sorted(rows,key=lambda r:str(r[2].pk)):
                if not eligible(facts,job,stream,at) or stale_check(job,facts.get("state"),at):
                    missing.add(kind)
                    continue
                key=(kind,job.identity)
                if key not in seen:
                    seen.add(key)
                    yield job.checked,kind,job.pk,dict(action=kind+" status checked",basis="Observed",
                        url=route(c,job.subject,job.target),actor=provider)
        except (Unavailable,PermissionDenied,ValueError,TypeError,KeyError):
            missing.add(kind)


@api_view(["GET"])
@permission_classes([BusinessAccess])
def timeline(request,customer_id):
    c=get_object_or_404(Customer,pk=customer_id,retirement__isnull=True)
    if "lookup" in request.query_params:
        params=request.query_params
        mode=s.ChoiceField(choices=["site","project","active"]).run_validation(params["lookup"])
        page=s.IntegerField(min_value=1,max_value=100000).run_validation(params.get("page",1))
        q=s.CharField(max_length=180,allow_blank=True).run_validation(params.get("q",""))
        sites=mode!="project"
        rows=c.sites.all() if sites else c.project_set.all()
        if mode=="active":
            rows=rows.exclude(lifecycle="Retired")
        matches=Q(domain__icontains=q) if sites else Q(reference__icontains=q)
        rows=rows.filter(matches|Q(name__icontains=q)).order_by("name","id")
        return Response(dict(count=rows.count(),items=[
            dict(id=x.pk,label=x.name+" · "+(x.domain if sites else x.reference))
            for x in rows[(page-1)*24:page*24]]))
    admin=can_operate(request.user)
    params=request.query_params
    tz=zone()
    kinds=["Customer","Guidance","Mail","Project","Website","Renewal","Service","Equipment",
           "Workflow","Agreement","Quote"]+(["Invoice","Expense"] if admin else [])
    wanted=params.get("kind","")
    if wanted and wanted not in kinds:
        raise s.ValidationError("Unavailable activity type.")
    filters={}
    for key,rel in (("project",c.project_set),("site",c.sites),("contact",c.contact_set),("place",c.location_set)):
        if params.get(key):
            filters[key]=get_object_or_404(rel,pk=s.UUIDField().run_validation(params[key]))
    if len(filters)>1:
        raise s.ValidationError("Choose one relationship.")
    start=end=None
    if params.get("day"):
        day=s.DateField().run_validation(params["day"])
        if not 2<=day.year<=9998:
            raise s.ValidationError("Invalid day.")
        start=datetime.combine(day,time.min,tz)
        end=start+timedelta(days=1)
    scope=[str(c.pk),str(request.user.pk),admin,wanted,str(tz),str(start),str(filters.keys()),*[str(x.pk) for x in filters.values()]]
    cursor=None
    if params.get("after"):
        try:
            check,stamp,source,key=signing.loads(params["after"],salt="customer.activity")
            if check!=scope:
                raise ValueError
            cursor=(datetime.fromisoformat(stamp),source,key)
        except (signing.BadSignature,ValueError):
            raise s.ValidationError("Activity filters changed. Start from the newest event.")
    limit=3 if params.get("preview") else 25
    events=[]
    missing=set()
    owners=family(c)
    base=f"/customers/{c.pk}"
    def collect(kind,query,render):
        if wanted and kind!=wanted:
            return
        if start:
            query=query.filter(created__gte=start,created__lt=end)
        if cursor:
            stamp,source,key=cursor
            before=Q(created__lt=stamp)
            if kind<source:
                before |= Q(created=stamp)
            elif kind==source:
                before |= Q(created=stamp,pk__lt=key)
            query=query.filter(before)
        for row in query.select_related("actor").order_by("-created","-id")[:limit+1]:
            events.append((row.created,kind,str(row.pk),dict(actor=row.actor.username if row.actor else "",
                          action=row.action.replace("_"," ").replace("."," · ").capitalize()) | render(row)))

    project=filters.get("project")
    site=filters.get("site")
    contact=filters.get("contact")
    place=filters.get("place")
    activity=Activity.objects.filter(customer_id__in=owners).select_related("customer")
    notes=Guidance.objects.filter(customer_id__in=owners)
    if not project:
        if not site:
            if contact or place:
                activity=activity.filter(subject=(contact or place).pk)
            collect("Customer",activity.exclude(action__startswith="Guidance "),lambda r:dict(History(r).data))
        if filters:
            notes=notes.filter(person=contact.person) if contact else notes.filter(site=site) if site else notes.filter(location=place)
        # Match a specific immutable revision, then link back to the entire note.
        original=notes.filter(pk=OuterRef("subject"),customer_id=OuterRef("customer_id"))
        guidance=Activity.objects.filter(customer_id__in=owners,action__startswith="Guidance ").annotate(
            note_id=Subquery(original.values("note")[:1])).filter(note_id__isnull=False)
        collect("Guidance",guidance,
            lambda r:dict(url=base+"?tab=activity&view=knowledge&note="+str(r.note_id)))
    if not filters:
        collect("Mail",InboxChange.objects.filter(item__customer=c,item__kind="Mail",
            item__status__in=["Linked","Routed"],version=F("item__version")),
            lambda r:dict(action="Email link transferred" if r.action=="customer_merged" else "Email linked",
                          correspondence=True,subject=str(r.item_id)))
        if admin:
            collect("Expense",Revision.objects.filter(subject__in=Expense.objects.filter(customer=c).values("pk")),
                    lambda r:dict(url=base+"?tab=financial"))
    if not contact:
        projects=c.project_set.all()
        if project:
            projects=projects.filter(pk=project.pk)
        if place:
            projects=projects.filter(location=place)
        if site:
            projects=projects.filter(site=site)
        collect("Project",Step.objects.filter(customer_id__in=owners,project__in=projects),
                lambda r:dict(url=f"/projects/{r.project_id}"))
        # Service workflow logs carry a task or signal subject instead of a customer.
        tasks=Task.objects.filter(pk=OuterRef("subject"),service__customer=c)
        signals=Signal.objects.filter(pk=OuterRef("subject"),service__customer=c)
        flow=Log.objects.annotate(ticket=Subquery(tasks.values("service_id")[:1]),
                                  signal_ticket=Subquery(signals.values("service_id")[:1]))
        direct=Q(customer_id__in=owners,project__in=projects)
        if not site:
            links=Context.objects.filter(location=place) if place else Context.objects.filter(project=project)
            tickets=Q(ticket__isnull=False)|Q(signal_ticket__isnull=False)
            if filters:
                targets=links.values("record_id")
                tickets=Q(ticket__in=targets)|Q(signal_ticket__in=targets)
            direct |= Q(customer=None,project=None)&tickets
        collect("Workflow",flow.filter(direct),lambda r:dict(
            url=f"/projects/{r.project_id}" if r.project_id else f"/service/{r.ticket or r.signal_ticket}"))
        if not site:
            visits=Visit.objects.filter(customer_id__in=owners,record__customer=c)
            if filters:
                visits=visits.filter(record_id__in=links.values("record_id"))
            collect("Service",visits,lambda r:dict(url=f"/service/{r.record_id}"))
            if not project:
                equipment=Installation.objects.filter(customer_id__in=owners)
                collect("Equipment",equipment.filter(location=place) if place else equipment,
                        lambda r:dict(url=base+"?tab=equipment"))
        if not project and not place:
            sites=c.sites.filter(pk=site.pk) if site else c.sites.all()
            collect("Website",SiteEvent.objects.filter(customer_id__in=owners,site__in=sites),
                    lambda r:dict(url=f"/websites/{r.site_id}"))
            coverage=Coverage.objects.filter(site__in=sites,service_id=OuterRef("service_id"),
                created__lte=OuterRef("created")).filter(Q(ended=None)|Q(ended__gte=OuterRef("created")))
            collect("Renewal",TermRevision.objects.annotate(covered=Subquery(
                    coverage.order_by("pk").values("site_id")[:1])).filter(covered__isnull=False),
                    lambda r:dict(action="Service terms recorded",url=f"/websites/{r.covered}"))
        if not site and not place and c.status not in ("Archived","Do Not Engage"):
            for stamp,kind,key,data in observations(c,admin,wanted,project.pk if project else None,missing):
                if (not start or start<=stamp<end) and (not cursor or (stamp,kind,str(key))<cursor):
                    events.append((stamp,kind,str(key),data))
    events.sort(key=lambda e:e[:3],reverse=True)
    after=None
    if len(events)>limit:
        stamp,kind,key,_=events[limit-1]
        after=signing.dumps([scope,stamp.isoformat(),kind,key],salt="customer.activity")
    return Response(dict(items=[dict(changes={},basis="Recorded",id=key,kind=kind,created=stamp,
        local=stamp.astimezone(tz).isoformat())|data for stamp,kind,key,data in events[:limit]],
        after=after,selected=site.domain if site else project.name if project else "",kinds=kinds,zone=str(tz),missing=sorted(missing)))
