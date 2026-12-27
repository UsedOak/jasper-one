"""Administrator setup. Only bounded public metadata returns from the local broker."""

import json
import socket
from uuid import uuid4
from django.conf import settings
from django.db import transaction
from django.views.decorators.debug import sensitive_post_parameters
from foundation.ledger import platform_event
from foundation.policy import Administration, Conflict, is_owner
from rest_framework.decorators import api_view, permission_classes, parser_classes
from rest_framework.parsers import JSONParser
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from ..accounts import locked
from ..integrations import reauthenticate
from . import recovery

PUBLIC = (
    "kind",
    "host",
    "port",
    "path",
    "user",
    "public",
    "fingerprint",
    "revision",
    "repository",
    "enabled",
    "error",
)


def exchange(data):
    if settings.BUILD == "working tree":
        return {"error": True}
    body = json.dumps(data, ensure_ascii=False).encode()
    if len(body) > 8192:
        raise ValidationError("Setup request too large.")
    try:
        with socket.socket(socket.AF_UNIX) as client:
            client.settimeout(66)
            client.connect("/run/jasper-destination.sock")
            client.sendall(body)
            client.shutdown(socket.SHUT_WR)
            with client.makefile("rb") as response:
                result = json.loads(response.readline(8193))
            return {k: result[k] for k in PUBLIC if k in result}
    except (OSError, ValueError, TypeError):
        return {"error": True}


@sensitive_post_parameters()
@api_view(["GET", "POST"])
@permission_classes([Administration])
@parser_classes([JSONParser])
def destination(request):
    if recovery.ENABLED.is_file():
        if request.method == "GET":
            return Response({"legacy": True})
        raise Conflict("An operator-managed repository is already configured.")
    if request.method == "GET":
        return Response(exchange({"action": "status"}))
    data = request.data
    if not isinstance(data, dict) or data.get("action") not in (
        "prepare",
        "discard",
        "test",
        "initialize",
        "enable",
    ):
        raise ValidationError("Invalid setup operation.")
    action = "destination." + data["action"]
    operation = uuid4()
    with transaction.atomic():
        account = locked(request)
        if not is_owner(account.user):
            raise PermissionDenied()
        rejected = reauthenticate(account.user, data.get("password"))
        if rejected is not None:
            return rejected
        platform_event(account.user, operation, action, "requested")
    result = exchange({k: v for k, v in data.items() if k != "password"})
    with transaction.atomic():
        platform_event(
            account.user,
            operation,
            action,
            "unconfirmed" if result.get("error") else "completed",
        )
    return Response(result)
