"""Transactional service terms. Provider money and evidence never enter operational data."""
from datetime import date
import hashlib
import json
import re

from django.db import transaction
from django.db.models import Prefetch, Max, Exists, OuterRef, Q
from django.forms.models import model_to_dict
from django.shortcuts import get_object_or_404 as get
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from files import storage
from foundation.ledger import record_history
from foundation.policy import Conflict, can_operate, expect_version, justified, require_new_business
from notifications.center import _resolve_rows
from notifications.models import Notification
from .api import check, day, uid, words
from .models import Coverage, ProviderService, RenewalDecision, TermRevision, Website
from .renewals import BANDS, coverage_gap, provider_deadline, decisions, process
from configuration.calendar import zone

PARTIES = ("Unknown","Jasper","Customer","Other","Not applicable")
DATES = ("effective","expires","renewal","cancellation")
STATES = {"Waiting for customer":"Waiting", "On hold":"On hold", "Resume":"Ready"}


def require_disposition(sites):
    if Coverage.objects.filter(site__in=sites, ended=None, service__state__in=["Active","Draft"]).exists():
        raise Conflict("Review website service responsibilities before this change.")


def parse_date(data, key):
    raw = day(data, key)
    return date.fromisoformat(raw) if raw else None


def view(site, actor, page=1, focus=None):
    check(type(page) is int and 1 <= page <= 100000)
    owner = can_operate(actor)
    links = Coverage.objects.filter(site=site, ended=None).select_related("service")
    if owner:
        links = links.prefetch_related(Prefetch("service__termrevision_set",
            queryset=TermRevision.objects.only("service_id","action","created","version","reason","evidence","snapshot")
                    .order_by("-version")[:20], to_attr="recent_revisions"))
    else:
        links = links.defer("service__notes","service__expected_cents","service__agreement")
    links = links.prefetch_related(
        Prefetch("service__renewaldecision_set", queryset=RenewalDecision.objects.exclude(state="Resolved")),
        Prefetch("service__coverage_set", queryset=Coverage.objects.filter(ended=None).select_related("site"))
    ).order_by("created","pk")
    if focus:
        selected = RenewalDecision.objects.filter(pk=uid(focus),service_id=OuterRef("service_id")).filter(
            Q(coverage_id=None)|Q(coverage_id=OuterRef("pk"))).exclude(state="Resolved")
        links = links.annotate(selected=Exists(selected)).order_by("-selected","created","pk")
    rows = []
    page_links = list(links[(page-1)*25:page*25+1])
    for link in page_links[:25]:
        s = link.service
        covered = list(s.coverage_set.all())
        shared = len(covered)>1
        row = dict(id=s.pk, version=s.version, category=s.category, provider=s.provider,
                   state=s.state, renewer=s.renewer, payer=s.payer, decider=s.decider,
                   auto_renew=s.auto_renew, interval=s.interval, included_through=link.included_through,
                   gap=coverage_gap(s.expires, link.included_through),
                   **{k:getattr(s,k) for k in DATES})
        row["providerReview"] = owner or not shared
        if owner or not shared:
            row["resource"] = s.resource
        if owner:
            row.update(expected_cents=s.expected_cents, agreement=s.agreement, notes=s.notes,
                       sites=[dict(id=c.site_id,name=c.site.name, included_through=c.included_through)
                              for c in covered])
        row["decisions"] = [dict(id=r.pk, due=r.due, state=r.state, follow_up=r.follow_up, followed_on=r.followed_on,
                                  purpose="Coverage" if r.coverage_id else "Provider")
                            for r in s.renewaldecision_set.all()
                            if r.coverage_id == link.pk or not r.coverage_id]
        if owner:
            row["history"] = [dict(action=h.action,created=h.created,version=h.version,
                                   reason=h.reason,evidence=h.evidence,
                                   renewal=expense_source(h)) for h in s.recent_revisions]
        rows.append(row)
    if owner:
        from finance.sources import claims
        sources = [h["renewal"] for row in rows for h in row["history"] if h["renewal"]]
        linked = claims("renewal",[item["id"] for item in sources])
        for item in sources:
            if item["id"] in linked:
                item["expense"] = linked[item["id"]]
    return Response(dict(items=rows, more=len(page_links)>25, administrator=actor.is_superuser, canManageServices=owner,
                         today=timezone.now().astimezone(zone()).date(), bands=BANDS))


def expense_source(revision):
    if revision.action!="Renewed":
        return None
    reviewed=revision.snapshot.get("reviewed")
    service=revision.snapshot["service"]
    if not reviewed or reviewed["coverage"] or service["payer"]!="Jasper":
        return None
    return dict(id=reviewed["id"],cycle=reviewed["cycle"],
                shared=sum(not c["ended"] for c in revision.snapshot["coverage"])>1,provider=service["provider"],category=service["category"],
                expected_cents=service["expected_cents"])


def configure(s, d, site):
    s.category = words(d,"category",32,True)
    check(s.category in ("Domain","Hosting","SSL","Maintenance","Other"))
    s.resource = words(d,"resource",253,True)
    s.provider = words(d,"provider",180)
    s.interval = words(d,"interval",48)
    s.agreement = words(d,"agreement",180)
    s.notes = words(d,"notes",4000)
    for k in ("payer","renewer","decider"):
        value = d.get(k,"Unknown")
        check(value in PARTIES)
        setattr(s,k,value)
    s.auto_renew = d.get("auto_renew","Unknown")
    check(s.auto_renew in ("Yes","No","Unknown","Not applicable"))
    for k in DATES:
        setattr(s,k,parse_date(d,k))
    check(not s.effective or all(not value or value >= s.effective for value in (s.expires,s.renewal)),
          "Check the effective and provider dates.")
    cost = words(d,"cost",16)
    check(not cost or re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,2})?",cost),"Enter a USD amount.")
    s.expected_cents = int(cost.split(".")[0])*100 + int((cost.partition(".")[2]+"00")[:2]) if cost else None
    s.state = "Active"
    s.save()
    # Existing links can only be removed through explicit disposition.
    links = d.get("sites")
    check(isinstance(links,list) and 1 <= len(links) <= 100)
    seen = set()
    for item in links:
        check(isinstance(item,dict))
        key = uid(item.get("id"))
        check(key not in seen)
        seen.add(key)
        target = get(Website.objects.select_related("customer"),pk=key)
        require_new_business(target.customer)
        check(target.lifecycle not in ("Retired","Handed over"),"Review the website status first.")
        Coverage.objects.update_or_create(service=s,site=target,ended=None,
            defaults=dict(included_through=parse_date(item,"included_through")))
    check(site.pk in seen and not s.coverage_set.filter(ended=None).exclude(site_id__in=seen).exists(),
          "Review all covered websites before saving.")


def close(row, at):
    row.state = "Resolved"
    row.version += 1
    row.follow_up = None
    row.next_check = None
    row.save()
    _resolve_rows(Notification.objects.filter(source_type="renewal",source_id=row.pk),
                  "source_closed",at=at)


def synchronize(s, at, today, moved=False):
    due = provider_deadline(s.cancellation,s.renewal,s.expires)
    targets = {None:due}
    targets.update({c.pk:c.included_through for c in s.coverage_set.filter(ended=None)})
    existing = {r.coverage_id:r for r in s.renewaldecision_set.select_for_update().exclude(state="Resolved")}
    for key, row in existing.items():
        if not targets.get(key) or s.state != "Active":
            close(row,at)
    if s.state != "Active":
        return
    for key, deadline in targets.items():
        if not deadline:
            continue
        row = existing.get(key)
        if row and row.due == deadline and not (moved and key is None):
            continue
        if row:
            if row.due != deadline:
                row.follow_up = row.followed_on = None
            row.due = deadline
            row.version += 1
            _resolve_rows(Notification.objects.filter(source_type="renewal",source_id=row.pk),
                          "deadline_changed",at=at)
        else:
            previous = s.renewaldecision_set.filter(coverage_id=key).aggregate(last=Max("cycle"))["last"]
            row = RenewalDecision(service=s,coverage_id=key,cycle=(previous or 0)+1,due=deadline)
        row.next_check = today
        row.save()
        process(decisions().get(pk=row.pk),at,today)


@transaction.atomic
def endpoint(d, actor):
    if not can_operate(actor):
        raise PermissionDenied()
    if d["action"] == "terms":
        return view(get(Website,pk=uid(d.get("site"))),actor,d.get("page",1),d.get("focus"))
    storage.lock()
    site = get(Website.objects.select_related("customer"),pk=uid(d.get("site")))
    require_new_business(site.customer)
    intent = uid(d.get("intent"))
    digest = hashlib.sha256(json.dumps(d,sort_keys=True).encode()).hexdigest()
    prior = TermRevision.objects.filter(intent=intent).first()
    if prior:
        if prior.actor_id != actor.pk or prior.fingerprint != digest:
            raise Conflict("This submission has changed. Reload the service.")
        return view(site,actor)
    owner = can_operate(actor)
    reason = words(justified(actor,d),"reason",500,True)
    evidence = words(d,"evidence",1000) if owner else ""
    moved = False
    reviewed = None
    at = timezone.now()
    today = at.astimezone(zone()).date()
    if d.get("service"):
        link = get(Coverage,site=site,service_id=uid(d["service"]),ended=None)
        s = ProviderService.objects.select_for_update().get(pk=link.service_id)
        expect_version(s.version,d.get("version"))
        check(s.state in ("Active","Draft"), "This service has ended.")
        s.version += 1
    else:
        check(d["action"]=="saveTerm")
        s = ProviderService()
    if d["action"] == "saveTerm":
        if not owner:
            raise PermissionDenied()
        if s.pk and s.state == "Active":
            for key in DATES:
                if parse_date(d,key) != getattr(s,key):
                    check(evidence, "Record evidence for corrected provider dates.")
            check(isinstance(d.get("sites"),list) and 1 <= len(d["sites"]) <= 100)
            prior_dates = dict(s.coverage_set.filter(ended=None).values_list("site_id","included_through"))
            for item in d["sites"]:
                check(isinstance(item,dict))
                old = prior_dates.get(uid(item.get("id")))
                if uid(item["id"]) in prior_dates and parse_date(item,"included_through") != old:
                    check(evidence, "Record evidence for corrected coverage.")
        action = "Terms confirmed"
        configure(s,d,site)
    elif d["action"] == "endCoverage":
        if not owner:
            raise PermissionDenied()
        action = words(d,"outcome",48,True)
        check(action in ("Transferred","Discontinued") and evidence,
              "Choose an outcome and record the evidence.")
        check(not link.included_through, "Resolve the customer promise first.")
        if s.coverage_set.filter(ended=None).count() > 1:
            moved = link.pk == s.coverage_set.filter(ended=None).order_by("created","pk").first().pk
            link.ended = at
            link.save()
        else:
            check(not s.renewaldecision_set.exclude(state="Resolved").exists(),
                  "Review the outstanding provider decision first.")
            s.state = action
        s.save()
    else:
        action = words(d,"outcome",48,True)
        row = get(RenewalDecision.objects.select_for_update().exclude(state="Resolved"),
                  service=s,pk=uid(d.get("decision")))
        check(not row.coverage_id or row.coverage_id == link.pk)
        reviewed = dict(id=row.pk,cycle=row.cycle,due=row.due,coverage=row.coverage_id)
        if action == "Rescheduled":
            raise Conflict("Reload and choose Remind me later or Correct dates.")
        if not owner and ((action not in STATES and action != "Remind me later") or
                          (not row.coverage_id and s.coverage_set.filter(ended=None).count()>1)):
            raise PermissionDenied()
        if action in STATES or action == "Remind me later":
            row.followed_on = None
            if action == "Remind me later":
                if not row.coverage_id:
                    for coverage in s.coverage_set.filter(ended=None).select_related("site__customer"):
                        require_new_business(coverage.site.customer)
                check(not any(k in d for k in (*DATES,"included_through")), "Review contractual dates separately.")
                check(words(d,"reason",500,True).strip(), "Explain the follow-up.")
                row.follow_up = parse_date(d,"follow_up")
                check(row.follow_up and row.follow_up > today, "Choose a future follow-up.")
                reviewed["follow_up"] = row.follow_up
            else:
                row.state = STATES[action]
            row.version += 1
            row.next_check = today
            row.save()
            _resolve_rows(Notification.objects.filter(source_type="renewal",source_id=row.pk),
                          "condition_cleared",at=at)
            process(decisions().get(pk=row.pk),at,today)
        elif action in ("Transferred","Discontinued"):
            check(evidence,"Record the outcome evidence.")
            if row.coverage_id:
                # Ending a customer promise is not a provider cancellation.
                link.included_through = None
                link.save()
            else:
                check(not s.renewaldecision_set.filter(coverage__isnull=False).exclude(state="Resolved").exists(),
                      "Resolve remaining customer promises before ending the provider term.")
                check(s.coverage_set.filter(ended=None).count()==1,
                      "Review each shared site before ending the provider service.")
                s.state = action
        elif action in ("Renewed","Corrected"):
            check(evidence,"Record the outcome evidence.")
            if row.coverage_id:
                next_date = parse_date(d,"included_through")
                link.included_through = next_date
                link.save()
            else:
                for k in ("expires","renewal","cancellation"):
                    check(k in d,"Review every provider deadline.")
                    setattr(s,k,parse_date(d,k))
                check(not s.effective or all(not value or value >= s.effective for value in (s.expires,s.renewal)),
                      "Check the effective and provider dates.")
                next_date = provider_deadline(s.cancellation,s.renewal,s.expires)
            check(next_date and next_date != row.due,"Verify the next date.")
            if action == "Renewed":
                check(next_date > max(today,row.due),"Verify a future date for the new term.")
                close(row,at)
                if not row.coverage_id:
                    s.cycle += 1
        else:
            check(False,"Choose a renewal outcome.")
        s.save()
    synchronize(s,at,today,moved)
    snapshot = dict(reviewed=reviewed,service=model_to_dict(s),coverage=list(s.coverage_set.values()),
                    decisions=list(s.renewaldecision_set.filter(state__in=["Upcoming","Ready","Waiting","On hold"]).values()))
    record_history(TermRevision,service=s,actor=actor,action=action,reason=reason,evidence=evidence,
                   intent=intent,fingerprint=digest,version=s.version,
                   snapshot=json.loads(json.dumps(snapshot,default=str)))
    return view(site,actor)
