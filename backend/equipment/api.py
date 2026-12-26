from foundation.policy import justified
from foundation.ledger import record_history
import re
from uuid import UUID
from configuration import calendar as business_calendar

from customers.api import Conflict, BusinessAccess, audit, checked
from customers.models import Customer, Location
from foundation.policy import require_transfer_confirmation
from django.db import transaction
from django.db.models import F, Q
from django.shortcuts import get_object_or_404 as get
from django.utils import timezone
from files.models import Revision
from files.storage import lock
from rest_framework import serializers as s
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import JSONParser
from rest_framework.response import Response

from .models import Asset, Attachment, Backup, Event, Label, Warranty


def uid(value):
    try:
        return UUID(str(value))
    except ValueError:
        raise ValidationError("Choose a valid record.")


def words(d, key, limit=500, required=False):
    v = d.get(key, "")
    if (
        not isinstance(v, str)
        or len(v) > limit
        or "\0" in v
        or (required and not v.strip())
    ):
        raise ValidationError(f"Check {key} (maximum {limit} characters).")
    return v.strip()


from foundation.policy import active_asset as editable, require_new_business as writable, expect_version, owned

def current(a, d):
    expect_version(a.version, d.get("version"),"Equipment changed. Reload before continuing.")


class Profile(s.ModelSerializer):
    class Meta:
        model = Asset
        fields = (
            "name",
            "manufacturer",
            "model",
            "serial",
            "mac",
            "specifications","placement","notes","category","inventory",
            "firmware",
            "installed",
            "purchased",
        )

    def validate_inventory(self, rows):
        from foundation.catalog import COMPONENTS,LIMITS
        if not isinstance(rows,list) or len(rows)>128:
            raise ValidationError("Use up to 128 components.")
        for r in rows:
            if not isinstance(r,dict) or not isinstance(r.get("kind"),str) or r["kind"] not in COMPONENTS:
                raise ValidationError("Choose a component.")
            if len(set(r)&{"moduleGB","moduleTB","capacityGB","capacityTB"})>1:
                raise ValidationError("Use one capacity per component.")
            for key,value in r.items():
                if key=="kind": continue
                if key not in COMPONENTS[r["kind"]]:
                    raise ValidationError("Unexpected component detail.")
                if r["kind"]=="Storage" and key in ("capacityGB","capacityTB") and isinstance(value,str):
                    from decimal import Decimal
                    if not re.fullmatch(r"[0-9]{1,9}(?:[.][0-9]{1,6})?",value) or not 0<Decimal(value)<=LIMITS[key]:
                        raise ValidationError("Enter a positive storage capacity with up to six decimal places.")
                    continue
                if key in LIMITS:
                    if type(value) is not int or not 1<=value<=LIMITS[key]:
                        raise ValidationError("Enter a positive whole number within the indicated range.")
                elif not isinstance(value,str) or not value.strip() or len(value)>120 or "\x00" in value:
                    raise ValidationError("Check the component text.")
            if len(r)==1: raise ValidationError("Add a component detail or remove the empty component.")
        return rows

    def validate(self,attrs):
        from foundation.catalog import TYPES
        existing=getattr(self.instance,"inventory",[])
        kind=attrs.get("category",getattr(self.instance,"category",TYPES[0]))
        if kind==TYPES[0] and attrs.get("inventory",existing)!=existing:
            raise ValidationError("Switch to a computer type to edit the retained inventory.")
        return attrs

    def validate_mac(self, value):
        if not value:
            return ""
        if not re.fullmatch(
            r"(?:[a-fA-F0-9]{12}|[a-fA-F0-9]{2}([:-])(?:[a-fA-F0-9]{2}\1){4}[a-fA-F0-9]{2})",
            value,
        ):
            raise ValidationError("Enter six hexadecimal pairs.")
        return ":".join(
            re.findall("..", value.replace("-", "").replace(":", "").upper())
        )


class Coverage(s.ModelSerializer):
    class Meta:
        model = Warranty
        fields = ("kind", "source", "start", "expires", "terms", "warning")

    def validate(self, d):
        if d.get("start") and d.get("expires") and d["start"] > d["expires"]:
            raise ValidationError("Expiration precedes coverage.")
        return d


def period(w, today):
    days = (w.expires - today).days if w.expires else None
    if w.start and today < w.start:
        return "Upcoming", None
    if days is None:
        return "Unknown", None
    if days < 0:
        return "Expired", 0
    if days <= (w.warning if w.warning is not None else 30):
        return "Expiring", days
    return "Active", days


def customer_info(c):
    return dict(
        id=c.pk,
        name=c.name,
        number=c.number,
        status=c.status,
        kind=c.kind,
        legal_name=c.legal_name,
        email=c.email,
        phone=c.phone,
    )


def file_info(r):
    url = f"/api/files/{r.node_id}/{r.number}/"
    return dict(
        id=str(r.node_id),
        name=r.node.name,
        number=r.number,
        kind=r.blob.kind,
        download=url + "download",
        photo=url + "thumb" if r.blob.kind in ("PNG", "JPEG", "WEBP", "GIF") else "",
    )


def history(rows):
    return [
        dict(
            action=e.action,
            at=e.created,
            actor=e.actor.username,
            reason=e.reason,
            customer=e.customer.name,
            location=e.location.name if e.location else "",
            equipment=e.asset.code if e.asset else "",
            changes=e.changes,
        )
        for e in rows.select_related("actor", "customer", "asset", "location").order_by(
            "-created"
        )
    ]


def describe(a, full=False):
    today = business_calendar.today()
    cover = []
    for w in a.warranty_set_cached:
        state, days = period(w, today)
        cover.append(
            dict(Coverage(w).data, status=state, days=days, document=w.document_id)
        )
    docs = [
        dict(file_info(x.revision), id=x.id, portrait=x.photo)
        for x in a.documents_cached
    ]
    result = dict(
        Profile(a).data,
        id=a.id,
        code=a.code,
        version=a.version,
        retired=a.retired,
        customer=customer_info(a.customer),
        location=a.location_id,
        site=a.location.name if a.location else "",
        coverage=cover,
        photo=next((x["photo"] for x in docs if x["portrait"]), ""),
    )
    if full:
        result.update(
            documents=docs,
            events=history(Event.objects.filter(asset=a)),
            labels=list(
                Label.objects.filter(asset=a).values("purpose", "retired", "id")
            ),
            revisions=Backup.objects.filter(asset=a).count(),
        )
    return result


def assets():
    from django.db.models import Prefetch

    return Asset.objects.select_related("customer", "location").prefetch_related(
        Prefetch("warranty_links", to_attr="warranty_set_cached"),
        Prefetch(
            "document_links",
            queryset=Attachment.objects.select_related(
                "revision__node", "revision__blob"
            ).order_by("-created"),
            to_attr="documents_cached",
        ),
    )


def record(actor, a, action, reason="", **changes):
    a.version += 1
    a.save(update_fields=["version"])
    record_history(Event,
        asset=a,
        customer=a.customer,
        location=a.location,
        actor=actor,
        action=action,
        reason=reason,
        changes=changes,
    )
    audit(a.customer, actor, a.id, action, {}, reason)


def transfer(source, target, actor):
    for a in Asset.objects.filter(customer=source):
        a.customer = target
        a.version += 1
        a.save(update_fields=["customer", "version"])
        record_history(Event,
            asset=a,
            customer=target,
            actor=actor,
            location=a.location,
            action="Customer merged",
            changes={"from": source.number},
        )
    for label in Label.objects.filter(customer=source):
        label.customer = target
        label.version += 1
        label.save()
        record_history(Event,
            label=label,
            actor=actor,
            customer=target,
            action="Label merged",
            changes={"from": source.number},
        )


def qr(actor, d, action):
    payload = d.get("payload")
    if (
        not isinstance(payload, str)
        or not payload.strip()
        or len(payload) > 512
        or "\0" in payload
    ):
        raise ValidationError("Enter a nonempty QR value up to 512 characters.")
    label = Label.objects.filter(payload=payload).first()
    if action == "lookup":
        if not label:
            return Response({"version": 0})
        a = label.asset
        return Response(
            dict(
                label=label.pk,
                version=label.version,
                purpose=label.purpose,
                retired=label.retired,
                target=a.name + " · " + a.code
                if a
                else label.customer.name + " · " + label.customer.number,
                url="/equipment/" + str(a.pk)
                if a
                else "/customers/" + str(label.customer_id),
                status=(a.customer if a else label.customer).status,
                history=history(Event.objects.filter(label=label)),
            )
        )
    if (
        d.get("version") != (label.version if label else 0)
        or d.get("confirmed") is not True
    ):
        raise Conflict("Check this code and confirm its current assignment.")
    reason = words(justified(actor, d) if label else d, "reason", required=bool(label))
    if label:
        old = label.asset.customer if label.asset else label.customer
        writable(old)
        if label.retired and action == "retireCode":
            raise Conflict("Code already retired.")
        if d.get("label") != str(label.pk):
            raise Conflict("Check this assignment again.")
        label.version += 1
        record_history(Event,
            label=label,
            actor=actor,
            customer=old,
            asset=label.asset,
            action="QR retired" if action == "retireCode" else "QR released",
            reason=reason,
        )
        audit(
            old,
            actor,
            label.pk,
            "QR retired" if action == "retireCode" else "QR released",
            {},
            reason,
        )
    elif action == "retireCode":
        raise Conflict("No current assignment.")
    else:
        label = Label(payload=payload)
    if action == "retireCode":
        label.retired = True
        label.save()
        return Response({"saved": True})
    if bool(d.get("asset")) == bool(d.get("customer")):
        raise ValidationError("Choose one target.")
    a = get(Asset, pk=uid(d["asset"])) if d.get("asset") else None
    if a:
        editable(a)
    c = a.customer if a else get(Customer, pk=uid(d["customer"]))
    writable(c)
    if (
        label.version > 1
        and not label.retired
        and (label.asset == a if a else label.customer == c)
    ):
        raise Conflict("Already assigned here.")
    label.customer = None if a else c
    label.asset, label.retired, label.purpose = a, False, words(d, "purpose", 100, True)
    label.save()
    record_history(Event,
        label=label,
        actor=actor,
        customer=c,
        asset=a,
        action="QR assigned",
        reason=reason,
        changes={"purpose": label.purpose},
    )
    audit(c, actor, label.pk, "QR assigned", {}, reason)
    return Response({"saved": True})


@api_view(["POST"])
@permission_classes([BusinessAccess])
@parser_classes([JSONParser])
@transaction.atomic
def equipment(request):
    d, actor = request.data, request.user
    if not isinstance(d, dict):
        raise ValidationError("Expected an object.")
    action = words(d, "action", 32, True)
    if action == "list":
        rows = assets().order_by("name", "number")
        if d.get("customer"):
            rows = rows.filter(customer_id=uid(d["customer"]))
        exists = rows.exists()
        if not d.get("customer") and not d.get("all"):
            rows = rows.exclude(customer__status="Archived")
        if not d.get("all"):
            rows = rows.filter(retired=None)
        q = words(d, "q", 180)
        if q:
            match = (
                Q(name__icontains=q)
                | Q(customer__name__icontains=q)
                | Q(serial__icontains=q)
                | Q(manufacturer__icontains=q)
                | Q(model__icontains=q)
                | Q(mac__icontains=q)
                | Q(location__name__icontains=q) | Q(location__address__icontains=q) | Q(location__city__icontains=q) | Q(location__postal__icontains=q)
                | Q(placement__icontains=q) | Q(firmware__icontains=q) | Q(category__icontains=q)
                | Q(inventory__icontains=q) | Q(reference__icontains=q)
                | Q(pk__in=Label.objects.filter(retired=False,payload__icontains=q).values("asset_id"))
            )
            upper = q.strip().upper()
            if re.fullmatch(r"(?:[A-Z0-9]{2,8}-)?[0-9]{1,18}", upper):
                match |= Q(reference__iexact=upper) | Q(
                    number=int(upper.rsplit("-", 1)[-1])
                )
            compact=re.sub("[:. -]","",q)
            if re.fullmatch("[a-fA-F0-9]{12}",compact): match |= Q(mac__iexact=":".join(re.findall("..",compact)))
            rows = rows.filter(match)
        from django.db.models.expressions import RawSQL
        today=business_calendar.today()
        coverage=Warranty.objects.exclude(start__gt=today)
        sets={
            "Expiring":coverage.filter(expires__gte=today,expires__lte=RawSQL("(%s::date + coalesce(warning,30))",[today])),
            "Expired":coverage.filter(expires__lt=today)
        }
        groups={k:rows.filter(pk__in=v.values("asset_id")) for k,v in sets.items()}
        coverageCounts={k:v.count() for k,v in groups.items()}
        coverageCounts[""]=rows.count()
        selected=words(d,"coverage",16)
        if selected and selected not in groups: raise ValidationError("Invalid coverage filter.")
        rows=groups.get(selected,rows)
        page = d.get("page", 1)
        if type(page) != int or not 1 <= page <= 1000000:
            raise ValidationError("Invalid page.")
        return Response(
            dict(
                exists=exists, count=coverageCounts[selected],coverageCounts=coverageCounts,
                items=[describe(a) for a in rows[(page - 1) * 24 : page * 24]],
            )
        )
    if action == "detail":
        return Response(describe(get(assets(), pk=uid(d.get("id"))), True))
    if action == "options":
        c = get(Customer, pk=uid(d.get("customer")))
        docs = Revision.objects.filter(
            node__link__customer=c, node__state="active", number=F("node__current")
        ).select_related("node", "blob")
        return Response(
            dict(
                locations=list(
                    c.location_set.filter(archived=False).values(
                        "id", "name", "address"
                    )
                ),
                files=[file_info(r) for r in docs],
            )
        )
    lock()
    if action in ("lookup", "assign", "retireCode"):
        return qr(actor, d, action)
    a = None
    if action != "create":
        a = get(Asset, pk=uid(d.get("id")))
        current(a, d)
        editable(a)
    reason = words(justified(actor, d) if action == "retire" else d, "reason", required=action in ("retire", "note"))
    if action in ("create", "edit"):
        c = get(Customer, pk=uid(d.get("customer")))
        writable(c)
        site = (
            owned(Location, c, uid(d["location"]))
            if d.get("location")
            else None
        )
        if site and site.archived and (not a or site != a.location):
            raise ValidationError("Choose an active location.")
        changes = {}
        if a and (a.customer != c or a.location != site):
            reason = words(justified(actor, d), "reason", required=True)
            changes = {"previous": a.customer.number}
            if a.customer != c:
                require_transfer_confirmation(a.customer,c,d.get("confirmed"))
                audit(a.customer, actor, a.id, "Equipment transferred", {}, reason)
        form = checked(Profile(a, data=d))
        if a:
            changes["fields"] = [
                k for k, v in form.validated_data.items() if getattr(a, k) != v
            ]
        if a and (a.customer != c or a.location != site):
            changes["previous_location_id"] = str(a.location_id or "")
        placement=form.validated_data.get("placement",getattr(a,"placement",""))
        if placement!=getattr(a,"placement",""):
            if a:
                reason=words(justified(actor, d),"reason",required=True)
            changes["placement"]=[getattr(a,"placement",""),placement]
        for field in ("category","inventory"):
            if field in form.validated_data and form.validated_data[field]!=getattr(a,field,None):
                changes[field]=[getattr(a,field,None),form.validated_data[field]]
        a = form.save(customer=c, location=site)
        record(
            actor,
            a,
            "Equipment assigned"
            if action == "create"
            else "Equipment transferred"
            if changes.get("previous", c.number) != c.number
            else "Equipment relocated"
            if "previous" in changes or "placement" in changes
            else "Equipment edited",
            reason,
            **changes,
        )
    elif action == "retire":
        a.retired = timezone.now()
        a.save(update_fields=["retired"])
        record(actor, a, "Equipment retired", reason)
    elif action == "note":
        record(actor, a, "Service note", reason)
    elif action == "attach":
        r = get(
            Revision,
            node_id=uid(d.get("file")),
            node__link__customer=a.customer,
            node__state="active",
            number=F("node__current"),
        )
        if str(r.number) != str(d.get("revision")):
            raise Conflict("File changed. Review again.")
        if not Attachment.objects.get_or_create(
            asset=a,
            revision=r,
            defaults=dict(
                actor=actor, customer=a.customer, photo=bool(file_info(r)["photo"])
            ),
        )[1]:
            raise Conflict("Already attached.")
        record(actor, a, "Document linked", revision=r.number, document=str(r.node_id))
    elif action == "warranty":
        form = checked(
            Coverage(
                data={
                    k: d.get(k, v)
                    for k, v in dict(
                        kind="",
                        source="",
                        terms="",
                        start=None,
                        expires=None,
                        warning=30,
                    ).items()
                }
            )
        )
        if d.get("kind") not in ("Manufacturer", "Workmanship"):
            raise ValidationError("Choose coverage type.")
        doc = (
            get(Attachment, asset=a, pk=uid(d["document"]))
            if d.get("document")
            else None
        )
        old = Warranty.objects.filter(asset=a, kind=d["kind"]).first()
        prior = (
            {"expires": str(old.expires or ""), "document": str(old.document_id or "")}
            if old
            else {}
        )
        form.instance = old
        form.save(asset=a, document=doc)
        record(actor, a, d["kind"] + " warranty saved", previous=prior, expires=str(d.get("expires") or ""))
    else:
        raise ValidationError("Unknown action.")
    return Response({"id": a.pk})
