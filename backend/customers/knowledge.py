"""Only the customer workspace resolves operational guidance, never the global index."""
from django.db import connection, transaction
from django.db.models import OuterRef, Subquery
from django.http import Http404
from django.shortcuts import get_object_or_404
from rest_framework import serializers as s
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from foundation.policy import BusinessAccess, expect_version, require_new_business, audit_reason
from projects.models import Website
from .api import audit
from .models import Customer, Guidance, Location, Contact, Merge
from .serializers import DUTIES


def family(customer):
    keys = wave = {customer.pk}
    while wave:
        wave = set(Merge.objects.filter(target_id__in=wave).values_list("source_id",flat=True)) - keys
        keys = keys | wave
    return keys


class Change(s.Serializer):
    version = s.IntegerField(min_value=1)
    operation = s.ChoiceField(choices=["create","edit","pin","unpin"])
    note = s.UUIDField(required=False)
    revision = s.IntegerField(min_value=1,required=False)
    category = s.ChoiceField(choices=Guidance.categories,required=False)
    body = s.CharField(max_length=2000,required=False)
    duties = s.ListField(child=s.ChoiceField(choices=DUTIES),max_length=len(DUTIES),required=False)
    person = s.UUIDField(allow_null=True,required=False)
    location = s.UUIDField(allow_null=True,required=False)
    site = s.UUIDField(allow_null=True,required=False)
    reason = s.CharField(max_length=500,allow_blank=True,required=False)


def describe(row, customer):
    return dict(note=row.note, revision=row.revision, created=row.created, author=row.actor.username,
                origin=row.customer.number, inherited=row.customer_id!=customer.id,
                category=row.category, body=row.body, duties=row.duties, pinned=row.pinned,
                person=row.person_id, location=row.location_id,
                site=row.site_id if row.site_id and row.site.customer_id==customer.id else None,
                siteLabel=(row.site.domain if row.site.customer_id==customer.id else "Website unavailable")
                          if row.site_id else "")


@api_view(["GET","POST"])
@permission_classes([BusinessAccess])
@transaction.atomic
def knowledge(request,customer_id):
    records = Customer.objects.filter(retirement__isnull=True)
    if request.method=="GET":
        customer=get_object_or_404(records,pk=customer_id)
        rows=Guidance.objects.filter(customer_id__in=family(customer)).select_related("actor","customer","site")
        params=request.query_params
        page=s.IntegerField(min_value=1,max_value=1000000).run_validation(params.get("page",1))
        if "note" in params:
            rows=rows.filter(note=s.UUIDField().run_validation(params["note"])).order_by("-revision")
        else:
            latest=Guidance.objects.filter(note=OuterRef("note")).order_by("-revision")
            rows=rows.filter(pk=Subquery(latest.values("pk")[:1])).order_by("-pinned","-created","pk")
        total=rows.count()
        if params.get("preview"):
            rows=rows.filter(customer=customer,pinned=True)
        size=2 if params.get("preview") else 20
        return Response(dict(total=total,categories=Guidance.categories,
                             items=[describe(r,customer) for r in rows[(page-1)*size:page*size]]))

    form=Change(data=request.data)
    form.is_valid(raise_exception=True)
    if set(request.data)-set(form.fields):
        raise s.ValidationError("Unsupported guidance field.")
    values=form.validated_data
    op=values.pop("operation")
    reason=audit_reason(request.user,values.pop("reason",""))
    with connection.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(7102, 1)")
    customer=get_object_or_404(records.select_for_update(of=("self",)),pk=customer_id)
    require_new_business(customer)
    expect_version(customer.version,values.pop("version"))
    if not reason:
        raise s.ValidationError({"reason":"Explain this change."})
    row=Guidance(customer=customer,revision=1)
    if op!="create":
        row=Guidance.objects.filter(customer=customer,note=values.pop("note",None)).order_by("-revision").first()
        if row is None:
            raise Http404
        expect_version(row.revision,values.pop("revision",None))
        row.pk=None
        row.revision+=1
    if op in ("pin","unpin"):
        if values or row.pinned==(op=="pin"):
            raise s.ValidationError("Choose a different pin state.")
        row.pinned=op=="pin"
    else:
        if set(values)!={"body","category","duties","location","person","site"}:
            raise s.ValidationError("Confirm all guidance fields and relationships.")
        if values["person"]:
            get_object_or_404(Contact,customer=customer,person_id=values["person"],archived=False)
        if values["location"]:
            get_object_or_404(Location,customer=customer,pk=values["location"],archived=False)
        if values["site"]:
            get_object_or_404(Website.objects.select_for_update().filter(customer=customer)
                              .exclude(lifecycle="Retired"),pk=values["site"])
        row.person_id=values["person"]
        row.site_id=values["site"]
        row.location_id=values["location"]
        row.body=values["body"]
        row.category=values["category"]
        row.duties=list(dict.fromkeys(values["duties"]))
    row.actor=request.user
    row.save(force_insert=True)
    action=dict(create="added",edit="edited",pin="pinned",unpin="unpinned")[op]
    audit(customer,request.user,row.note,"Guidance "+action,{"guidance":True},reason)
    return Response(dict(note=row.note,version=customer.version,revision=row.revision))
