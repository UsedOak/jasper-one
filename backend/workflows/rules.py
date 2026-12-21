"""Pure configuration, preview and scheduling rules. Never evaluate input as code."""
from datetime import datetime, timedelta, timezone, date
from zoneinfo import ZoneInfo
import re

UTC=timezone.utc
ZONE=ZoneInfo("America/New_York")
PRIORITIES=["Critical","High","Standard","Informational"]
PARTIES=["Operator","Customer","External provider"]
STATES=["Pending prerequisites","Ready","In progress","Waiting","On hold","Completed","Skipped","Cancelled"]
FINAL=STATES[-3:]
MANUAL=["Deposit attested","Customer approval","Customer feedback","Work requested"]
VERIFIED={"Website release verified":"Jasper One","Deposit verified":"Inkvoice","Agreement executed":"DocuSeal"}
EMIT=["Review requested","Preview ready","Revision requested","Handoff requested","Work recorded"]
KICKOFF="Synthetic project kickoff"
TRIGGERS=[KICKOFF,"project.created","project.updated","project.equipment_linked","project.material_linked","Action completed",*MANUAL,*VERIFIED,*EMIT]
CONDITIONS=["Always","Needs domain","Has domain","Needs hosting","Has hosting","WordPress","Static","Other"]
UNITS=["Immediately","Hours","Calendar days","Business days","Weeks","Fixed","None"]
SERVICE_TRIGGERS=["Intake review","Ticket created","Ticket waiting","Follow-up scheduled","Order drafted",
                  "Authorization requested","Authorization verified","Order scheduled","Work completed","Billing review"]
MODULES={"Projects":["Website","Infrastructure","Any"],"Service":["Any"]}
SOURCES={"Jasper One","Inkvoice","DocuSeal","Gmail","Customers","Equipment","Service tickets","Work orders","Websites","Infrastructure","Projects"}
CRITERIA=["Manual","Deposit verified","Agreement executed"]
TYPES=["Action","Event"]

def require(ok,message="Invalid workflow configuration."):
    if not ok: raise ValueError(message)

def text(value,limit=160,required=True):
    require(isinstance(value,str) and len(value)<=limit and "\0" not in value and (not required or value.strip()))
    return value.strip()

def local(value):
    parsed=datetime.fromisoformat(text(value,40))
    require(parsed.tzinfo is not None or "T" in value,"Specify a time.")
    if parsed.tzinfo is None:
        parsed=parsed.replace(tzinfo=ZONE)
        require(parsed.astimezone(UTC).astimezone(ZONE)==parsed,"This local time does not exist.")
    return parsed.astimezone(UTC)

def due(rule,event,activation=None,completed=None):
    unit=rule["unit"]
    if unit=="None":return None
    if unit=="Fixed":return local(rule["fixed"])
    start={"Event":event,"Activation":activation,"Prerequisite":completed}.get(rule["anchor"])
    if not start:return None
    start=start.astimezone(UTC)
    if unit=="Immediately":return start
    amount=rule["amount"]
    if unit=="Hours":return start+timedelta(hours=amount)
    at=start.astimezone(ZONE)
    if unit=="Business days":
        while amount:
            at+=timedelta(days=1)
            if at.weekday()<5 and at.date().isoformat() not in rule.get("holidays",[]):amount-=1
    else:at+=timedelta(days=amount*(7 if unit=="Weeks" else 1))
    return at.astimezone(UTC)

def timing(deadline,now):
    if deadline is None:return "No deadline"
    left=deadline-now
    if left<timedelta(0):return "Overdue"
    if left<=timedelta(minutes=1):return "Due immediately"
    if deadline.astimezone(ZONE).date()==now.astimezone(ZONE).date():return "Due today"
    return "Approaching due" if left<=timedelta(hours=24) else "Upcoming"

def matches(condition,context):
    if condition=="Always":return True
    if condition.startswith(("Has ","Needs ")):
        value=context.get(condition.split()[1])
        return type(value)is bool and value==condition.startswith("Has ")
    return condition==context.get("platform")

def validate(spec):
    require(isinstance(spec,dict))
    require(spec.get("module") in MODULES and spec.get("category") in MODULES[spec["module"]])
    service=spec["module"]=="Service"
    require(spec.get("trigger") in (SERVICE_TRIGGERS if service else TRIGGERS) and spec.get("condition") in CONDITIONS)
    if service:require(spec["condition"]=="Always" and not spec.get("classification"),"Choose a Service trigger.")
    require(type(spec.get("enabled")) is bool)
    extra={}
    if spec["trigger"]==KICKOFF:
        settings=spec.get("kickoff")
        require(isinstance(settings,dict) and spec["category"] in ("Website","Infrastructure"))
        require(spec["condition"]=="Always" and not spec.get("classification"))
        percent=settings.get("percent")
        require(type(percent) is int and 1<=percent<=100,"Enter a whole deposit percentage from 1 to 100.")
        platform=settings.get("platform")
        require(platform in (("Static","WordPress") if spec["category"]=="Website" else ("Infrastructure",)))
        extra["kickoff"]={"percent":percent,"platform":platform}
    items=spec.get("rows")
    require(isinstance(items,list) and 1<=len(items)<=24,"Use 1–24 outcomes.")
    holidays=spec.get("holidays",[])
    require(isinstance(holidays,list) and len(holidays)<=120)
    holidays=[date.fromisoformat(text(s,10)).isoformat() for s in holidays]
    rows=[]
    keys=set()
    for r in items:
        require(isinstance(r,dict))
        key=text(r.get("key"),42)
        require(re.fullmatch("[a-zA-Z0-9_-]+",key) and key not in keys)
        deps=r.get("deps",[])
        require(isinstance(deps,list) and len(deps)<=24 and all(k in keys for k in deps),"Choose earlier prerequisites. Remove circular or missing references.")
        require(r.get("type") in TYPES and r.get("condition") in CONDITIONS)
        require(r.get("priority") in PRIORITIES and r.get("party") in PARTIES and r.get("criteria") in CRITERIA)
        require(r.get("unit") in UNITS and r.get("anchor") in ["Event","Activation","Prerequisite"])
        require(r["anchor"]!="Prerequisite" or r.get("base") in deps,"Select an anchor prerequisite.")
        require(type(r.get("amount")) is int and 0<=r["amount"]<=3660)
        if service or extra:
            require(r["type"]=="Action" and r["criteria"]=="Manual" and r["condition"]=="Always" and r["party"]=="Operator",
                    "Service and synthetic kickoff workflows support internal operator actions only.")
        if spec["trigger"]=="Website release verified":
            require(r["type"]=="Action" and r["criteria"]=="Manual","Website release creates operator tasks only.")
        if r["unit"]=="Fixed":local(r.get("fixed"))
        if r["type"]=="Event":
            require(r.get("title") in EMIT and r["criteria"]=="Manual" and r["unit"]!="None","Select a supported event and timing.")
        rows.append(dict(key=key,title=text(r.get("title")),deps=deps,base=r.get("base") if r["anchor"]=="Prerequisite" else "",
             fixed=r.get("fixed") if r["unit"]=="Fixed" else "",notify=r.get("notify") is True,holidays=holidays,
             **{k:r[k] for k in ["type","condition","priority","party","criteria","unit","anchor","amount"]}))
        keys.add(key)
    return dict(name=text(spec.get("name")),description=text(spec.get("description",""),800,False),
        classification=text(spec.get("classification",""),100,False),completedName=text(spec.get("completedName",""),160,False),
        rows=rows,holidays=holidays,**extra,**{k:spec[k] for k in ["enabled","trigger","category","condition","module"]})

def cycles(specs):
    edges={}
    for s in specs:
        if not s["enabled"]:continue
        for r in s["rows"]:
            if r["type"]=="Event":
                edges.setdefault(s["trigger"],set()).add(r["title"])
    seen=set()
    def visit(k,path):
        require(k not in path,"Circular event chain. Change the trigger or outcome.")
        if k in seen:return
        for nxt in edges.get(k,()):visit(nxt,path|{k})
        seen.add(k)
    for k in edges:visit(k,set())

def plan(spec,context,occurred,now):
    if not matches(spec["condition"],context):return []
    result=[]
    for row in spec["rows"]:
        skipped=not matches(row["condition"],context)
        state="Skipped" if skipped else "Pending prerequisites" if row["deps"] else "Ready"
        active=now if state=="Ready" else None
        deadline=None if skipped else due(row,occurred,active)
        result.append(dict(config=row,state=state,activated=active,deadline=deadline))
    return result
