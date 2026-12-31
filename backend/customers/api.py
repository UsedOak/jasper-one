from foundation.policy import audit_reason
from foundation.ledger import record_history
from uuid import UUID
from django.db import connection, transaction
from django.db.models import Q, OuterRef, Subquery
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view, permission_classes, parser_classes
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import JSONParser
from rest_framework.response import Response

from .models import (Customer, Person, Location, Opportunity, Contact, Activity, Merge,
                     KINDS, RELATIONSHIPS, STAGES)
from .policy import DNE, require_manual_change, require_new_business
from .serializers import RESPONSIBILITIES, DUTIES, Profile, PersonData, ContactData, SiteData, DealData, History

CHILDREN = {"contacts": (Contact, ContactData, "Contact"),
            "locations": (Location, SiteData, "Location"),
            "opportunities": (Opportunity, DealData, "Opportunity")}


from foundation.policy import BusinessAccess, Conflict, owned, expect_version

def checked(form):
    form.is_valid(raise_exception=True)
    return form


def audit(customer, actor, subject, action, changes, reason="", initial=False):
    if not initial:
        customer.version += 1
        customer.save(update_fields=["version", "updated"])
    from core.billing_sync import enqueue
    if subject == customer.pk or action.startswith(("Contact", "Location", "Shared contact", "Merged", "Retired")):
        enqueue(customer, actor, changes)
    record_history(Activity, customer=customer, actor=actor, subject=subject,
                            action=action, version=customer.version,
                            changes=changes, reason=reason)


def delta(before, after):
    # Never copy contact details, addresses, free text or notes into audit metadata.
    result = {}
    for key, value in after.items():
        if key not in ("id", "created", "updated", "version", "number", "shared") and before.get(key) != value:
            result[key] = [before.get(key), value] if key in (
                "status", "stage", "kind", "archived", "billing") else True
    return result


def survivor(customer):
    while hasattr(customer, "retirement"):
        customer = customer.retirement.target
    return customer


def duplicate(form, reason):
    data = form.validated_data
    record = form.instance
    name = data.get("name", getattr(record, "name", ""))
    email = data.get("email", getattr(record, "email", ""))
    if record and name == record.name and email == record.email:
        return
    match = Q(name__iexact=name)
    if email:
        match |= Q(email__iexact=email)
    candidates = Customer.objects.filter(match)
    if record:
        candidates = candidates.exclude(pk=record.pk)
    existing = next((s for candidate in candidates.order_by("serial")
                     if (s := survivor(candidate)) != record), None)
    if existing and not reason:
        raise Conflict({"duplicate": existing.number, "id": str(existing.id),
                        "detail": "Similar customer found. Review it or explain why these are different."})


def directory(request):
    params = request.data if request.method == "POST" else request.query_params
    if not hasattr(params, "get") or not isinstance(params.get("q", ""), str):
        raise ValidationError("Invalid search.")
    q = params.get("q", "").strip()
    if len(q) > 180 or "\x00" in q:
        raise ValidationError("Invalid search.")
    status = request.query_params.get("status", "")
    stage = request.query_params.get("stage", "")
    try:
        page = int(request.query_params.get("page", "1"))
        if not 1 <= page <= 1000000:
            raise ValueError
    except ValueError:
        raise ValidationError("Invalid page.")
    records = Customer.objects.filter(retirement__isnull=True)
    from foundation.catalog import SOURCES
    from django.db.models import Count
    import re
    pipeline=request.query_params.get("view")=="pipeline"
    from django.db.models import Func, Value, CharField, Min
    from django.db.models.functions import Lower, Trim
    normalized=Trim(Func("industry",Value("[[:space:]]+"),Value(" "),Value("g"),function="regexp_replace",output_field=CharField()))
    records=records.annotate(industry_label=normalized,industry_key=Lower(normalized))
    catalog=records if status=="Archived" or q else records.exclude(status="Archived")
    facets={}
    for key in ("industry","acquisition","tag"):
        value=params.get(key,request.query_params.get(key,""))
        if not isinstance(value,str) or len(value)>250 or "\x00" in value:raise ValidationError("Invalid filter")
        value=value.strip()
        if value:
            if key=="tag":
                records=records.filter(tags__iregex=r"(^|, *)"+re.escape(value)+r"(,|$)")
            else:
                facets[key]=value
    def apply(base,skip=""):
        if skip!="industry":
            if request.query_params.get("unclassified")=="1":
                base=base.filter(industry_key="")
            elif "industry" in facets:
                base=base.filter(industry_key=Lower(Value(" ".join(facets["industry"].split()))))
        if skip!="acquisition" and "acquisition" in facets:
            base=base.filter(acquisition__iexact=facets["acquisition"])
        return base
    deal_query=Q()
    if q:
        match = Q()
        for key in ("name", "email", "phone", "legal_name", "tags", "contacts__name",
                    "contacts__email", "contacts__phone", "location__city", "location__address",
                    "location__name","location__postal","location__region","industry","acquisition","source","referrer__name","website","contact__role"):
            match |= Q(**{key + "__icontains": q})
        match |= Q(reference__icontains=q) | Q(contact__provider__icontains=q) | Q(contact__other__icontains=q)
        for duty, label in DUTIES.items():
            if q.casefold() in label.casefold():
                match |= Q(contact__billing=True) if duty=="billing" else Q(contact__duties__contains=[duty])
        if re.fullmatch(r"[0-9 ()+.-]+",q) and re.search("[0-9]",q):
            from django.db.models import Func,F,Value,CharField
            def phones(model):
                return model.objects.annotate(digits=Func(F("phone"),Value("[^0-9]"),Value(""),Value("g"),function="regexp_replace",output_field=CharField())).filter(digits__contains=re.sub("[^0-9]","",q)).values("pk")
            match |= Q(pk__in=phones(Customer))|Q(contacts__pk__in=phones(Person))
        from equipment.models import Label
        match |= Q(pk__in=Label.objects.filter(retired=False,payload__icontains=q).values("customer_id"))
        if not pipeline:
            match |= Q(opportunity__name__icontains=q)|Q(opportunity__stage__icontains=q)|Q(opportunity__next_step__icontains=q)
        code = q.strip().upper()
        if re.fullmatch(r"(?:[A-Z0-9]{2,8}-)?[0-9]{1,18}", code):
            match |= Q(reference__iexact=code) | Q(
                serial=int(code.rsplit("-", 1)[-1])
            )
        retired = Customer.objects.filter(match, retirement__isnull=False).distinct()
        # Walk merge chains in batches, one query per generation instead of per match.
        pending=set(retired.values_list("pk",flat=True))
        survivors=set()
        visited=set()
        while pending:
            visited.update(pending)
            edges=dict(Merge.objects.filter(source_id__in=pending).values_list("source_id","target_id"))
            survivors.update(pending-edges.keys())
            pending=set(edges.values())-visited
        matched=Customer.objects.filter(match|Q(pk__in=survivors)).values("pk")
        if pipeline:
            deal_query=Q(customer_id__in=matched)|Q(name__icontains=q)|Q(stage__icontains=q)|Q(next_step__icontains=q)
        else:
            records=records.filter(pk__in=matched)
    unfiltered=records
    records=apply(records)
    def eligible(relationship="",phase="",skip=""):
        base=apply(unfiltered,skip) if skip else records
        if relationship: base=base.filter(status=relationship)
        elif not q: base=base.exclude(status="Archived")
        if pipeline:
            items=Opportunity.objects.filter(deal_query,customer__in=base,archived=False)
            return items.filter(stage=phase) if phase else items
        if phase:
            base=base.filter(opportunity__stage=phase,opportunity__archived=False)
        return base
    def counts(rows,field,options):
        groups=dict(rows.order_by().values_list(field).annotate(n=Count("pk",distinct=True)))
        return {o:groups.get(o,0) for o in options}
    # Removing one facet retains every other filter. Archived is available explicitly.
    all_status=eligible("",stage)
    all_stage=eligible(status,"")
    if pipeline:
        by_status=Opportunity.objects.filter(deal_query,customer__in=records,archived=False)
        if stage: by_status=by_status.filter(stage=stage)
        relation=counts(by_status,"customer__status",RELATIONSHIPS)
        phases=counts(all_stage,"stage",STAGES)
    else:
        by_status=records.filter(opportunity__stage=stage,opportunity__archived=False) if stage else records
        relation=counts(by_status,"status",RELATIONSHIPS)
        phases=dict.fromkeys(STAGES,0)
        phases.update(dict(Opportunity.objects.filter(customer__in=all_stage,archived=False).values_list("stage").annotate(n=Count("customer_id",distinct=True))))
    relation[""]=all_status.distinct().count()
    phases[""]=all_stage.distinct().count()
    source_rows=eligible(status,stage,"acquisition")
    sources=counts(source_rows,"customer__acquisition" if pipeline else "acquisition",SOURCES)
    sources[""]=source_rows.distinct().count()
    industries=eligible(status,stage,"industry")
    if pipeline:
        industries=industries.annotate(industry_key=Lower(Trim(Func("customer__industry",Value("[[:space:]]+"),Value(" "),Value("g"),function="regexp_replace",output_field=CharField()))))
    amounts=dict(industries.order_by().values_list("industry_key").annotate(n=Count("pk",distinct=True)))
    labels=catalog.exclude(industry_key="").values_list("industry_key").annotate(label=Min("industry_label")).order_by("industry_key")
    classes=[dict(label=label,count=amounts.get(key,0)) for key,label in labels]
    extra=dict(sourceCounts=sources, industries=classes, industryTotal=sum(amounts.values()), unclassified=amounts.get("",0), acquisitions=SOURCES,relationships=relation,phases=phases)
    if pipeline:
        deals=eligible(status,stage).select_related("customer")
    else:
        records=eligible(status,stage)
    records = records.distinct().order_by("name", "serial")
    from files.models import Link
    portraits = Link.objects.filter(customer=OuterRef("pk"), portrait=True)
    records = records.annotate(photo=Subquery(portraits.values("node_id")[:1]),
                               edition=Subquery(portraits.values("node__current")[:1]))
    offset = (page-1)*24
    if request.query_params.get("view") == "pipeline":
        deals = deals.order_by("follow_up", "customer__name", "id")
        return Response({**extra,"count": deals.count(), "page": page, "items": [],
                         "pipeline": [{"id": o.id, "customer": o.customer_id,
                                       "client": o.customer.name, "number": o.customer.number,
                                       "status": o.customer.status, "name": o.name,
                                       "stage": o.stage, "value": str(o.value) if o.value is not None else None, "next_step": o.next_step,
                                       "follow_up": o.follow_up}
                                      for o in deals[offset:offset+24]],
                         "statuses": RELATIONSHIPS, "stages": STAGES, "kinds": KINDS})
    return Response({**extra,"count": records.count(), "page": page,
                     "items": [{"id": c.id, "name": c.name, "number": c.number,
                                "kind": c.kind, "status": c.status, "email": c.email,
                                "phone": c.phone, "industry": c.industry, "legal_name": c.legal_name,
                                "photo": f"/api/files/{c.photo}/{c.edition}/thumb?customer={c.id}" if c.photo else None}
                               for c in records[offset:offset+24]],
                     "statuses": RELATIONSHIPS, "stages": STAGES, "kinds": KINDS})


def detail(customer, compact=False):
    customer = survivor(customer)
    from foundation.catalog import SOURCES
    data = dict(Profile(customer).data,acquisitions=SOURCES)
    if customer.referrer_id:
        ref=customer.referrer
        data["referredBy"]=dict(id=ref.id,name=ref.name,number=ref.number,kind=ref.kind,status=ref.status,email=ref.email,phone=ref.phone,legal_name=ref.legal_name)
    portrait = customer.link_set.filter(portrait=True).select_related("node").first()
    if portrait:
        data["photo"] = f"/api/files/{portrait.node_id}/{portrait.node.current}/thumb?customer={customer.id}"
    data["merges"] = []
    family = {customer.pk}
    frontier = family
    while frontier:
        edges = list(Merge.objects.filter(target_id__in=frontier).select_related("source", "target", "actor"))
        frontier = {edge.source_id for edge in edges} - family
        family.update(frontier)
        for edge in edges:
            data["merges"].append({"source": edge.source.number, "target": edge.target.number,
                                   "created": edge.created, "actor": edge.actor.username,
                                   "reason": edge.reason, "snapshot": edge.snapshot})
    data.update(statuses=RELATIONSHIPS, stages=STAGES, kinds=KINDS,responsibilityGroups=RESPONSIBILITIES)
    for key, (model, serializer, _) in CHILDREN.items():
        rows = model.objects.filter(customer=customer).order_by("archived", "created")
        if model is Contact:
            from django.db.models import Exists
            peers = Contact.objects.filter(person_id=OuterRef("person_id"),customer__retirement__isnull=True).exclude(customer=customer)
            rows = rows.annotate(is_shared=Exists(peers)).select_related("person").prefetch_related("locations")
        if model is Location:
            from django.db.models import Count
            rows=rows.annotate(fileCount=Count("linklocation",filter=Q(linklocation__link__customer=customer,
                linklocation__link__node__state="active")))
        data[key] = serializer(rows, many=True).data
    if compact:
        return Response(dict(data,activity=[]))
    data["activity"] = History(Activity.objects.filter(customer_id__in=family).select_related("actor", "customer")
                               .order_by("-created", "-version"), many=True).data
    # Project only current links, including links made before dev.3. The protected
    # inbox keeps superseded decisions and all correspondence content.
    from core.models import InboxChange
    from django.db.models import F
    from django.utils.dateparse import parse_datetime
    links = InboxChange.objects.filter(
        item__customer=customer, item__kind="Mail", item__status__in=["Linked", "Routed"],
        version=F("item__version"),
    ).values("id", "created", "item_id", "actor__username", "version", "action")
    for link in links:
        data["activity"].append({
            "id": str(link["id"]), "created": link["created"].isoformat(),
            "actor": link["actor__username"], "origin": customer.number,
            "subject": str(link["item_id"]), "version": link["version"],
            "action": "Email link transferred" if link["action"] == "customer_merged" else "Email linked",
            "changes": {}, "reason": "", "correspondence": True,
        })
    data["activity"].sort(key=lambda event: parse_datetime(event["created"]), reverse=True)
    return Response(data)


def contact_change(customer, record, data, request, reason):
    attributes = data.pop("person", None)
    link = data.pop("link", None)
    locations = None
    if "locations" in data:
        keys = data.pop("locations")
        if not isinstance(keys,list) or not all(isinstance(k,str) for k in keys):
            raise ValidationError("Choose locations from this customer.")
        prior = set(record.locations.values_list("pk",flat=True)) if record else set()
        locations = [l for l in Location.objects.select_for_update().filter(customer=customer)
                     if str(l.pk) in keys and (not l.archived or l.pk in prior)]
        if len(locations)!=len(keys):
            raise ValidationError("Choose distinct current locations for this customer.")
    form = checked(ContactData(record, data=data, partial=bool(record)))
    if link is not None:
        if record or attributes is not None:
            raise ValidationError("Choose a single existing contact to link.")
        try:
            identity = UUID(str(link))
        except ValueError:
            raise ValidationError("Invalid contact link.")
        person = get_object_or_404(Person, pk=identity)
        if Contact.objects.filter(customer=customer, person=person).exists():
            raise Conflict("This contact is already linked. Check archived contacts.")
    elif attributes is not None:
        person = record.person if record else None
        person_form = checked(PersonData(person, data=attributes, partial=bool(record)))
        old = PersonData(person).data if person else {}
        if record and person.customers.filter(retirement__isnull=True).count() > 1 and any(
                getattr(person, k) != v for k, v in person_form.validated_data.items()):
            if request.data.get("confirm_shared") is not True:
                raise Conflict("Confirm this shared contact edit for all linked customers.")
        person = person_form.save()
        changed = delta(old, PersonData(person).data)
        if record and changed:
            for peer in person.contact_set.filter(customer__retirement__isnull=True).exclude(customer=customer).select_related("customer"):
                audit(peer.customer, request.user, peer.id, "Shared contact updated", changed, reason)
    elif record:
        person = record.person
    else:
        raise ValidationError("A contact name or existing link is required.")
    saved = form.save(customer=customer, person=person)
    if locations is not None:
        saved.locations.set(locations)
    return saved


@api_view(["POST"])
@permission_classes([BusinessAccess])
@parser_classes([JSONParser])
def search(request):
    return directory(request)


@api_view(["GET"])
@permission_classes([BusinessAccess])
def people(request):
    q = request.query_params.get("q", "").strip()
    if not 1 <= len(q) <= 160 or "\x00" in q:
        return Response([])
    matches = Person.objects.filter(Q(name__icontains=q) | Q(email__icontains=q))
    return Response(PersonData(matches.order_by("name", "id")[:20], many=True).data)


@api_view(["GET", "POST", "PATCH"])
@permission_classes([BusinessAccess])
@parser_classes([JSONParser])
@transaction.atomic
def customers(request, customer_id=None, group=None, child_id=None):
    if request.method == "GET":
        if group:
            return Response(status=405)
        if not customer_id:
            return directory(request)
        return detail(get_object_or_404(Customer, pk=customer_id),request.GET.get("compact")=="1")
    if (group and group not in CHILDREN) or (request.method == "PATCH") != bool(
            child_id if group else customer_id):
        return Response(status=405)
    payload = request.data
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), dict):
        raise ValidationError("Invalid change.")
    data = payload["data"].copy()
    reason = payload.get("reason", "")
    if not isinstance(reason, str) or len(reason) > 500 or "\x00" in reason:
        raise ValidationError("Invalid reason.")
    reason = reason.strip()
    if payload.get("confirm_duplicate") is True:
        reason = audit_reason(request.user, reason)
    # Single-operator writes: serialize duplicate checks and shared-person fan-out.
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(7102, 1)")
    if not customer_id:
        form = checked(Profile(data=data))
        if form.validated_data["status"] == DNE:
            reason = audit_reason(request.user, reason)
        require_manual_change(None, form.validated_data["status"], reason)
        duplicate(form, reason if form.validated_data["status"] != DNE or payload.get("confirm_duplicate") is True else "")
        customer = form.save()
        audit(customer, request.user, customer.id, "Customer created",
              delta({}, Profile(customer).data), reason, initial=True)
        return Response(Profile(customer).data, status=201)
    customer = get_object_or_404(Customer.objects.select_for_update(), pk=customer_id)
    if hasattr(customer, "retirement"):
        raise Conflict("This identifier is retired. Reload to open the surviving customer.")
    expect_version(customer.version, payload.get("version"), "This workspace changed. Reload before saving.")
    if not group:
        before = Profile(customer).data
        form = checked(Profile(customer, data=data, partial=True))
        proposed = form.validated_data.get("status", customer.status)
        if proposed != customer.status and DNE in (customer.status, proposed):
            reason = audit_reason(request.user, reason)
        if proposed == "Archived" and proposed != customer.status:
            from projects.terms import require_disposition
            require_disposition(customer.sites.all())
        require_manual_change(customer.status, proposed, reason)
        restricted_change = proposed != customer.status and DNE in (customer.status, proposed)
        duplicate(form, reason if not restricted_change or payload.get("confirm_duplicate") is True else "")
        form.save()
        changes = delta(before, Profile(customer).data)
        label = "Relationship changed" if "status" in changes else "Customer updated"
        subject = customer.id
        if restricted_change:
            from notifications.center import restrict_customer

            restrict_customer(customer, actor=request.user)
    else:
        model, serializer, label = CHILDREN[group]
        if model is Opportunity and not child_id:
            require_new_business(customer)
        record = owned(model, customer, child_id) if child_id else None
        before = serializer(record).data if record else {}
        if model is Contact:
            record = contact_change(customer, record, data, request, reason)
        else:
            record = checked(serializer(record, data=data, partial=bool(record))).save(customer=customer)
        changes = delta(before, serializer(record).data)
        subject = record.id
        if not child_id:
            label += " added"
        elif "archived" in changes:
            label += " archived" if record.archived else " restored"
        else:
            label += " updated"
    if changes:
        audit(customer, request.user, subject, label, changes, reason)
    return detail(customer)
