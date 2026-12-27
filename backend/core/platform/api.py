from datetime import datetime, time, date, timedelta
from uuid import UUID, uuid4

from configuration.calendar import zone
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils.timezone import now
from foundation.ledger import platform_event
from foundation.models import Audit
from foundation.policy import Administration, Conflict, is_owner
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from ..accounts import locked
from ..models import Operation
from . import health


def request_id(value):
    try:
        return UUID(str(value))
    except ValueError:
        raise ValidationError("Invalid operation ID.") from None


@api_view(["GET", "POST"])
@permission_classes([Administration])
@transaction.atomic
def diagnostics(request):
    if request.method == "GET":
        return Response(health.report())
    account = locked(request)
    if not is_owner(account.user):
        raise PermissionDenied()
    data = request.data
    if data == {"action": "preview"}:
        correlation = uuid4()
        platform_event(account.user, correlation, "diagnostic.preview", "generated")
        result = health.report()
        return Response(
            dict(
                id=correlation,
                created=now(),
                web=result["web"],
                checks=[
                    dict(
                        name=r["name"],
                        status=r["status"],
                        at=r["at"],
                        success=r["success"],
                        counts={
                            k: v
                            for k, v in r["facts"].items()
                            if k
                            in {
                                "position",
                                "pending",
                                "failures",
                                "review",
                                "missing",
                                "objects",
                            }
                            and type(v) == int
                        },
                    )
                    for r in result["checks"]
                ],
            )
        )
    if (
        not isinstance(data, dict)
        or set(data) != {"action", "id"}
        or data["action"] != "refresh"
    ):
        raise ValidationError("Select a supported check.")
    try:
        job = Operation.objects.create(
            pk=request_id(data["id"]),
            actor=request.user,
            generation=account.generation,
            target="refresh",
        )
    except IntegrityError:
        raise Conflict("Check already requested.") from None
    platform_event(request.user, job.pk, "refresh", "queued")
    return Response({"id": job.pk}, status=202)


@api_view(["GET"])
@permission_classes([Administration])
def audit(request):
    params = request.query_params
    rows = Audit.objects.select_related("actor", "customer").order_by("-position")
    try:
        for name, field in (("from", "created__gte"), ("to", "created__lt")):
            if params.get(name):
                day = date.fromisoformat(params[name]) + timedelta(
                    days=int(name == "to")
                )
                rows = rows.filter(
                    **{field: datetime.combine(day, time.min, tzinfo=zone())}
                )
        if params.get("before"):
            before = int(params["before"])
            if not 0 < before < 2**63:
                raise ValueError
            rows = rows.filter(position__lt=before)
    except (ValueError, OverflowError):
        raise ValidationError("Check dates and cursor.") from None
    for name, key in (
        ("actor", "actor__username__iexact"),
        ("area", "entity__iexact"),
        ("action", "action__icontains"),
        ("outcome", "metadata__outcome__iexact"),
    ):
        if params.get(name):
            rows = rows.filter(**{key: params[name][:96]})
    if params.get("reference"):
        ref = params["reference"][:64]
        condition = Q(customer__reference__iexact=ref)
        try:
            condition |= Q(subject=UUID(ref))
        except ValueError:
            pass
        rows = rows.filter(condition)
    if params.get("operation"):
        rows = rows.filter(subject=request_id(params["operation"]), entity="platform")
    page = list(rows[:41])
    return Response(
        dict(
            before=page[39].position if len(page) > 40 else None,
            entries=[
                dict(
                    position=r.position,
                    actor=r.actor.username if r.actor else "System",
                    at=r.created,
                    action=r.action,
                    area=r.entity,
                    record=r.subject,
                    outcome=r.metadata.get("outcome", "unrecorded")
                    if r.entity == "platform"
                    else "unrecorded",
                    reference=r.customer.reference if r.customer else None,
                    link=f"/customers/{r.customer_id}"
                    if r.customer and not hasattr(r.customer, "retirement")
                    else None,
                )
                for r in page[:40]
            ],
        )
    )
