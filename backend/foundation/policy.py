from rest_framework.exceptions import ValidationError, PermissionDenied, APIException
from rest_framework.permissions import BasePermission
from django.shortcuts import get_object_or_404

DNE = "Do Not Engage"


def is_owner(user):
    return bool(user and user.is_active and user.is_staff and user.is_superuser)


class Owner(BasePermission):
    def has_permission(self, request, view):
        return is_owner(request.user)


def mergeable(source, target, version):
    if (
        target.pk == source.pk
        or hasattr(source, "retirement")
        or hasattr(target, "retirement")
    ):
        raise Conflict(
            "Select two distinct customers that have not already been merged."
        )
    expect_version(
        target.version, version, "The destination changed. Reload the workspace."
    )


def require_transfer_confirmation(previous, proposed, confirmed):
    if previous != proposed and confirmed is not True:
        raise ValidationError("Confirm transfer with full history.")


class Conflict(APIException):
    status_code = 409


def expect_version(actual, expected, message="Record changed. Reload before saving."):
    if type(expected) is not int or actual != expected:
        raise Conflict(message)


def owned(model, customer, key):
    return get_object_or_404(model, pk=key, customer=customer)


def require_manual_change(previous, proposed, reason):
    if previous != proposed and DNE in (previous, proposed) and not reason:
        raise ValidationError({"detail": "Give a reason for changing Do Not Engage."})


def require_new_business(customer):
    if not customer or hasattr(customer, "retirement") or customer.status == DNE:
        raise PermissionDenied(
            "This customer is restricted. Existing obligations remain accessible."
        )
    if customer.status == "Archived":
        raise PermissionDenied("Restore this customer first.")


def active_asset(asset):
    require_new_business(asset.customer)
    if asset.retired:
        raise PermissionDenied("Retired equipment is read-only.")


def unlocked(session, subject, now):
    grant = session.get("vault")
    return bool(
        grant and grant[0] == str(subject) and 0 <= now.timestamp() - grant[1] < 180
    )
