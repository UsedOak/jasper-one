from django.http import HttpResponse
from foundation.policy import BusinessAccess, Administration, Conflict
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    parser_classes,
    permission_classes,
)
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from . import schema as S
from . import services


def _failure(exc):
    if isinstance(exc, ValueError) and str(exc):
        return ValidationError({"detail": str(exc)})
    return ValidationError({"detail": "Review the submitted settings."})


@api_view(["GET", "POST"])
@permission_classes([Administration])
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
@permission_classes([Administration])
def history(request):
    return Response(services.history())


@api_view(["GET"])
@permission_classes([Administration])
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
    """Signed-out minimal brand projection: display name, accent, logo and installed version only."""
    from django.conf import settings
    return Response({**services.brand_data(), "version": settings.VERSION})


@api_view(["POST"])
@permission_classes([Administration])
@parser_classes([MultiPartParser])
def logo_upload(request):
    """Dedicated multipart logo upload. JSON settings mutations never include image bytes."""
    if request.data.get("action") == "remove":
        if request.FILES or request.data.get("confirmed") != "true":
            raise ValidationError({"detail": "Confirm removal of the current logo."})
        try:
            services.remove_logo(request.user, request.data.get("expected"), request.data.get("reason"))
        except (ValueError, TypeError) as exc:
            raise _failure(exc) from None
        return Response({"brand": services.brand_data()})
    upload = request.FILES.get("logo")
    if upload is None:
        raise ValidationError({"detail": "Choose a logo image."})
    try:
        logo = services.store_logo(upload, request.user, request.data.get("reason"))
    except (ValueError, OSError) as exc:
        raise _failure(exc) from None
    return Response({"brand": services.brand_data(), "logo": services.logo_data(logo)})


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def brand_logo(request):
    logo = services.active_logo()
    if logo is None or request.GET.get("v", logo.digest) != logo.digest:
        return HttpResponse(status=404)
    try:
        data = services.logo_bytes(logo)
    except OSError:
        return HttpResponse(status=404)
    if "icon" in request.GET:
        from io import BytesIO
        from PIL import Image, ImageOps

        if request.GET["icon"] != "64":
            return HttpResponse(status=400)
        try:
            with Image.open(BytesIO(data)) as source:
                icon = ImageOps.pad(source.convert("RGBA"), (64, 64), method=Image.Resampling.LANCZOS,
                                    color=(0, 0, 0, 0))
                icon.info.clear()
                output = BytesIO()
                icon.save(output, format="PNG")
        except (OSError, ValueError):
            return HttpResponse(status=404)
        response = HttpResponse(output.getvalue(), content_type="image/png")
        response["X-Content-Type-Options"] = "nosniff"
        response["Cache-Control"] = "private, max-age=86400" if request.GET.get("v") == logo.digest else "no-store"
        response["ETag"] = f'"{logo.digest}-64"'
        return response
    response = HttpResponse(data, content_type=logo.content_type)
    response["X-Content-Type-Options"] = "nosniff"
    if request.GET.get("v") == logo.digest:
        response["Cache-Control"] = "public, max-age=31536000, immutable"
    response["ETag"] = '"' + logo.digest + '"'
    return response


@api_view(["GET"])
@permission_classes([Administration])
def logo_version(request, key):
    logo = services.logo_for(key)
    if logo is None:
        return HttpResponse(status=404)
    try:
        data = services.logo_bytes(logo)
    except OSError:
        return HttpResponse(status=404)
    response = HttpResponse(data, content_type=logo.content_type)
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, max-age=31536000, immutable"
    response["ETag"] = '"' + logo.digest + '"'
    return response


@api_view(["GET"])
@permission_classes([BusinessAccess])
def calendar_info(request):
    """Shared business timezone and label for authenticated screens."""
    try:
        from .calendar import current as business_calendar

        calendar = business_calendar()
        return Response(
            {
                "timezone": calendar["timezone"],
                "label": calendar["label"],
            }
        )
    except Exception:
        return Response({"timezone": "America/New_York", "label": "Eastern time"})


@api_view(["GET"])
@permission_classes([BusinessAccess])
def service_defaults(request):
    doc = services.current().document
    defaults = doc["defaults"]
    return Response({"document": {
        "defaults": {key: defaults.get(key) for key in (
            "service", "pricing", "quote_validity_days"
        )},
        "categories": [
            {key: item[key] for key in ("key", "scope", "label", "archived")}
            for item in doc["categories"] if item["scope"] == "service_ticket"
        ],
    }})
