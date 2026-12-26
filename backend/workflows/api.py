from foundation.policy import audit_reason
from uuid import uuid4

from configuration import calendar as BC
from django.core import signing
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404 as get
from django.utils.timezone import now
from equipment.api import uid
from files.storage import lock
from foundation.policy import (
    BusinessConfiguration,
    expect_version,
    require_new_business,
)
from projects.models import Project
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import JSONParser
from rest_framework.response import Response

from . import engine as E
from . import rules as R
from .models import Log, Recipe, Signal, Task


def spec_data(r):
    return dict(id=r.id,series=r.series,version=r.version,spec=r.spec,at=r.created,actor=r.actor.username)

def task_notes(tasks):
    by_signal={}
    for t in tasks:
        by_signal.setdefault(t.signal_id,{})[t.config.get("key")]=t
    held={}
    held_ids=[t.pk for t in tasks if t.state=="On hold"]
    if held_ids:
        for row in Log.objects.filter(action="workflow.evidence_hold",subject__in=held_ids).order_by("-created"):
            if row.subject not in held:
                held[row.subject]=row
    notes={}
    for t in tasks:
        peers=by_signal.get(t.signal_id,{})
        deps=t.config.get("deps") or []
        waiting=[peers[k].config["title"] for k in deps if k not in peers or peers[k].state!="Completed"]
        dependents=[p.config["title"] for p in peers.values() if t.config.get("key") in (p.config.get("deps") or [])]
        hold=None
        if t.state=="On hold":
            log=held.get(t.pk)
            automatic=bool(log and log.changes.get("after",{}).get("version")==t.version)
            hold=dict(kind="automatic" if automatic else "manual",reason=(log.reason if automatic and log.reason else "Workflow evidence needs review." if automatic else "Set by an operator. Resume with a reason in the project."))
        notes[t.pk]=dict(waitingFor=waiting,dependents=dependents,hold=hold)
    return notes

def details(p):
    from core.execution import summary
    at=now()
    cal=BC.current()
    tasks=list(Task.objects.filter(project=p).select_related("project","signal__actor","recipe","service").order_by("deadline","created"))
    notes=task_notes(tasks)
    info=summary(p)
    return dict(execution=info,test=bool(info),projectStatus=p.status,editable=E.allowed(p),timezone=cal["timezone"],timezoneLabel=cal["label"],tasks=[{**E.task_data(t,at),**notes[t.pk]} for t in tasks],
        failures=list(Signal.objects.filter(project=p,processed=None,failures__gt=0).values("id","name","failures","retry")),
        history=[dict(id=h.id,actor=("System · initiated by " if h.changes.get("system") else "")+h.actor.username,at=h.created,action=h.action,reason=h.reason,subject=h.subject,
          before=h.changes.get("before"),after=h.changes.get("after"),event=h.changes.get("event"),origin=h.changes.get("origin"))
          for h in Log.objects.filter(project=p).select_related("actor").order_by("-created")])

def active_work():
    from core.execution import summary
    from core.models import WebsiteGate
    at=now()
    ids=(Project.objects.filter(archived=False,customer__retirement__isnull=True)
        .exclude(status__in=["Completed","Cancelled"])
        .exclude(customer__status__in=["Archived","Do Not Engage"])
        .values("pk"))
    open_tasks=list(Task.objects.filter(project_id__in=ids).exclude(state__in=R.FINAL)
        .select_related("project__customer","project__origin","signal__actor","recipe","service").order_by("deadline","created"))
    # Return one row per series even when only finished commitments remain.
    active = ~Q(state__in=R.FINAL)
    statistics = (
        Task.objects.filter(project_id__in=ids, recipe__isnull=False)
        .values("recipe__series")
        .annotate(
            active=Count("pk", filter=active),
            projects=Count("project_id", distinct=True, filter=active),
            completed=Count("pk", filter=Q(state="Completed")),
        )
    )
    failures=list(Signal.objects.filter(project_id__in=ids,processed=None,failures__gt=0)
        .select_related("project__customer","project__origin").order_by("-failures","created"))
    projects = {t.project_id: t.project for t in open_tasks}
    projects.update({s.project_id: s.project for s in failures})
    test_projects=set(WebsiteGate.objects.filter(signal__project_id__in=projects.keys(),signal__origin="Synthetic test").values_list("signal__project_id",flat=True)) if projects else set()
    project_info={}
    for p in projects.values():
        if p.details.get("execution") or p.id in test_projects:
            info=summary(p)
            if info:
                project_info[p.id]=info
    def project_hold(p):
        info=project_info.get(p.id)
        if info:
            if info.get("held"):
                return dict(kind="automatic",reason="Workflow evidence needs review. Review the linked project before resuming.")
            if info.get("change") or info.get("approval"):
                reasons=[]
                if info.get("change"):reasons.append("Change request is open.")
                if info.get("approval"):reasons.append("Approval is pending.")
                return dict(kind="automatic",reason=" ".join(reasons))
            if info.get("paused"):
                return dict(kind="automatic",reason="Execution is paused by a hold.")
        if p.status=="On hold":
            return dict(kind="manual",reason="Project status is On hold.")
        return None
    notes=task_notes(open_tasks)
    lanes={key:[] for key in ("overdue","ready","waiting","hold","upcoming")}
    for t in open_tasks:
        p=t.project
        note=notes[t.pk]
        info=project_info.get(p.id)
        timing=R.timing(t.deadline,at,E.task_calendar(t))
        overdue=timing=="Overdue"
        hold=note["hold"] or project_hold(p)
        evidence=list(info.get("issues",[])) if info else []
        if note["hold"] and note["hold"]["reason"] not in evidence:
            evidence.insert(0,note["hold"]["reason"])
        waiting_reason=""
        if t.state=="Pending prerequisites":
            waiting_reason="Waiting for "+", ".join(note["waitingFor"]) if note["waitingFor"] else "Waiting for prerequisites"
        elif t.state=="Waiting":
            waiting_reason="Marked Waiting"
        elif t.state=="On hold":
            waiting_reason="On hold"
        elif t.config["type"]=="Event":
            waiting_reason="Scheduled internal event"
        elif t.config["party"]!="Operator":
            waiting_reason="Waiting on "+t.config["party"]
        else:
            waiting_reason="Waiting"
        if overdue:
            lane="overdue"
        elif hold:
            lane="hold"
        elif t.state in ("Pending prerequisites","Waiting") or t.config["party"]!="Operator":
            lane="waiting"
        elif t.config["type"]=="Event":
            lane="upcoming"
        elif t.state in ("Ready","In progress"):
            lane="upcoming" if timing=="Upcoming" else "ready"
        else:
            lane="waiting"
        origin=p.origin
        item=dict({**E.task_data(t,at)},lane=lane,overdue=overdue,test=p.id in test_projects,
            customerId=p.customer_id,customerName=p.customer.name,projectStatus=p.status,
            opportunityId=p.origin_id,opportunityName=origin.name if origin else "",
            workflow=t.recipe.spec.get("name","") if t.recipe else "",
            waitingFor=note["waitingFor"],dependents=note["dependents"],
            hold=hold,waitingReason=waiting_reason,evidence=evidence)
        lanes[lane].append(item)
    recipe_ids={str(item) for s in failures for item in (s.recipes or [])}
    recipe_series={str(r.id):str(r.series) for r in Recipe.objects.filter(id__in=list(recipe_ids))} if recipe_ids else {}
    failed=[]
    for s in failures:
        p=s.project
        info=project_info.get(p.id)
        series=next((recipe_series.get(str(item)) for item in (s.recipes or []) if str(item) in recipe_series),"")
        failed.append(dict(id=str(s.pk),name=s.name,project=p.id,projectName=p.name,customerId=p.customer_id,
            customerName=p.customer.name,failures=s.failures,retry=s.retry,origin=s.origin,series=series,
            test=p.id in test_projects or s.origin=="Synthetic test",
            evidence=list(info.get("issues",[])) if info else []))
    workflows = {
        str(row["recipe__series"]): {key: row[key] for key in ("active", "projects", "completed")}
        for row in statistics
    }
    cal=BC.current()
    return dict(at=at,lanes=lanes,failed=failed,workflows=workflows,
        summary=dict(**{key:len(value) for key,value in lanes.items()},failed=len(failed)),
        timezone=cal["timezone"],timezoneLabel=cal["label"])

def revision(p,d,actor):
    signal=get(Signal,project=p,pk=uid(d.get("signal")),processed__isnull=False)
    R.require(signal.origin!="Synthetic test","Synthetic projects keep their original template.")
    if signal.name=="Website release verified":
        from core.kickoff import require_current
        require_current(signal)
    recipe=get(E.latest().filter(series=uid(d.get("series"))))
    spec=recipe.spec
    R.require(spec["enabled"] and E.applies(spec,signal.name,signal.context),"Latest workflow no longer applies.")
    prefix=str(recipe.series)+":"
    old={t.config["key"]:t for t in Task.objects.filter(project=p,signal=signal,slot__startswith=prefix)}
    R.require(old and max(t.recipe.version for t in old.values())<recipe.version,"Already current or unrelated workflow.")
    apply=d["action"]=="apply"
    if apply:
        binding=signing.loads(d.get("token",""),salt="workflow.review",max_age=900)
        anchor=R.local(binding["anchor"])
    else:
        # Sign the same millisecond precision Django restores from the review.
        anchor=R.local(now().isoformat(timespec="milliseconds"))
    changes=[]
    planned=R.plan(spec,signal.context,signal.occurred,anchor)
    keys={r["config"]["key"] for r in planned}
    plan=[]
    for row in planned:
        cfg=row["config"]
        t=old.get(cfg["key"])
        if t and t.state in R.FINAL:
            R.require(all(t.config[k]==cfg[k] for k in ["type","title","criteria"]),"A closed outcome cannot be repurposed. Add a new row.")
            changes.append(dict(title=cfg["title"],change="Preserve "+t.state))
            continue
        if t:
            R.require(set(t.config["deps"])<=set(cfg["deps"]),"Existing prerequisites cannot be removed from active work.")
            R.require(t.config["criteria"]==cfg["criteria"] and t.config["type"]==cfg["type"],"Protected criteria and outcome type cannot change in place.")
        if row["state"]!="Skipped":
            ready=all(k in old and old[k].state=="Completed" for k in cfg["deps"])
            if ready:
                row["state"]=t.state if t and t.activated else "Ready"
                row["activated"]=t.activated if t and t.activated else anchor
                row["deadline"]=R.due(cfg,signal.occurred,row["activated"],old[cfg["base"]].completed if cfg["base"] else None,calendar=spec.get("calendar"))
        changes.append(dict(title=cfg["title"],change="Revise" if t else "Add",before=t.deadline if t else None,
            after=row["deadline"],afterLocal=row.get("deadline_local"),state=row["state"],priority=cfg["priority"],dependencies=cfg["deps"],
            escalation=row.get("escalation"),escalationLocal=row.get("escalation_local")))
        plan.append((t,row))
    removed=[t for k,t in old.items() if k not in keys and t.state not in R.FINAL]
    for t in removed:
        R.require(t.config["criteria"]=="Manual","Preserve verification requirements.")
        changes.append(dict(title=t.config["title"],change="Cancel removed action",before=t.deadline))
    review=E.snapshot(dict(actor=actor.pk,signal=signal.id,recipe=recipe.id,anchor=anchor,changes=changes,
        versions={str(t.id):t.version for t in old.values()}))
    if not apply:return Response(dict(changes=changes,token=signing.dumps(review,salt="workflow.review")))
    R.require(binding==review and d.get("confirmed") is True,"Review the latest changes first.")
    reason=R.text(audit_reason(actor, d.get("reason")),500)
    applied_at=now()
    for t,row in plan:
        if not t:
            E.generate(signal,recipe,row,actor)
        else:
            before=E.state(t)
            if t.original is None and t.activated is None:t.original=row["deadline"]
            t.recipe=recipe
            cfg=dict(row["config"])
            threshold=R.escalation_due(cfg,row["deadline"],row["activated"],calendar=spec.get("calendar"),holidays=cfg.get("holidays",[]))
            if cfg.get("escalation") and cfg.get("escalation")!=t.config.get("escalation") and threshold and threshold<=applied_at:
                # Confirmed O08 rule: a revision must not backfill escalation time that
                # already elapsed before it was applied to an existing task.
                cfg["escalation_after"]=applied_at.isoformat()
            t.config=cfg
            for key in ("state","activated","deadline"):
                setattr(t,key,row[key])
            E.update(t,actor,before,reason,"workflow.revised")
    for t in removed:
        before=E.state(t)
        t.state="Cancelled"
        E.update(t,actor,before,reason)
    E.log(actor,"workflow.applied",signal.id,p,reason,review=review)
    return Response(details(p))

def handle(d,actor):
    R.require(isinstance(d,dict))
    action=d.get("action")
    if action in ("kickoffs","resume"):
        from core.kickoff_board import handle as board
        return Response(board(d,actor))
    if action=="catalog":
        cal=BC.current()
        return Response(dict(serviceTriggers=R.SERVICE_TRIGGERS,triggers=R.TRIGGERS,events=R.EMIT,manual=R.MANUAL,priorities=R.PRIORITIES,
            parties=R.PARTIES,criteria=R.CRITERIA,conditions=R.CONDITIONS,units=R.UNITS,escalationUnits=R.ESCALATION_UNITS,states=R.STATES,
            timezone=cal["timezone"],timezoneLabel=cal["label"],recipes=[spec_data(r) for r in Recipe.objects.select_related("actor").order_by("-created")]))
    if action=="active":
        return Response(active_work())
    if action in ("save","simulate"):
        raw=d.get("spec")
        R.require(isinstance(raw,dict),"Review the workflow form.")
        pin=BC.snapshot()
        spec=R.validate({**raw,"calendar":pin})
        series=uid(d["series"]) if d.get("series") else uuid4()
        prior=Recipe.objects.filter(series=series).order_by("-version").first()
        expect_version(prior.version if prior else 0,d.get("version"))
        R.require(not prior or prior.spec["module"]==spec["module"],"Create a new workflow to change modules.")
        R.cycles([r.spec for r in E.latest().exclude(series=series)]+[spec])
        if action=="simulate":
            at=now()
            cal=BC.current()
            return Response(dict(simulation=R.plan(spec,d.get("facts",{}),at,at),timezone=cal["timezone"],timezoneLabel=cal["label"]))
        R.require(d.get("confirmed") is True,"Review and confirm the workflow.")
        r=Recipe.objects.create(series=series,version=d["version"]+1,actor=actor,spec=spec)
        E.log(actor,"workflow.configured",r.pk,reason=R.text(audit_reason(actor, d.get("reason")),500),spec=spec,version=r.version)
        return Response(spec_data(r))
    p=get(Project,pk=uid(d.get("project")))
    if action=="list":return Response(details(p))
    require_new_business(p.customer)
    R.require(E.allowed(p),"Project is closed or restricted.")
    from core import execution
    if action=="execution":
        execution.command(p,actor,d)
        return Response(details(p))
    execution.check_action(p,action,d)
    if action in ("review","apply"):return revision(p,d,actor)
    reason=R.text(audit_reason(actor, d.get("reason")),500)
    if action=="record":
        R.require(d.get("event") in R.MANUAL and d.get("confirmed") is True,"Confirm a manual attestation.")
        facts={k:d.get(k) for k in ["domain","hosting"]}
        R.require(all(type(v)is bool for v in facts.values()))
        occurred=R.local(d["occurred"],calendar=BC.current()) if d.get("occurred") else now()
        s=E.enqueue(p,actor,d["event"],"Manual attestation","manual:"+str(uid(d.get("key"))),occurred,facts)
        if not s.processed and not s.failures:
            E.log(actor,"workflow.attested",s.id,p,reason,event=s.name)
            E.attempt(s)
    elif action=="add":
        key="one:"+str(uid(d.get("key")))
        pin=BC.snapshot()
        raw=d.get("spec")
        R.require(isinstance(raw,dict),"Review the workflow form.")
        parsed=R.validate({**raw,"calendar":pin})
        cfg=dict(parsed["rows"][0])
        cfg["calendar"]=pin
        R.require(cfg["type"]=="Action" and not cfg["deps"] and cfg["criteria"]=="Manual")
        s,created=Signal.objects.get_or_create(token=key,defaults=dict(project=p,actor=actor,origin="Manual action",name="Project action",
            occurred=now(),processed=now(),context=E.context(p),chain=[],recipes=[]))
        R.require(s.project==p)
        if created:
            due=dict(config=cfg,state="Ready",deadline=R.due(cfg,s.occurred,s.occurred,calendar=pin),activated=s.occurred)
            E.generate(s,None,due,actor,key)
            E.log(actor,"workflow.added",s.id,p,reason)
    elif action=="edit":
        t=get(Task,project=p,id=uid(d.get("id")))
        E.edit(t,actor,d,reason)
    elif action=="retry":
        s=get(Signal,project=p,id=uid(d.get("id")),processed=None,failures__gt=0)
        E.log(actor,"workflow.retried",s.id,p,reason)
        E.attempt(s)
    else:raise ValueError("Unknown workflow operation.")
    if p.details.get("execution"):execution.advance(p,actor)
    return Response(details(p))

@api_view(["POST"])
@permission_classes([BusinessConfiguration])
@parser_classes([JSONParser])
@transaction.atomic
def endpoint(request):
    try:
        lock()
        return handle(request.data,request.user)
    except (ValueError,KeyError,TypeError,IndexError,OverflowError,signing.BadSignature) as exc:
        raise ValidationError(str(exc) if isinstance(exc,ValueError) else "Review the form and try again.") from None
