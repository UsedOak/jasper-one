from foundation.policy import justified, can_operate
from . import maintenance, previews
from configuration.calendar import today
import hashlib
import io, json, re, zipfile, ipaddress
from datetime import date
from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction
from django.db.models.functions import Lower
from .models import SiteEvent, SiteDomain, SiteMaterial, LIFECYCLES
from django.db.models import Q, F, OuterRef, Subquery
from django.http import FileResponse
from django.shortcuts import get_object_or_404 as get
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes, parser_classes
from rest_framework.parsers import JSONParser
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError, PermissionDenied
from core.websites import WebsiteField
from customers.models import Customer, Location, Opportunity
from equipment.api import uid, words, customer_info, file_info
from equipment.models import Asset
from files import storage
from files.models import Revision
from foundation.ledger import record_history
from foundation.policy import (
    BusinessAccess,
    Conflict,
    expect_version,
    require_new_business,
    active_asset,
    owned,
)
from .checks_https import domain, test_site, LABEL
from .models import (
    Project,
    Website,
    Event,
    Deployment,
    Material,
    Configuration,
    Milestone,
    STATES,
    KINDS,
    ROLES,
)


def check(ok, message="Check the project details."):
    if not ok:
        raise ValidationError(message)


def day(d, k):
    value = words(d, k, 10)
    if not value:
        return None
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise ValidationError("Check the date.")


def items(d, k):
    rows = d.get(k, [])
    check(
        isinstance(rows, list)
        and len(rows) <= 128
        and all(isinstance(i, dict) for i in rows)
    )
    return rows


def metadata(d):
    check(isinstance(d, dict))
    repo = words(d, "repository", 400)
    if repo:
        repo = WebsiteField().run_validation(repo)
        check(
            repo.startswith("https://") and "?" not in repo and "#" not in repo,
            "Use a public HTTPS repository URL without tokens.",
        )
    return dict(
        repository=repo,
        **{
            k: words(d, k, 180)
            for k in ["hosting", "hostOwner", "registrar", "domainOwner", "renewal",
                      "dns", "maintenance", "agreement", "siteNotes"]
        },
        **{
            k: day(d, k)
            for k in ["registered", "domainRenewal", "hostingRenewal", "launch"]
        },
    )


def platform(s):
    if s.wordpress:return "WordPress"
    return "Static" if s.platform.lower() in ("static","static / custom website","custom","html") else "Other"

def site_values(d, *, existing=None):
    category=words(d,"platformType",16)
    value=words(d,"platform",100) or category
    if category:
        check(category in ("Static","WordPress","Other"))
        if category=="Other":
            value=words(d,"platform",100,True)
            check(value.lower() not in ("static","static / custom website","custom","html","wordpress"),"Choose the matching platform.")
        else:value=category
    check(value,"Choose a website platform.")
    supplied = d.get("metadata", {})
    validated = metadata(supplied)
    if existing is not None:
        for key in ("domainRenewal","hostingRenewal"):
            if key in supplied and (validated[key] or "") != (existing.metadata.get(key) or ""):
                raise Conflict("Update renewal dates under Hosting and services.")
        # Legacy forms may only submit a subset. Ignore unknown client keys.
        validated = {
            **existing.metadata,
            **{key: value for key, value in validated.items() if key in supplied},
        }
    return dict(
        name=words(d, "siteName", 160, True),
        domain=domain(words(d, "domain", 253, True)),
        platform=value,wordpress=category=="WordPress" if category else d.get("wordpress") is True,
        metadata=validated,
    )


def site_data(s):
    return dict(
        id=s.pk,
        siteName=s.name,
        platform=s.platform,
        domain=s.domain,
        metadata=s.metadata,
        wordpress=s.wordpress,platformType=platform(s),
        version=s.version,
        result=s.result,
    )


def details(d, p):
    info = {k: words(d, k, 5000) for k in ["description", "scope", "notes"]}
    if p.site_id:
        label = words(d, "subdomain", 63).lower()
        check(
            not label or (platform(p.site)=="Static" and re.fullmatch(LABEL, label)),
            "Choose a single preview label for a non-WordPress project.",
        )
        info["subdomain"] = label if platform(p.site)=="Static" else p.details.get("subdomain","")
        info["workflow"] = {
            k: day(d, k)
            for k in (
                "development",
                "review",
                "customerReview",
                "revisions",
                "approval",
                "paymentVerified",
                "handoff",
                "retained",
            )
        }
        w = info["workflow"]
        check(
            not w["handoff"]
            or (
                w["approval"]
                and w["paymentVerified"]
                and max(w["approval"], w["paymentVerified"]) <= w["handoff"]
            ),
            "Record approval and verify payment before handoff.",
        )
    else:
        info.update(
            installation=day(d, "installation"),
            commissioning=day(d, "commissioning"),
            discipline=words(d, "discipline", 100),
            technical=words(d, "technical", 5000),
        )
        info["network"] = []
        for row in items(d, "network"):
            r = {
                k: words(row, k, 160)
                for k in [
                    "vlan",
                    "description",
                    "subnet",
                    "port",
                    "connection",
                    "placement",
                ]
            }
            if r["vlan"]:
                check(
                    r["vlan"].isascii()
                    and r["vlan"].isdigit()
                    and 1 <= int(r["vlan"]) <= 4094,
                    "VLAN must be 1–4094.",
                )
            if r["subnet"]:
                check("/" in r["subnet"],"Include a network prefix.")
                try:
                    ipaddress.ip_network(r["subnet"])
                except ValueError:
                    raise ValidationError("Enter a network address with its prefix.")
            check(any(r.values()), "Complete or remove the empty network row.")
            info["network"].append(r)
    info["checklist"] = [
        dict(name=words(r, "name", 160, True), done=r.get("done") is True)
        for r in items(d, "checklist")
    ]
    return info


def milestones(p):
    return (
        p.milestone_set.filter(removed=False)
        .order_by("created")
        .values("id", "name", "expected", "actual")
    )


def set_dates(p, d):
    remaining = {r.id: r for r in p.milestone_set.filter(removed=False)}
    for row in items(d, "milestones"):
        m = (
            remaining.pop(uid(row["id"]), None)
            if row.get("id")
            else Milestone(project=p)
        )
        check(m, "Milestone does not belong to this project.")
        m.name = words(row, "name", 160, True)
        m.expected = day(row, "expected")
        m.actual = day(row, "actual")
        m.save()
    p.milestone_set.filter(id__in=remaining).update(removed=True)


def summary(p):
    return dict(
        id=p.id,
        code=p.code,
        name=p.name,
        kind=p.kind,
        status=p.status,
        archived=p.archived,
        version=p.version,
        customer=customer_info(p.customer),
        location=p.location_id,
        place=p.location.name if p.location else "",
        origin=p.origin_id,
        opportunity=p.origin.name if p.origin else "",
        site=p.site_id,
        domain=p.site.domain if p.site else "",
    )


def wiring(p):
    from workflows.models import Wire
    return [dict(**w.data,source=str(w.source_id or ""),destination=str(w.destination_id or ""))
            for w in Wire.objects.filter(project=p,removed=False).order_by("created")]

def set_wiring(p,d):
    from workflows.models import Wire
    if p.site_id or "wires" not in d:return
    existing=wiring(p)
    proposed=[]
    for row in items(d,"wires"):
        data={}
        ends={}
        for key in ("source","destination"):
            asset=None
            if row.get(key):
                asset=owned(Asset,p.customer,uid(row[key]))
                check(not asset.retired and (not p.location_id or not asset.location_id or asset.location_id==p.location_id),"Equipment does not match service location.")
            ends[key]=asset
            data[key+"Label"]=asset.name if asset else words(row,key+"Label",160,True)
            data[key+"Port"]=words(row,key+"Port",100,True)
        proposed.append(Wire(project=p,data=data,**ends))
    if existing==[dict(**w.data,source=str(w.source_id or ""),destination=str(w.destination_id or "")) for w in proposed]:return
    Wire.objects.filter(project=p,removed=False).update(removed=True)
    Wire.objects.bulk_create(proposed)

def snapshot(p):
    return dict(
        name=p.name,
        status=p.status,
        archived=p.archived,
        customer=p.customer_id,
        location=p.location_id,
        origin=p.origin_id,
        site=p.site_id,
        details=p.details,
        wires=wiring(p),milestones=list(milestones(p)),
    )


def history(p, actor, action, reason="", **changes):
    record_history(
        Event,
        project=p,
        actor=actor,
        customer=p.customer,
        version=p.version,
        action=action,
        reason=reason,
        changes=json.loads(json.dumps(changes, cls=DjangoJSONEncoder)),
    )
    from notifications.center import project_changed

    project_changed(
        p, actor, before=changes.get("before"), after=changes.get("after")
    )


def changed(p, actor, action, reason="", **changes):
    p.version += 1
    p.save()
    history(p, actor, action, reason, **changes)


def transfer(source, target, actor):
    if source.sites.filter(domain__in=target.sites.values("domain")).exists():
        raise Conflict(
            "Both customers have the same website domain. Resolve website identities before merging."
        )
    from .terms import require_disposition
    require_disposition(source.sites.all())
    source.sites.update(customer=target, version=F("version") + 1)
    for p in Project.objects.filter(customer=source):
        p.customer = target
        changed(p, actor, "customer_merged", before=source.id, after=target.id)


def writable(p, d):
    expect_version(p.version, d.get("version"))
    require_new_business(p.customer)
    if p.archived:
        raise PermissionDenied("Archived project is read-only.")


def pin(actor, asset, backup, d, session):
    from foundation.policy import unlocked

    storage.lock()
    check(unlocked(session, asset.id, timezone.now()), "Verify access again.")
    p = get(Project, pk=uid(d.get("project")), kind="Infrastructure")
    writable(p, d)
    link = get(Deployment, asset=asset, project=p)
    check(
        Asset.objects.filter(pk=asset.pk, customer=p.customer, retired=None).exists()
        and backup.customer_id == p.customer_id,
        "Check the original owner.",
    )
    check(
        Configuration.objects.get_or_create(deployment=link, backup=backup)[1],
        "Revision already linked.",
    )
    changed(p, actor, "configuration_linked", link=link.id, revision=backup.id)


def export(p, d, actor):
    check(p.site_id, "Handover is available for websites only.")
    ids = d.get("selected")
    check(isinstance(ids, list) and 0 < len(ids) <= 500, "Select deliverables.")
    files = p.material_set.filter(
        pk__in=[uid(i) for i in ids],
        role="Deliverable",
        revision__node__state="active",
        revision__node__link__customer=p.customer,
    ).select_related("revision__blob")
    check(files.count() == len(ids), "Choose active deliverables from this project.")
    output = io.BytesIO()
    total = 0
    with zipfile.ZipFile(output, "w") as z:
        for i, item in enumerate(files.order_by("created"), 1):
            r = item.revision
            total += r.blob.size
            check(total <= 128 << 20, "Select up to 128 MiB.")
            name = re.sub(r"[^\w. -]", "_", r.original).strip(". ") or "file"
            try:
                z.writestr(f"Deliverables/{i:03}-{name}", storage.read(r.blob))
            except OSError:
                raise ValidationError("File integrity check failed.")
    history(p, actor, "handover_exported", materials=ids)
    output.seek(0)
    return FileResponse(output, as_attachment=True, filename=p.code + "-handover.zip")


def read(p):
    result = summary(p)
    links = []
    for link in p.deployment_set.select_related("asset", "location"):
        a = link.asset
        current = a.customer_id == p.customer_id
        links.append(
            dict(
                id=a.id,
                name=a.name if current else "Transferred equipment",
                code=a.code,
                placement=link.placement,
                location=link.location.name if link.location else "",
                current=current,
            )
        )
    return dict(
        **result,
        details=p.details,
        wires=wiring(p),milestones=list(milestones(p)),
        preview=p.preview,
        website=dict(site_data(p.site),preview=current_preview(p.site) if p.site.customer_id == p.customer_id else None,maintenance=maintenance.resolve(
            maintenance.designated(Website.objects.filter(pk=p.site_id,customer=p.customer)).values_list(
                "contract",flat=True).first(),today())) if p.site else None,
        assets=links,
        files=[
            dict(
                **file_info(m.revision),
                key=m.pk,
                role=m.role,
                original=m.revision.original,
            )
            for m in p.material_set.select_related(
                "revision__node", "revision__blob"
            ).order_by("-created")
        ],
        events=list(
            p.event_set.order_by("-created").values(
                "created", "action", "version", "actor__username", "reason"
            )
        ),
    )


def aliases(site):
    return list(site.sitedomain_set.filter(ended=None, primary=False)
                .order_by("host").values_list("host", flat=True))


def save_site(d, actor, customer, site=None, *, intent=None, fingerprint=""):
    """Called under storage.lock in the project or standalone transaction."""
    require_new_business(customer)
    if site:
        expect_version(site.version, d.get("siteVersion"))
    values = site_values(d, existing=site)
    check(type(d.get("wordpress", False)) is bool)
    check(values["wordpress"] or "wordpress" not in values["platform"].casefold(),
          "Choose the WordPress workflow for this platform.")
    if site:
        check(values["wordpress"] == site.wordpress,
              "Changing hosting workflows requires separate review.")
    lifecycle = d.get("lifecycle", site.lifecycle if site else "")
    check(lifecycle in LIFECYCLES or lifecycle == "", "Check website status.")
    if site and lifecycle in ("Retired", "Handed over") and lifecycle != site.lifecycle:
        from .terms import require_disposition
        require_disposition(Website.objects.filter(pk=site.pk))
    supplied = d.get("aliases", aliases(site) if site else [])
    check(isinstance(supplied, list) and len(supplied) <= 100)
    hosts = {values["domain"]: True}
    for alias in supplied:
        host = domain(alias)
        check(host not in hosts, "List each domain only once.")
        hosts[host] = False
    claims = SiteDomain.objects.filter(ended=None, host__in=hosts)
    others = Website.objects.annotate(host=Lower("domain")).filter(host__in=hosts)
    if site:
        claims = claims.exclude(site=site)
        others = others.exclude(pk=site.pk)
    if claims.exists() or others.exists():
        raise Conflict("Domain already recorded. Review the website before continuing.")
    if site:
        if site.domain != values["domain"]:
            site.result = {}
        site.version += 1
        site.domain_review = False
        for key, value in values.items():
            setattr(site, key, value)
        action = "updated"
    else:
        site = Website(customer=customer, **values)
        action = "registered"
    site.lifecycle = lifecycle
    site.save()
    previews.register(site)
    for claim in site.sitedomain_set.filter(ended=None):
        if hosts.get(claim.host) == claim.primary:
            del hosts[claim.host]
        else:
            claim.ended = timezone.now()
            claim.save(update_fields=["ended"])
    SiteDomain.objects.bulk_create([
        SiteDomain(site=site, host=host, primary=primary) for host, primary in hosts.items()
    ])
    record_history(SiteEvent, actor=actor, site=site, customer=customer,
                   version=site.version, action=action,
                   intent=intent, fingerprint=fingerprint,
                   snapshot=dict(values, lifecycle=lifecycle, aliases=aliases(site)))
    return site


def current_preview(site):
    return previews.describe(site_previews(Website.objects.select_related("customer")).get(pk=site.pk))


def site_detail(site):
    contract = site.siteevent_set.filter(customer=site.customer,action="maintenance").order_by("-version").first()
    events = site.siteevent_set.order_by("-version")[:50]
    return Response(dict(
        **site_data(site), customer=customer_info(site.customer), preview=current_preview(site),
        maintenance=maintenance.resolve(contract.snapshot if contract else None,today()),
        aliases=aliases(site), lifecycle=site.lifecycle, review=site.domain_review,
        materials=[dict(**file_info(m.revision),role=m.role)
                   for m in site.sitematerial_set.filter(
                       revision__node__link__customer=site.customer,revision__node__state="active"
                   ).select_related("revision__node","revision__blob").order_by("-created")[:100]],
        deployments=[dict(project=d.project_id,name=d.project.name,created=d.created,
                          asset=d.asset.name if d.asset.customer_id==site.customer_id else "Transferred equipment")
                     for d in Deployment.objects.filter(project__site=site,project__customer=site.customer)
                     .select_related("asset","project").order_by("-created","pk")[:50]],
        history=[dict(action=e.action, created=e.created,
                      maintenance=e.snapshot.get("maintenance") if e.customer_id==site.customer_id else None, domain=e.snapshot["domain"],
                      aliases=e.snapshot["aliases"], lifecycle=e.snapshot["lifecycle"])
                 for e in events],
    ))


@transaction.atomic
def manage_site(d, actor, action):
    if action=="maintenance" and not can_operate(actor):
        raise PermissionDenied()
    storage.lock()
    intent = uid(d.get("intent"))
    fingerprint = hashlib.sha256(json.dumps(d, sort_keys=True).encode()).hexdigest()
    previous = SiteEvent.objects.filter(intent=intent).select_related("site__customer").first()
    if previous:
        if (previous.actor_id != actor.pk or previous.fingerprint != fingerprint
                or previous.customer_id != previous.site.customer_id):
            raise Conflict("This submission has changed. Reload before saving.")
        require_new_business(previous.site.customer)
        return site_detail(previous.site)
    if action == "registerSite":
        customer = get(Customer.objects.select_for_update(), pk=uid(d.get("customer")))
        return site_detail(save_site(d, actor, customer, intent=intent, fingerprint=fingerprint))
    site = get(Website.objects.select_for_update(), pk=uid(d.get("id")))
    if action == "previewPreference":
        require_new_business(site.customer)
        expect_version(site.version, d.get("siteVersion"))
        manual = d.get("manual")
        check(type(manual) is bool)
        previews.register(site)
        check(not manual or current_preview(site)["supplied"], "Link a screenshot first.")
        previews.SitePreview.objects.filter(pk=site.pk).update(manual=manual)
        site.version += 1
        site.save(update_fields=["version"])
        record_history(SiteEvent, actor=actor, customer=site.customer, site=site, version=site.version,
                       action="preview preference", intent=intent, fingerprint=fingerprint,
                       snapshot=dict(domain=site.domain, aliases=aliases(site), lifecycle=site.lifecycle, manual=manual))
        return site_detail(site)
    if action=="maintenance":
        require_new_business(site.customer)
        check(site.lifecycle not in ("Retired","Handed over"),"Review website ownership first.")
        expect_version(site.version,d.get("siteVersion"))
        fact=maintenance.designation(d.get("status"),d.get("through") or "",words(d,"source",180))
        reason=words(justified(actor,d),"reason",500,True)
        site.version += 1
        site.save(update_fields=["version"])
        record_history(SiteEvent,actor=actor,customer=site.customer,site=site,version=site.version,
                       action="maintenance",intent=intent,fingerprint=fingerprint,
                       snapshot=dict(domain=site.domain,aliases=aliases(site),lifecycle=site.lifecycle,
                                     maintenance=fact,reason=reason))
        return site_detail(site)
    if action == "siteMaterial":
        require_new_business(site.customer)
        expect_version(site.version, d.get("siteVersion"))
        revision = get(Revision, node_id=uid(d.get("node")),node__link__customer=site.customer,
                       node__state="active",number=F("node__current"))
        expect_version(revision.number, d.get("number"))
        role = words(d,"role",24,True)
        check(role in ("Document","Screenshot"))
        check(role != "Screenshot" or file_info(revision)["photo"], "Choose an image.")
        check(SiteMaterial.objects.get_or_create(site=site,revision=revision,role=role)[1],
              "This revision is already linked.")
        site.version += 1
        site.save(update_fields=["version"])
        record_history(SiteEvent,actor=actor,customer=site.customer,site=site,
                       version=site.version,action="file linked",intent=intent,fingerprint=fingerprint,
                       snapshot=dict(domain=site.domain,aliases=aliases(site),lifecycle=site.lifecycle,
                                     revision=str(revision.identity),role=role))
        return site_detail(site)
    return site_detail(save_site(d, actor, site.customer, site, intent=intent, fingerprint=fingerprint))


def site_previews(rows):
    from django.db.models import Exists
    from django.db.models.functions import Coalesce
    from datetime import datetime, timezone as utc
    rows = rows.select_related("capture", "customer__retirement").defer("capture__image").annotate(
        earliest=Coalesce("capture__changed_domain", datetime(1970,1,1,tzinfo=utc.utc)))
    def latest(field):
        filters = dict(role="Screenshot", created__gte=OuterRef("earliest"),revision__node__state="active",
                       revision__node__link__customer_id=OuterRef("customer_id"))
        direct = SiteMaterial.objects.filter(site_id=OuterRef("pk"),**filters)
        projects = Material.objects.filter(project__site_id=OuterRef("pk"),**filters)
        from django.db.models import Case, When
        old = projects.order_by("-created","pk")
        new = direct.order_by("-created","pk")
        from django.db.models.lookups import GreaterThanOrEqual
        recent = GreaterThanOrEqual(Subquery(new.values("created")[:1]), Subquery(old.values("created")[:1]))
        return Case(When(recent | ~Exists(old),then=Subquery(new.values(field)[:1])),
                    default=Subquery(old.values(field)[:1]))
    return maintenance.designated(rows).annotate(photo=latest("revision__node_id"),edition=latest("revision__number"))


def websites(d):
    from datetime import timedelta
    from configuration.calendar import today
    from django.db.models import Exists
    from .models import Coverage, RenewalDecision

    local = today()
    rows = Website.objects.select_related("customer").order_by("name", "id")
    if d.get("customer"):
        rows = rows.filter(customer=uid(d["customer"]))
    exists=rows.exists()
    if not d.get("all"):
        rows = rows.exclude(customer__status="Archived")
        if d.get("lifecycle") != "Retired":
            rows = rows.exclude(lifecycle="Retired")
    if d.get("lifecycle"):
        rows = rows.filter(lifecycle=words(d, "lifecycle", 16))
    q = words(d, "q", 180)
    if q:
        rows = rows.filter(
            Q(name__icontains=q)
            | Q(domain__icontains=q)
            | Q(pk__in=SiteDomain.objects.filter(ended=None, host__icontains=q).values("site_id"))
            | Q(platform__icontains=q)
            | Q(customer__name__icontains=q)
        )
    current = Coverage.objects.filter(site_id=OuterRef("pk"),ended=None)
    upcoming = RenewalDecision.objects.filter(
        service__state="Active", service__coverage__site_id=OuterRef("pk"),
        service__coverage__ended=None,
    ).filter(Q(coverage=None)|Q(coverage__site_id=OuterRef("pk"),coverage__ended=None)
    ).exclude(state="Resolved").order_by("due","pk")
    rows = rows.annotate(
        deadline=Subquery(upcoming.values("due")[:1]),
        renewer=Subquery(upcoming.values("service__renewer")[:1]),
        category=Subquery(upcoming.values("service__category")[:1]),
        promise=Subquery(upcoming.values("coverage_id")[:1]),
        draft=Exists(current.filter(service__state="Draft")),
        incomplete=Exists(current.filter(service__state="Active").filter(
            Q(service__renewer="Unknown")|Q(service__expires=None,service__renewal=None,service__cancellation=None))),
    )
    if d.get("responsibility"):
        rows = rows.filter(Exists(current.filter(service__state="Active",
                                                service__renewer=words(d,"responsibility",32))))
    if d.get("attention") == "overdue":
        rows = rows.filter(deadline__lt=local)
    elif d.get("attention") == "soon":
        rows = rows.filter(deadline__range=(local,local+timedelta(days=90)))
    elif d.get("attention") == "missing":
        rows = rows.filter(Q(draft=True)|Q(incomplete=True)|Q(deadline=None)|Q(domain_review=True))
    rows = rows.order_by(F("deadline").asc(nulls_last=True),"name","pk")
    rows = site_previews(rows)
    page = d.get("page", 1)
    check(type(page) is int and 1 <= page <= 100000)
    return dict(
        exists=exists,count=rows.count(),
        items=[
            dict(
                id=s.id,
                maintenance=maintenance.resolve(s.contract,local),version=s.version, siteName=s.name, lifecycle=s.lifecycle, review=s.domain_review,
                draft=s.draft, days=(s.deadline-local).days if s.deadline else None,
                obligation="Customer coverage" if s.promise else s.category,
                renewer=s.renewer,
                domain=s.domain,
                platform=s.platform,
                customer=customer_info(s.customer),
                preview=(preview := previews.describe(s)), photo=preview["photo"],
            )
            for s in rows[(page - 1) * 24 : page * 24]
        ],
    )


def project_covers(batch):
    sites = site_previews(Website.objects.filter(pk__in=[p.site_id for p in batch if p.site_id]))
    return {(site.pk,site.customer_id):previews.describe(site)["photo"] for site in sites}


def listing(d):
    rows = Project.objects.select_related(
        "customer", "location", "origin", "site"
    ).order_by("-created")
    for key in ["customer", "site", "origin"]:
        if d.get(key):
            rows = rows.filter(**{key: uid(d[key])})
    if d.get("deployment__asset"):
        rows = rows.filter(
            customer_id=F("deployment__asset__customer_id"),
            deployment__asset=uid(d["deployment__asset"]),
        )
    exists=rows.exists()
    if not d.get("all"):
        rows = rows.filter(archived=False).exclude(customer__status="Archived")
    for key in ["status", "kind"]:
        if d.get(key):
            rows = rows.filter(**{key: words(d, key)})
    q = words(d, "q", 180)
    if q:
        match = (
            Q(name__icontains=q)
            | Q(customer__name__icontains=q)
            | Q(site__name__icontains=q)
            | Q(site__domain__icontains=q)
            | Q(location__name__icontains=q)
            | Q(details__discipline__icontains=q)
            | Q(reference__icontains=q)
        )
        upper = q.strip().upper()
        if re.fullmatch(r"(?:[A-Z0-9]{2,8}-)?[0-9]{1,18}", upper):
            match |= Q(reference__iexact=upper) | Q(
                number=int(upper.rsplit("-", 1)[-1])
            )
        rows = rows.filter(match)
    cover = Material.objects.filter(
        project_id=OuterRef("pk"),
        role__in=["Screenshot", "Photo"],
        revision__blob__kind__in=["JPEG", "PNG", "WEBP", "GIF"],
    ).order_by("-created")
    rows = rows.annotate(
        photo=Subquery(cover.values("revision__node_id")[:1]),
        edition=Subquery(cover.values("revision__number")[:1]),
    )
    page = d.get("page", 1)
    check(type(page) is int and 1 <= page <= 100000)
    batch = list(rows[(page - 1) * 24 : page * 24])
    covers = project_covers(batch)
    return dict(
        exists=exists,count=rows.count(),
        items=[
            dict(
                **summary(p),
                photo=covers.get((p.site_id,p.customer_id),"") if p.site_id else
                      f"/api/files/{p.photo}/{p.edition}/thumb" if p.photo else "",
            )
            for p in batch
        ],
    )


def create(d, actor):
    c = get(Customer, pk=uid(d.get("customer")))
    require_new_business(c)
    kind = words(d, "kind")
    check(kind in KINDS)
    p = Project(customer=c, kind=kind)
    if d.get("origin"):
        p.origin = owned(Opportunity, c, uid(d["origin"]))
        check(
            not p.origin.archived
            and p.origin.stage in ["Accepted", "Converted"]
            and d.get("confirmed") is True,
            "Confirm an accepted or converted opportunity. No authorization is implied.",
        )
    if kind == "Website":
        if d.get("site"):
            p.site = owned(Website, c, uid(d["site"]))
        else:
            p.site = save_site(d, actor, c)
    else:
        check(not d.get("site"))
    return p


@transaction.atomic
def change(d, actor, action, result=None, *, synthetic=False):
    storage.lock()
    if action == "create":
        p = create(d, actor)
        if p.origin_id and not synthetic:
            from core.inbox import reveal
            from core.models import WebsiteGate

            gate = WebsiteGate.objects.filter(opportunity_id=p.origin_id).first()
            if gate and "synthetic" in reveal(gate, gate.binding, "scope"):
                raise Conflict("This test opportunity already has automatic project creation enabled.")
    else:
        p = get(Project, pk=uid(d.get("id")))
        expect_version(p.version, d.get("version"))
        require_new_business(p.customer)
        if action in ("archive", "restore"):
            check(p.archived != (action == "archive"))
            p.archived = action == "archive"
            changed(
                p, actor, action, words(justified(actor, d), "reason", 500, True), archived=p.archived
            )
            return Response(read(p))
        writable(p, d)
    if action == "checklist":
        check(set(d) == {"action", "id", "version", "done"})
        rows = p.details.get("checklist", [])
        states = d["done"]
        check(isinstance(states, list) and len(states) == len(rows) and rows
              and all(type(v) is bool for v in states), "Review the checklist.")
        if p.details.get("execution"):
            from core import execution, synthetic_kickoff
            gate = execution.enrollment(p)
            check(p.status not in ("Completed", "On hold") and gate
                  and synthetic_kickoff.task_current(gate.signal),
                  "Review execution and evidence holds first.")
        updated = [dict(row, done=value) for row, value in zip(rows, states)]
        if updated != rows:
            p.details = {**p.details, "checklist": updated}
            changed(p, actor, "updated", before={"checklist": rows}, after={"checklist": updated})
        return Response(read(p))
    if action == "edit":
        check(
            isinstance(d.get("milestones"), list)
            and isinstance(d.get("checklist"), list)
            and (p.site_id or isinstance(d.get("network"), list)),
            "Submit the complete project form.",
        )
    if action in ("create", "edit"):
        before = snapshot(p) if action == "edit" else None
        p.name = words(d, "name", 160, True)
        p.status = words(d, "status", 32, True)
        check(p.status in STATES)
        if d.get("location"):
            site = owned(Location, p.customer, uid(d["location"]))
            check(
                not site.archived or site.pk == p.location_id,
                "Choose an active location.",
            )
            p.location = site
        else:
            p.location = None
        if before and p.site:
            expect_version(p.site.version, d.get("siteVersion"))
        execution = p.details.get("execution")
        if execution:
            check(p.status==before["status"] and p.status not in ["Completed","On hold"],"Execution controls the project stage. Review holds first.")
            from core import execution as delivery
            from core import synthetic_kickoff
            gate=delivery.enrollment(p)
            check(gate,"Check project enrollment.")
            check(synthetic_kickoff.task_current(gate.signal),"Review the project evidence before editing.")
        p.details = details(d, p)
        if execution:
            check(p.details["scope"]==before["details"]["scope"],"Preserve the approved scope.")
            p.details["execution"]=execution
        if before:
            p.version += 1
        p.save()
        set_dates(p, d)
        set_wiring(p,d)
        history(
            p,
            actor,
            "created" if not before else "updated",
            before=before,
            after=snapshot(p),
        )
        if p.origin_id:
            from core.kickoff import project_changed
            project_changed(p, actor)
            if execution:
                delivery.advance(p,actor)
    elif action in ("website", "test"):
        s = p.site
        check(s)
        expect_version(s.version, d.get("siteVersion"))
        before = site_data(s)
        if action == "website":
            save_site(d, actor, p.customer, s)
        else:
            check(result and result["domain"] == s.domain)
            s.result = result
            s.version += 1
            s.save()
        changed(
            p,
            actor,
            "website_updated" if action == "website" else "website_checked",
            before=before,
            after=site_data(s),
        )
    elif action in ("publish", "remove"):
        check(
            p.site and platform(p.site)=="Static" and p.details["subdomain"],
            "Save a non-WordPress preview label first.",
        )
        label = p.details["subdomain"]
        p.preview = dict(
            request=action,
            desired=label + ".jasperitfl.com",
            state="Blocked · provisioning is not connected. No hosting changes made.",
        )
        changed(p, actor, "preview_" + action + "_requested", **p.preview)
    elif action == "asset":
        a = owned(Asset, p.customer, uid(d.get("asset")))
        active_asset(a)
        check(
            not p.deployment_set.filter(asset=a).exists(),
            "Equipment already associated.",
        )
        deployment = Deployment.objects.create(
            project=p, asset=a, location=a.location, placement=a.placement
        )
        changed(p, actor, "equipment_linked", asset=a.id, deployment=deployment.id)
    elif action == "material":
        role = words(d, "role")
        check(
            role in ROLES
            and (p.site_id or role not in ["Deliverable", "Screenshot", "Branding"]),
            "Choose an applicable file role.",
        )
        revision = get(
            Revision,
            node_id=uid(d.get("node")),
            node__link__customer=p.customer,
            node__state="active",
            number=F("node__current"),
        )
        expect_version(revision.number, d.get("number"))
        if role in ("Photo", "Screenshot"):
            check(file_info(revision)["photo"], "Choose an image.")
        check(
            Material.objects.get_or_create(project=p, revision=revision, role=role)[1],
            "Already linked.",
        )
        changed(p, actor, "material_linked", revision=revision.identity, role=role)
    elif action == "export":
        return export(p, d, actor)
    else:
        raise ValidationError("Unknown project operation.")
    return Response(read(p))


@api_view(["POST"])
@permission_classes([BusinessAccess])
@parser_classes([JSONParser])
def projects(request):
    d = request.data
    check(isinstance(d, dict))
    action = words(d, "action", 32, True)
    actor = request.user
    if action == "list":
        return Response(listing(d))
    if action in ("terms", "saveTerm", "reviewRenewal", "endCoverage"):
        from .terms import endpoint
        return endpoint(d, actor)
    if action == "reachability":
        return foreground_check(d)
    if action == "siteDetail":
        return site_detail(get(Website.objects.select_related("customer"), pk=uid(d.get("id"))))
    if action == "refreshPreview":
        with transaction.atomic():
            site = get(Website.objects.select_for_update(), pk=uid(d.get("id")))
            expect_version(site.version, d.get("siteVersion"))
            previews.request_refresh(site)
            return Response(current_preview(site))
    if action in ("previewPreference", "registerSite", "updateSite", "siteMaterial", "maintenance"):
        return manage_site(d, actor, action)
    if action == "websites":
        return Response(websites(d))
    if action == "detail":
        return Response(read(get(Project, pk=uid(d.get("id")))))
    if action == "options":
        c = get(Customer, pk=uid(d.get("customer")))
        return Response(
            dict(
                sites=[site_data(s) for s in c.sites.order_by("name")],
                locations=list(
                    c.location_set.filter(archived=False).values(
                        "id", "name", "address"
                    )
                ),
                opportunities=list(
                    c.opportunity_set.filter(
                        archived=False, stage__in=["Accepted", "Converted"]
                    ).values("id", "stage", "name")
                ),
            )
        )
    if action == "test":
        p = get(Project, pk=uid(d.get("id")))
        writable(p, d)
        check(
            p.site and d.get("authorized") is True and d.get("domain") == p.site.domain,
            "Confirm permission for the saved public domain.",
        )
        expect_version(p.site.version, d.get("siteVersion"))
        return change(d, actor, action, test_site(p.site.domain))
    return change(d, actor, action)


def foreground_check(d):
    from datetime import timedelta
    from django.db import connection
    from .models import ForegroundCheck
    from .checks_https import category

    def current():
        site = get(Website.objects.select_related("customer"), pk=uid(d.get("id")))
        require_new_business(site.customer)
        check(site.lifecycle == "Live" and not site.domain_review and site.domain == d.get("domain")
              and d.get("version") == site.version, "Refresh the website to check its primary domain.")
        return site

    def empty(reason):
        return Response(dict(category=reason, status=None, checkedAt=None, cached=False,
                             retryAt=timezone.now()+timedelta(seconds=15)))

    site = current()
    host = domain(site.domain)
    if any(host == suffix or host.endswith("." + suffix)
           for suffix in ("example.org", "example.net", "example.com", "test")):
        return empty("skipped")
    # A session lock spans the bounded HEAD without holding any transaction or row lock.
    key = int.from_bytes(hashlib.sha256(site.pk.bytes+b"foreground").digest()[:8],signed=True)
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_try_advisory_lock(%s)", [key])
        if not cursor.fetchone()[0]:
            return empty("busy")
        try:
            current()
            reading = ForegroundCheck.objects.filter(site=site,version=site.version).first()
            lifetime = 15 if d.get("refresh") is True else 60
            cached = bool(reading and timezone.now() < reading.checked+timedelta(seconds=lifetime))
            if not cached:
                result = test_site(host)
                current()
                reading, _ = ForegroundCheck.objects.update_or_create(site=site, defaults=dict(
                    checked=timezone.now(), version=site.version, category=category(result),
                    status=result.get("status")))
            return Response(dict(category=reading.category, status=reading.status,
                                 checkedAt=reading.checked, cached=cached,
                                 retryAt=reading.checked+timedelta(seconds=15)))
        finally:
            cursor.execute("SELECT pg_advisory_unlock(%s)", [key])
