"""Customer-scoped operational reads. No scheduling or provider access on open."""
from datetime import timedelta
from django.db.models import Q, Count, OuterRef, Subquery
from django.db.models.expressions import RawSQL
from django.shortcuts import get_object_or_404
from django.utils.timezone import now
from rest_framework.response import Response
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError,PermissionDenied
from foundation.policy import BusinessAccess, can_operate
from configuration.calendar import zone
from projects import maintenance, renewals
from projects.models import Material, Milestone, Coverage
from service.models import Record
from equipment.models import Asset, Warranty, Attachment
from notifications import alerts
from workflows.models import Task
from .models import Customer

SERVICE_DONE=("Routed","Linked","Dismissed","Resolved","Closed","Cancelled","Work Order Created","Work Completed")


def agreement_attention(c,at,add):
    from core.provider_sync import configuration
    from foundation.reporting import _provider_records, Unavailable
    from .financial import eligible, scope_for, stale_check
    if c.status in ("Archived","Do Not Engage"):
        return "Restricted"
    try:
        cfg=configuration("docuseal")
        if not cfg or not cfg[1].eligible_from:
            return "Unavailable"
        stream=cfg[1]
        observations,_,pending=_provider_records(stream,"submission",("agreement","coverage"),scope=scope_for(c))
        for binding,facts,job in observations:
            state=facts.get("state")
            if not eligible(facts,job,stream,at) or stale_check(job,state,at):
                pending+=1
                continue
            if state in ("pending","in_progress"):
                add("Signature",job.pk,facts.get("documentTitle") or binding.get("title") or "Agreement",
                    "Pending signature","Unassigned",f"/customers/{c.pk}?tab=agreements",
                    reason="Review signing parties in DocuSeal")
        return "Incomplete" if pending else "Current"
    except (Unavailable,ValueError,TypeError,KeyError,PermissionDenied):
        return "Unavailable"


def commitments(c,at,tz):
    day=at.astimezone(tz).date()
    rows=[]
    def add(kind,pk,title,state,party,url,due=None,priority="Standard",reason="",alert=None):
        rows.append(dict(kind=kind,id=pk,title=title,state=state,party=party or "Unassigned",url=url,due=due,
                         priority=priority,reason=reason,alert=alert))
    agreements=agreement_attention(c,at,add)
    for t in alerts._open_tasks(at,customer=c):
        alert=alerts._task_row(t,at)
        party=t.config.get("party")
        add("Workflow",t.pk,t.config["title"],t.state,"Jasper" if party=="Operator" else party,
            f"/projects/{t.project_id}" if t.project_id else f"/service/{t.service_id}",
            t.deadline.astimezone(tz).date() if t.deadline else None,alert["priority"],
            alert["reason"] or alert["urgency"] or alert["timing"],alert)
    for gate in alerts._website_alerts(c):
        add("Verification",gate["sourceId"],gate["summary"],gate["state"],"Jasper",
            f"/customers/{c.pk}?tab=opportunities#{gate['sourceId']}",priority=gate["priority"],alert=gate)
    for o in c.opportunity_set.filter(archived=False,follow_up__isnull=False).exclude(stage__in=["Lost","Converted"]):
        add("Follow-up",o.pk,o.next_step or o.name,o.stage,"Jasper",f"/customers/{c.pk}?tab=opportunities#{o.pk}",o.follow_up,reason=o.name)
    for m in Milestone.objects.filter(project__customer=c,project__archived=False,actual=None,removed=False).exclude(
            project__status__in=["Completed","Cancelled"]).select_related("project"):
        add("Milestone",m.pk,m.name,m.project.status,"Unassigned",f"/projects/{m.project_id}",m.expected,reason=m.project.name)
    service_alerts={a["sourceId"]:a for a in alerts._service_alerts(c)}
    for r in Record.objects.filter(customer=c,archived=False).exclude(status__in=SERVICE_DONE).select_related("assigned"):
        party={"Awaiting Customer":"Customer","Awaiting Third Party":"External provider"}.get(r.status,"Jasper")
        add("Service",r.pk,r.title,r.status,party,f"/service/{r.pk}",priority=r.priority,
            reason=r.assigned.username if r.assigned else "Unassigned",alert=service_alerts.get(str(r.pk)))
    links=Coverage.objects.filter(ended=None,site__customer=c)
    for decision in renewals.decisions().filter(Q(coverage__in=links)|
            Q(coverage=None,service_id__in=links.values("service_id"))):
        alert=renewals.projection(decision,day)
        if not alert:
            continue
        site=next(x.site for x in decision.service.active_sites if x.site.customer_id==c.pk and
                  (not decision.coverage_id or x.pk==decision.coverage_id))
        add("Renewal",decision.pk,site.domain+" · "+("Customer coverage" if decision.coverage_id else decision.service.category),
            decision.state,decision.service.renewer if not decision.coverage_id else "Unassigned",
            f"/websites/{site.pk}?decision={decision.pk}",decision.follow_up or decision.due,alert["priority"],alert["timing"],alert)
    for s in maintenance.designated(c.sites.exclude(lifecycle__in=["Retired","Handed over"])):
        fact=maintenance.resolve(s.contract,day)
        if fact["soon"] or fact["status"]=="Expired":
            add("Maintenance",s.pk,s.domain,fact["status"],"Unassigned",f"/websites/{s.pk}",fact["through"],reason="Recorded coverage end")
    for w in Warranty.objects.filter(asset__customer=c,asset__retired=None,expires__gte=day,
            expires__lte=RawSQL("(%s::date + coalesce(warning,30))",[day])).exclude(start__gt=day).select_related("asset"):
        add("Warranty",w.pk,w.asset.name,w.kind,"Unassigned",f"/equipment/{w.asset_id}",w.expires)
    hidden={(str(k),f) for k,f in alerts.AlertOverride.objects.filter(
        alert_key__in=[r["alert"]["key"] for r in rows if r["alert"]]).values_list("alert_key","fingerprint")}
    for r in rows:
        a=r.pop("alert")
        muted=bool(a and (a["key"],a["fingerprint"]) in hidden)
        r["held"]=muted or r["state"] in ("On hold","On Hold") or bool(a and a["lane"]=="blocked")
        if muted:
            r["reason"]="Alert overridden"
        due=r["due"]
        late=bool(due and due<day) or bool(a and a["deadline"] and a["deadline"]<at)
        r["timing"]="Overdue" if late else "Today" if due==day else ""
        if c.status in ("Archived","Do Not Engage"):
            r["held"]=True
    return agreements,sorted(rows,key=lambda r:(r["held"],r["priority"]!="Critical",not bool(r["timing"]),
        r["due"] or day.max,r["kind"],str(r["id"])))


def thumbnail(row,c):
    return f"/api/files/{row.photo}/{row.edition}/thumb?customer={c.pk}" if row.photo else ""


def environment(c,day):
    from projects.api import site_previews
    from projects.previews import describe
    from equipment.api import period
    sites=site_previews(c.sites.exclude(lifecycle__in=["Retired","Handed over"])).select_related("foregroundcheck")
    websites=[]
    for s in sites.order_by("domain","pk")[:3]:
        reading=getattr(s,"foregroundcheck",None)
        websites.append(dict(id=s.pk,domain=s.domain,name=s.name,platform=s.platform,hosting=s.metadata.get("hosting"),
            maintenance=maintenance.resolve(s.contract,day),photo=describe(s)["photo"],
            https=dict(checked=reading.checked,category=reading.category,status=reading.status)
                  if reading and reading.version==s.version else None))
    image=Attachment.objects.filter(asset=OuterRef("pk"),customer=c,photo=True,revision__node__state="active",
        revision__node__link__customer=c,revision__blob__kind__in=["JPEG","PNG","WEBP","GIF"]).order_by("-created","pk")
    assets=Asset.objects.filter(customer=c,retired=None).select_related("location").annotate(
        photo=Subquery(image.values("revision__node_id")[:1]),edition=Subquery(image.values("revision__number")[:1])
        ).prefetch_related("warranty_links").order_by("location__name","name","pk")
    equipment=[dict(id=a.pk,name=a.name,model=a.model,photo=thumbnail(a,c),
        location=a.location.name if a.location_id else "Unassigned",
        coverage=[w.kind+" · "+period(w,day)[0] for w in a.warranty_links.all()]) for a in assets[:3]]
    return dict(websites=websites,equipment=equipment)


def summary(c,at,tz):
    day=at.astimezone(tz).date()
    active=c.project_set.filter(archived=False).exclude(status__in=["Completed","Cancelled"])
    milestone=Milestone.objects.filter(project=OuterRef("pk"),actual=None,removed=False).order_by("expected","pk")
    projects=[]
    cover=Material.objects.filter(project=OuterRef("pk"),role__in=["Screenshot","Photo"],
        revision__node__state="active",revision__node__link__customer=c,
        revision__blob__kind__in=["JPEG","PNG","WEBP","GIF"]).order_by("-created","pk")
    selection=list(active.annotate(next_step=Subquery(milestone.values("name")[:1]),
        photo=Subquery(cover.values("revision__node_id")[:1]),edition=Subquery(cover.values("revision__number")[:1])
        ).order_by("-created","pk")[:3])
    progress={r["project_id"]:r for r in Task.objects.filter(project__in=selection,config__type="Action").exclude(state__in=["Cancelled","Skipped"])
              .values("project_id").annotate(total=Count("pk"),done=Count("pk",filter=Q(state="Completed")))}
    from projects.api import project_covers
    covers=project_covers(selection)
    for p in selection:
        checks=p.details.get("checklist") or []
        projects.append(dict(id=p.pk,name=p.name,state=p.status,kind=p.kind,next=p.next_step,workflow=progress.get(p.pk),
                             photo=covers.get((p.site_id,c.pk),"") if p.site_id else thumbnail(p,c),
                             done=sum(x.get("done") is True for x in checks),total=len(checks)))
    assets=Asset.objects.filter(customer=c,retired=None)
    services=Record.objects.filter(customer=c,archived=False)
    recent=c.inboxitem_set.filter(stream__provider="gmail",kind="Mail",status__in=["Linked","Routed"]).order_by("-created","pk").first()
    return dict(asOf=at,day=day,zone=str(tz),age=(day-c.created.astimezone(tz).date()).days,
                maintenance=maintenance.summary(c,day),active=active.count(),projects=projects,
                completed=c.project_set.filter(status="Completed").count(),
                assets=assets.count(),locations=list(assets.values("location_id").annotate(count=Count("id"))),
                orders=services.exclude(status__in=SERVICE_DONE).count(),
                year=services.filter(created__gte=at-timedelta(days=365)).count(),
                referrals=Customer.objects.filter(referrer=c,retirement__isnull=True).count(),
                mail=recent.created if recent else None)


@api_view(["GET"])
@permission_classes([BusinessAccess])
def intelligence(request,customer_id):
    panel=request.query_params.get("panel","summary")
    if panel=="financial" and not can_operate(request.user):
        raise PermissionDenied()
    c=get_object_or_404(Customer,pk=customer_id,retirement__isnull=True)
    try:
        page=int(request.query_params.get("page","1"))
        if not 1<=page<=100000:
            raise ValueError
    except ValueError:
        raise ValidationError("Choose a valid page.") from None
    at,tz=now(),zone()
    if panel=="work":
        from .work_history import index
        return Response(index(c,request.query_params,page))
    if panel=="environment":
        return Response(environment(c,at.astimezone(tz).date()))
    if panel=="places":
        return Response(dict(locations=list(c.location_set.order_by("name","id").values("id","name","address","archived"))))
    if panel=="summary":
        return Response(summary(c,at,tz))
    if panel=="commitments":
        agreements,items=commitments(c,at,tz)
        group=request.query_params.get("party")
        if group:
            items=[r for r in items if (r["party"]==group if group in ["Jasper","Customer"] else r["party"] not in ["Jasper","Customer"])]
        return Response(dict(asOf=at,agreements=agreements,count=len(items),items=items[(page-1)*20:page*20]))
    if panel=="financial":
        from .financial import metrics
        section=request.query_params.get("section","invoices")
        if section not in ("invoices","quotes","costs"):
            raise ValidationError("Choose a financial source.")
        return Response(metrics(c,at.astimezone(tz).date(),page,section))
    raise ValidationError("Unknown customer view.")
