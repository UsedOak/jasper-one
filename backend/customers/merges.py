"""Operator-directed mergers. Both steps share the customer write lock."""
from foundation.policy import audit_reason
import re

from django.core import signing
from django.db import connection, transaction
from django.shortcuts import get_object_or_404
from foundation.policy import DNE, can_use_vault, mergeable
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import JSONParser
from rest_framework.response import Response

from .api import BusinessAccess, Conflict, audit, checked, delta, detail
from .models import Contact, Customer, Location, Merge, Opportunity
from .serializers import Profile

SALT = "customers.merge.v1"
LINK_FIELDS = ("role", "duties", "other", "provider", "affiliation", "billing", "notes", "archived")


def links(customer):
    return {r.person_id: r for r in customer.contact_set.select_related("person").prefetch_related("locations")}


def link_values(row):
    places=sorted(row.locations.all(),key=lambda l:str(l.pk))
    return dict(locations=[str(l.pk) for l in places],locationNames=[l.name for l in places],
                **{field:getattr(row,field) for field in LINK_FIELDS})


def plan(target, source):
    keep, retire = dict(Profile(target).data), dict(Profile(source).data)
    fields = {}
    changed = {}
    # Treat a referral as one group. Never combine a source with someone else's referrer.
    for values in (keep,retire):
        if values["referrer"]:
            values["referrer"]=str(values["referrer"])
    source_keys=("source","acquisition","referrer")
    def acquisition(row):
        return {k:row[k] for k in source_keys}
    left,right=acquisition(keep),acquisition(retire)
    if left!=right:
        if not left["source"] and left["acquisition"]=="Unrecorded" and right["referrer"]!=str(target.pk):
            changed.update(right)
        elif right["source"] or right["acquisition"]!="Unrecorded":
            def summary(row):
                name=Customer.objects.get(pk=row["referrer"]).name if row["referrer"] else ""
                return " · ".join(filter(None,[row["acquisition"],row["source"],name]))
            fields["acquisition"]={"name":"Acquisition and referral","keep":summary(left),"retire":summary(right)}
    for key, field in Profile().fields.items():
        if key in source_keys: continue
        if field.read_only or keep[key] == retire[key]:
            continue
        if key == "status" and DNE in (keep[key], retire[key]):
            changed[key] = DNE
        elif not keep[key] or not retire[key]:
            changed[key] = keep[key] or retire[key]
        else:
            fields[key] = {"keep": keep[key], "retire": retire[key]}
    existing, incoming = links(target), links(source)
    overlap = {}
    for person in existing.keys() & incoming.keys():
        old, new = existing[person], incoming[person]
        key = "contact-" + str(person)
        overlap[key] = {"name": old.person.name, "keep": link_values(old), "retire": link_values(new),
                        "ids": [str(old.pk), str(new.pk)]}
        if link_values(old) != link_values(new):
            fields[key] = overlap[key]
    from credentials.models import Entry
    from equipment.models import Asset, Label
    move = {"correspondence":[str(pk) for pk in source.inboxitem_set.values_list("pk", flat=True)],
            "credentials":[str(pk) for pk in Entry.objects.filter(customer=source).values_list("pk", flat=True)],
            "service":[str(pk) for pk in source.record_set.values_list("pk",flat=True)],
            "projects":[str(pk) for pk in source.project_set.values_list("pk",flat=True)],
            "equipment": [str(a) for a in Asset.objects.filter(customer=source).values_list("pk", flat=True)],
            "labels": [str(a) for a in Label.objects.filter(customer=source).values_list("pk", flat=True)],
            "files": [str(x) for x in source.link_set.values_list("node_id", flat=True)],
            "contacts": [str(row.pk) for p, row in incoming.items() if p not in existing],
            "locations": [str(x) for x in source.location_set.values_list("pk", flat=True)],
            "opportunities": [str(x) for x in source.opportunity_set.values_list("pk", flat=True)]}
    from projects.maintenance import designated
    from .knowledge import Guidance, family
    inherited=Guidance.objects.filter(customer_id__in=family(source)).values("note").distinct().count()
    review=[s.domain for s in designated(source.sites.all()) if s.contract]
    return {"keep": keep, "retire": retire, "conflicts": fields, "automatic": changed,"reviewContracts":review,"inheritedGuidance":inherited,
            "overlap": overlap, "move": move, "restricted": DNE in (source.status, target.status)}


@api_view(["POST"])
@permission_classes([BusinessAccess])
@parser_classes([JSONParser])
@transaction.atomic
def merge(request, customer_id):
    data = request.data
    if not isinstance(data, dict):
        raise ValidationError("Invalid merge request.")
    reference = str(data.get("source", "")).strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{2,8}-[0-9]{1,18}", reference):
        raise ValidationError("Select a duplicate customer.")
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(7102, 1)")
    active = Customer.objects.select_for_update()
    target = get_object_or_404(active, pk=customer_id)
    source = get_object_or_404(active, reference__iexact=reference)
    mergeable(source,target,data.get("version"))
    binding = [request.user.pk, str(target.pk), target.version, str(source.pk), source.version]
    from projects.models import Project, Website
    from projects.terms import require_disposition
    require_disposition(source.sites.all())
    binding.append([[str(pk),version] for pk,version in Website.objects.filter(
        customer__in=[target,source]).order_by("pk").values_list("pk","version")])
    binding.append([[str(pk),version] for pk,version in Project.objects.filter(customer__in=[target,source]).order_by("pk").values_list("pk","version")])
    from service.models import Record
    binding.append([[str(pk), v] for pk, v in Record.objects.filter(customer__in=[target,source]).order_by("pk").values_list("pk","version")])
    binding.append([[str(pk), v] for pk, v in source.inboxitem_set.order_by("pk").values_list("pk","version")])
    from credentials.models import Entry
    credentials = list(Entry.objects.select_for_update().filter(customer=source).order_by("pk"))
    if credentials and not can_use_vault(request.user):
        raise PermissionDenied("Ask the Administrator to review this customer merge.")
    binding.append([[str(entry.pk), entry.version] for entry in credentials])
    from files.records import merge_scope
    merge_scope(source,target)
    from files.models import Link
    from hashlib import sha256
    files=Link.objects.filter(customer__in=[target,source]).order_by("identity","tags__location_id")
    fingerprint=sha256()
    for row in files.values_list("identity","customer_id","node__generation","tags__location_id").iterator():
        fingerprint.update(str(row).encode())
    binding.append(fingerprint.hexdigest())
    preview = plan(target, source)
    if data.get("action") == "preview":
        return Response({**preview, "token": signing.dumps(binding, salt=SALT)})
    if data.get("action") != "confirm" or data.get("confirmed") is not True:
        raise ValidationError("Explicit confirmation is required.")
    try:
        original = signing.loads(str(data.get("token", "")), salt=SALT, max_age=900)
    except signing.BadSignature:
        original = None
    if original != binding:
        raise Conflict("The preview is stale or invalid. Preview the merge again.")
    reason = audit_reason(request.user, data.get("reason"))
    if not isinstance(reason, str) or not reason.strip() or len(reason) > 500 or "\x00" in reason:
        raise ValidationError("A reason of up to 500 characters is required.")
    reason = reason.strip()
    choices = data.get("choices")
    conflicts = preview["conflicts"]
    if (not isinstance(choices, dict) or choices.keys() != conflicts.keys()
            or any(v not in ("keep", "retire") for v in choices.values())):
        raise ValidationError("Resolve every conflict using a listed option.")
    updates = dict(preview["automatic"])
    for key, side in choices.items():
        if key=="acquisition":
            updates.update({k:preview[side][k] for k in ("acquisition","source","referrer")})
        elif key not in preview["overlap"]:
            updates[key] = conflicts[key][side]
    checked(Profile(target, data=updates, partial=True)).save()
    for key, shared in preview["overlap"].items():
        if choices.get(key) == "retire":
            kept = Contact.objects.get(pk=shared["ids"][0], customer=target)
            selected = shared["retire"].copy()
            selected.pop("locationNames")
            kept.locations.set(selected.pop("locations"))
            Contact.objects.filter(pk=kept.pk).update(**selected)
        # The retired relationship retains its scope in the immutable merge snapshot.
        Contact.objects.get(pk=shared["ids"][1], customer=source).locations.clear()
    for model, group in [(Contact, "contacts"), (Location, "locations"), (Opportunity, "opportunities")]:
        model.objects.filter(customer=source, pk__in=preview["move"][group]).update(customer=target)
    from files.records import transfer
    transfer(source, target, request.user)
    from equipment.api import transfer as transfer_equipment
    transfer_equipment(source, target, request.user)
    from projects.api import transfer as transfer_projects
    transfer_projects(source,target,request.user)
    from service.operations import transfer as transfer_service
    transfer_service(source, target, request.user, reason)
    from core.inbox import transfer as transfer_inbox
    transfer_inbox(source, target, request.user, reason)
    from credentials.api import transfer as transfer_credentials
    transfer_credentials(credentials, target, request.user)
    Merge.objects.create(source=source, target=target, actor=request.user, reason=reason,
                         snapshot={**preview, "choices": choices})
    audit(source, request.user, target.pk, "Retired into " + target.number, {}, reason)
    audit(target, request.user, source.pk, "Merged " + source.number,
          delta(preview["keep"], Profile(target).data), reason)
    return detail(target)
