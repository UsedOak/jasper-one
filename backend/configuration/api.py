from django.http import HttpResponse
from foundation.policy import BusinessAccess, BusinessConfiguration, Conflict
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    parser_classes,
    permission_classes,
)
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import JSONParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from . import schema as S
from . import services


def _failure(exc):
    if isinstance(exc, ValueError) and str(exc):
        return ValidationError({"detail": str(exc)})
    return ValidationError({"detail": "Review the submitted settings."})


@api_view(["GET", "POST"])
@permission_classes([BusinessConfiguration])
@parser_classes([JSONParser])
def settings_endpoint(request):
    if request.method == "GET":
        return Response(services.state())
    payload = request.data
    if not isinstance(payload, dict):
        raise ValidationError({"detail": "Review the submitted settings."})
    action = payload.get("action")
    try:
        if action == "preview":
            return Response(
                services.preview_edit(
                    payload.get("document"), payload.get("base_version"), request.user
                )
            )
        if action == "save":
            return Response(services.apply_preview(payload, request.user, "edit"))
        if action == "restore_preview":
            return Response(
                services.preview_restore(
                    payload.get("restore"), payload.get("base_version"), request.user
                )
            )
        if action == "restore":
            return Response(services.apply_preview(payload, request.user, "restore"))
        if action == "import_preview":
            return Response(
                services.preview_import(
                    payload.get("data"), payload.get("base_version"), request.user
                )
            )
        if action == "import_apply":
            return Response(services.apply_preview(payload, request.user, "import"))
        raise ValueError("Unknown settings operation.")
    except Conflict:
        raise
    except (ValueError, KeyError, TypeError, OverflowError, RecursionError) as exc:
        raise _failure(exc) from None


@api_view(["GET"])
@permission_classes([BusinessAccess])
def history(request):
    return Response(services.history())


@api_view(["GET"])
@permission_classes([BusinessAccess])
def export(request):
    head = services.current()
    response = HttpResponse(
        S.export_json(head.document), content_type="application/json"
    )
    response["Content-Disposition"] = (
        'attachment; filename="jasper-one-business-settings.json"'
    )
    response["Cache-Control"] = "no-store"
    return response


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def brand(request):
    """Signed-out minimal brand projection: display name, accent and logo only."""
    try:
        document = services.current().document
        display_name = document["business"]["display_name"]
        accent = document["branding"]["accent"]
    except (ValueError, KeyError):
        display_name = "Jasper IT Solutions"
        accent = "default"
    return Response({"display_name": display_name, "accent": accent, "logo": None})
