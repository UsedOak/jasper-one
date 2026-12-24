from uuid import UUID

from django.db import transaction
from django.shortcuts import get_object_or_404
from files.storage import lock
from foundation.policy import (
    BusinessAccess,
    Conflict,
    active_asset,
    expect_version,
    require_new_business,
)
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import JSONParser
from rest_framework.response import Response

from . import records as R
from . import schema as S

SERVICE_SCOPES = {"service_ticket": "ticket", "service_order": "order"}


def _locked(queryset, write):
    return queryset.select_for_update(of=("self",)) if write else queryset


def _company_scope(scope, pk, write):
    from customers.models import Customer, Opportunity

    if scope == "customer":
        row = get_object_or_404(_locked(Customer.objects.all(), write), pk=pk)
        if hasattr(row, "retirement"):
            raise Conflict("This identifier is retired. Open the surviving customer.")
        if write:
            require_new_business(row)
        return row, row.version, row
    row = get_object_or_404(
        _locked(Opportunity.objects.select_related("customer"), write), pk=pk
    )
    if write:
        require_new_business(row.customer)
        if row.archived:
            raise PermissionDenied("Restore this opportunity first.")
    return row, row.customer.version, row.customer


def _load(scope, pk, write):
    if scope in ("customer", "opportunity"):
        return _company_scope(scope, pk, write)
    if scope == "equipment":
        from equipment.models import Asset

        row = get_object_or_404(_locked(Asset.objects.all(), write), pk=pk)
        if write:
            active_asset(row)
        return row, row.version, row.customer
    if scope == "project":
        from projects.models import Project

        row = get_object_or_404(
            _locked(Project.objects.select_related("customer"), write), pk=pk
        )
        if write:
            require_new_business(row.customer)
            if row.archived:
                raise PermissionDenied("Archived project is read-only.")
        return row, row.version, row.customer
    if scope in SERVICE_SCOPES:
        from service.models import Record

        row = get_object_or_404(
            _locked(Record.objects.select_related("customer"), write),
            pk=pk,
            kind=SERVICE_SCOPES[scope],
        )
        if write:
            if row.archived:
                raise PermissionDenied("Restore this record first.")
            if row.customer_id:
                require_new_business(row.customer)
        return row, row.version, row.customer
    raise ValidationError({"detail": "Unknown record scope."})


def _advance(scope, row, customer, actor, reason, keys):
    changes = {"managed": keys}
    if scope == "customer":
        from customers.api import audit

        audit(row, actor, row.id, "Customer updated", changes, reason)
        return row.version
    if scope == "opportunity":
        from customers.api import audit

        audit(customer, actor, row.id, "Opportunity updated", changes, reason)
        return customer.version
    if scope == "equipment":
        from equipment.api import record as equipment_record

        equipment_record(actor, row, "Equipment edited", reason, managed=keys)
        return row.version
    if scope == "project":
        from projects.api import changed

        changed(row, actor, "managed_fields", reason, managed=keys)
        return row.version
    from service import operations as op

    row.version += 1
    row.save(update_fields=["version"])
    op.record(row, actor, "managed_fields", reason, managed=keys)
    return row.version


def _reason(value):
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError("Give a reason of 500 characters or fewer.")  # noqa: TRY004
    value = value.strip()
    if len(value) > 500 or "\x00" in value:
        raise ValueError("Give a reason of 500 characters or fewer.")
    return value


@api_view(["GET", "POST"])
@permission_classes([BusinessAccess])
@parser_classes([JSONParser])
def record_values(request, scope, record_id):
    if scope not in S.SCOPES:
        raise ValidationError({"detail": "Unknown record scope."})
    try:
        pk = UUID(str(record_id))
    except (ValueError, TypeError, AttributeError):
        raise ValidationError({"detail": "Choose a valid record."}) from None
    if request.method == "GET":
        row, version, _customer = _load(scope, pk, False)
        return Response(R.read_values(scope, row.pk, version))
    data = request.data
    if not isinstance(data, dict):
        raise ValidationError({"detail": "Choose valid classifications and fields."})
    unknown = set(data) - {"version", "categories", "tags", "fields", "reason"}
    if unknown:
        raise ValidationError({"detail": "Choose valid classifications and fields."})
    try:
        reason = _reason(data.get("reason", ""))
        with transaction.atomic():
            lock()
            row, version, customer = _load(scope, pk, True)
            expect_version(
                version, data.get("version"), "Record changed. Reload before saving."
            )
            clean = R.validate(
                scope,
                {k: data[k] for k in ("categories", "tags", "fields") if k in data},
            )
            R.save_values(scope, row.pk, clean, request.user, reason)
            keys = sorted(
                ["category:" + k for k in clean["categories"]]
                + ["tag:" + k for k in clean["tags"]]
                + ["field:" + k for k in clean["fields"]]
            )
            new_version = _advance(scope, row, customer, request.user, reason, keys)
            body = R.read_values(scope, row.pk, new_version)
            return Response(body)
    except Conflict:
        raise
    except PermissionDenied:
        raise
    except (ValueError, KeyError, TypeError) as exc:
        message = (
            str(exc)
            if isinstance(exc, ValueError) and str(exc)
            else ("Choose valid classifications and fields.")
        )
        raise ValidationError({"detail": message}) from None
