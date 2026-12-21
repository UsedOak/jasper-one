from uuid import uuid4
from django.db import transaction
from django.shortcuts import get_object_or_404 as get
from django.core import signing
from django.utils.timezone import now
from rest_framework.decorators import api_view,permission_classes,parser_classes
from rest_framework.parsers import JSONParser
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from foundation.policy import BusinessConfiguration,expect_version,require_new_business,Conflict
from files.storage import lock
from equipment.api import uid
from projects.models import Project
from . import rules as R
from . import engine as E
from .models import Log,Recipe,Task,Signal

def spec_data(r):
    return dict(id=r.id,series=r.series,version=r.version,spec=r.spec,at=r.created,actor=r.actor.username)

def details(p):
    from core.execution import summary
    at=now()
    tasks=Task.objects.filter(project=p).select_related("project","signal","recipe").order_by("deadline","created")
    return dict(execution=summary(p),editable=E.allowed(p),tasks=[E.task_data(t,at) for t in tasks],
        failures=list(Signal.objects.filter(project=p,processed=None,failures__gt=0).values("id","name","failures","retry")),
        history=[dict(id=h.id,actor=("System · initiated by " if h.changes.get("system") else "")+h.actor.username,at=h.created,action=h.action,reason=h.reason,subject=h.subject,
          before=h.changes.get("before"),after=h.changes.get("after"),event=h.changes.get("event"),origin=h.changes.get("origin"))
          for h in Log.objects.filter(project=p).select_related("actor").order_by("-created")])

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
                row["deadline"]=R.due(cfg,signal.occurred,row["activated"],old[cfg["base"]].completed if cfg["base"] else None)
        changes.append(dict(title=cfg["title"],change="Revise" if t else "Add",before=t.deadline if t else None,
            after=row["deadline"],state=row["state"],priority=cfg["priority"],dependencies=cfg["deps"]))
        plan.append((t,row))
    removed=[t for k,t in old.items() if k not in keys and t.state not in R.FINAL]
    for t in removed:
        R.require(t.config["criteria"]=="Manual","Preserve verification requirements.")
        changes.append(dict(title=t.config["title"],change="Cancel removed action",before=t.deadline))
    review=E.snapshot(dict(actor=actor.pk,signal=signal.id,recipe=recipe.id,anchor=anchor,changes=changes,
        versions={str(t.id):t.version for t in old.values()}))
    if not apply:return Response(dict(changes=changes,token=signing.dumps(review,salt="workflow.review")))
    R.require(binding==review and d.get("confirmed") is True,"Review the latest changes first.")
    reason=R.text(d.get("reason"),500)
    for t,row in plan:
        if not t:
            E.generate(signal,recipe,row,actor)
        else:
            before=E.state(t)
            if t.original is None and t.activated is None:t.original=row["deadline"]
            t.recipe=recipe
            for k,v in row.items():setattr(t,k,v)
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
        return Response(dict(serviceTriggers=R.SERVICE_TRIGGERS,triggers=R.TRIGGERS,events=R.EMIT,manual=R.MANUAL,priorities=R.PRIORITIES,
            parties=R.PARTIES,criteria=R.CRITERIA,conditions=R.CONDITIONS,units=R.UNITS,states=R.STATES,
            timezone=R.ZONE.key,recipes=[spec_data(r) for r in Recipe.objects.select_related("actor").order_by("-created")]))
    if action in ("save","simulate"):
        spec=R.validate(d.get("spec"))
        series=uid(d["series"]) if d.get("series") else uuid4()
        prior=Recipe.objects.filter(series=series).order_by("-version").first()
        expect_version(prior.version if prior else 0,d.get("version"))
        R.require(not prior or prior.spec["module"]==spec["module"],"Create a new workflow to change modules.")
        R.cycles([r.spec for r in E.latest().exclude(series=series)]+[spec])
        if action=="simulate":
            at=now()
            return Response(dict(simulation=R.plan(spec,d.get("facts",{}),at,at)))
        R.require(d.get("confirmed") is True,"Review and confirm the workflow.")
        r=Recipe.objects.create(series=series,version=d["version"]+1,actor=actor,spec=spec)
        E.log(actor,"workflow.configured",r.pk,reason=R.text(d.get("reason"),500),spec=spec,version=r.version)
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
    reason=R.text(d.get("reason"),500)
    if action=="record":
        R.require(d.get("event") in R.MANUAL and d.get("confirmed") is True,"Confirm a manual attestation.")
        facts={k:d.get(k) for k in ["domain","hosting"]}
        R.require(all(type(v)is bool for v in facts.values()))
        occurred=R.local(d["occurred"]) if d.get("occurred") else now()
        s=E.enqueue(p,actor,d["event"],"Manual attestation","manual:"+str(uid(d.get("key"))),occurred,facts)
        if not s.processed and not s.failures:
            E.log(actor,"workflow.attested",s.id,p,reason,event=s.name)
            E.attempt(s)
    elif action=="add":
        key="one:"+str(uid(d.get("key")))
        cfg=R.validate(d["spec"])["rows"][0]
        R.require(cfg["type"]=="Action" and not cfg["deps"] and cfg["criteria"]=="Manual")
        s,created=Signal.objects.get_or_create(token=key,defaults=dict(project=p,actor=actor,origin="Manual action",name="Project action",
            occurred=now(),processed=now(),context=E.context(p),chain=[],recipes=[]))
        R.require(s.project==p)
        if created:
            deadline=R.due(cfg,s.occurred,s.occurred)
            E.generate(s,None,dict(config=cfg,state="Ready",deadline=deadline,activated=s.occurred),actor,key)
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
