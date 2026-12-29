import json
from django.db import transaction
from django.core.serializers.json import DjangoJSONEncoder
from django.forms.models import model_to_dict
from django.http import HttpResponse
from django.shortcuts import get_object_or_404 as get
from rest_framework.decorators import api_view, permission_classes, parser_classes
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied, ValidationError
from equipment.api import uid, words
from files import storage
from files.api import filename
from foundation.ledger import record_history
from foundation.policy import (
    Administration,
    BusinessAccess,
    Conflict,
    is_owner,
    audit_reason,
    expect_version,
)
from .models import Receipt, Revision, Expense, Occurrence, Work
from .writes import check, labor, schedule, expense
from .reports import read

LABOR = {"start", "stop", "switch", "time", "adjust", "mileage"}
COST = {"discard", "expense", "post", "credit", "correct", "allocate", "reverse", "link"}


def fingerprint(d):
    return storage.sha(json.dumps(d, sort_keys=True, cls=DjangoJSONEncoder).encode())


def begin(actor, d):
    storage.lock()
    intent = uid(d.get("intent"))
    digest = fingerprint(d)
    prior = Revision.objects.filter(intent=intent).first()
    if prior and (prior.actor_id != actor.pk or prior.fingerprint != digest):
        raise Conflict("Submission changed. Reload this record.")
    return prior, intent, digest


def finish(row, actor, d, intent, digest, reason):
    result = dict(id=str(row.pk), version=getattr(row, "version", 1))
    snapshot = dict(values=model_to_dict(row), duplicateReason=words(d, "duplicateReason", 500))
    if isinstance(row,Expense):
        snapshot["claims"] = list(row.claims.values())
        snapshot["shared"] = d.get("shared") is True
        result["reference"] = row.reference
    if d["action"] == "paymentReview":
        snapshot["shares"] = list(row.shares.values())
    if hasattr(row, "splits"):
        snapshot["splits"] = list(row.splits.filter(revision=row.version).values())
    if d["action"] == "switch":
        snapshot["stopped"] = model_to_dict(Work.objects.get(pk=d["id"]))
    record_history(
        Revision,
        actor=actor,
        subject=row.pk,
        action=d["action"],
        reason=audit_reason(actor, reason) or "",
        intent=intent,
        fingerprint=digest,
        snapshot=json.loads(json.dumps(snapshot, cls=DjangoJSONEncoder)),
        result=result,
    )
    return Response(result)


@api_view(["POST"])
@permission_classes([BusinessAccess])
@parser_classes([JSONParser])
@transaction.atomic
def finance(request):
    actor = request.user
    d = request.data
    check(isinstance(d, dict))
    action = words(d, "action", 32, True)
    if action in ("summary", "choices", "history", "download", "register", "review"):
        return read(actor, d)
    if action == "intentStatus":
        payload=d.get("request")
        check(isinstance(payload,dict))
        if payload.get("action") not in LABOR and not is_owner(actor):
            raise PermissionDenied()
        prior,_,_=begin(actor,payload)
        return Response(dict(committed=bool(prior),result=prior.result if prior else None))
    if action not in LABOR and not is_owner(actor):
        raise PermissionDenied()
    prior, intent, digest = begin(actor, d)
    if prior:
        return Response(prior.result)
    reason = words(d, "reason", 500)
    if action in LABOR:
        row = labor(d, actor, reason)
    elif action == "paymentReview":
        from .writes import payment_review

        row = payment_review(d, reason)
    elif action in COST:
        row = expense(d, reason)
    elif action in ("schedule", "pause"):
        row = schedule(d)
    elif action == "skip":
        row = get(Occurrence, pk=uid(d.get("id")), state="Review")
        expect_version(row.version, d.get("version"))
        check(reason, "Explain why this occurrence was skipped.")
        from .models import SourceClaim
        check(not SourceClaim.objects.filter(occurrence=row,released=None).exists(),"Discard the reserved draft first.")
        row.state = "Skipped"
        row.version += 1
        row.save()
    else:
        raise ValidationError("Choose an available action.")
    return finish(row, actor, d, intent, digest, reason)


@api_view(["POST"])
@permission_classes([Administration])
@parser_classes([MultiPartParser])
@transaction.atomic
def upload(request):
    item = request.FILES.get("file")
    check(item, "Select the receipt.")
    name = filename(item.name)
    data, thumb, kind, pages = storage.inspect(item, name)
    d = dict(
        action="receipt",
        expense=str(uid(request.data.get("expense"))),
        intent=request.data.get("intent"),
        name=name,
        digest=storage.sha(data),
    )
    check(request.data.get("digest") == d["digest"], "Upload incomplete. Retry the original file.")
    prior, intent, digest = begin(request.user, d)
    if prior:
        return Response(prior.result)
    source = get(Expense, pk=d["expense"])
    blob = storage.publish(data, thumb, kind, pages)
    receipt = Receipt.objects.create(
        expense=source, actor=request.user, blob=blob, name=name, number=source.receipts.count() + 1
    )
    return finish(receipt, request.user, d, intent, digest, "")


@api_view(["GET"])
@permission_classes([Administration])
def receipt(request, revision):
    row = get(Receipt.objects.select_related("blob"), pk=revision)
    try:
        response = HttpResponse(storage.read(row.blob), content_type="application/octet-stream")
    except OSError:
        raise ValidationError("Receipt integrity check failed. Review storage.")
    from django.utils.http import content_disposition_header

    response["Content-Disposition"] = content_disposition_header(True, row.name)
    response["Cache-Control"] = "private, no-store"
    return response
