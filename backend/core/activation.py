"""Owner-controlled commissioning, independent of deployment checkpoints."""

from django.conf import settings
from django.db import transaction
from foundation.ledger import record_history
from foundation.policy import Administration, is_owner
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from .accounts import locked
from .models import Event, IntegrationSetting, InboxStream
from .platform import recovery

ACTION = "production.activated"


def cutoff():
    return Event.objects.filter(action=ACTION).values_list("created", flat=True).first()


def pending():
    return settings.MODE == "production" and cutoff() is None


@api_view(["POST"])
@permission_classes([Administration])
@transaction.atomic
def activate(request):
    if settings.MODE != "production":
        raise PermissionDenied()
    account = locked(request)
    if not is_owner(account.user):
        raise PermissionDenied()
    # Locking the sole owner serializes confirmation across sessions.
    at = cutoff()
    if at is not None:
        return Response({"activated": at})
    if not isinstance(request.data, dict) or request.data.get("confirm") != "activate":
        return Response({"detail": "Confirm production activation."}, status=400)
    if IntegrationSetting.objects.exists() or InboxStream.objects.exists():
        return Response(
            {"detail": "Existing provider configuration needs review."}, status=409
        )
    backup = recovery.summary()
    if (
        not backup["enabled"]
        or not backup["success"]
        or backup["status"] != "transferred"
    ):
        return Response(
            {
                "detail": "Configure an independent backup and confirm a successful transfer in Backup and recovery."
            },
            status=409,
        )
    event = record_history(
        Event, action=ACTION, target=account.pk, actor=account.user_id
    )
    return Response({"activated": event.created})
