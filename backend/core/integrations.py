"""Local provider setup only. No network clients, callbacks or activation routes."""

import json
import os
from datetime import timedelta
from urllib.parse import urlsplit

from cryptography.exceptions import InvalidTag
from django.core.exceptions import ValidationError as Invalid
from django.core.validators import URLValidator, validate_email
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from equipment.vault import cipher
from foundation.ledger import record_history
from foundation.policy import Administration, expect_version, is_owner
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import JSONParser
from rest_framework.response import Response

from .accounts import locked
from .models import Attempt, Event, IntegrationChange, IntegrationSetting

PROVIDERS = ("gmail", "inkvoice", "docuseal")


def check(condition, message="Check the setup fields."):
    if not condition:
        raise ValidationError({"detail": message})


def binding(row):
    return f"jasper.integration.v1:{row.provider}:{row.pk}:{row.version}".encode()


@sensitive_variables()
def unseal(row):
    data = bytes(row.sealed)
    return json.loads(cipher().decrypt(data[:12], data[12:], binding(row)))


@sensitive_variables()
def profile(row):
    configured = False
    readable = True
    if row.version:
        try:
            configured = bool(unseal(row)["settings"])
        except (KeyError, InvalidTag, OSError, ValueError):
            readable = False
    return {
        "provider": row.provider,
        "version": row.version,
        "saved": configured,
        "readable": readable,
        "updated": row.updated,
    }


@sensitive_variables()
def validate_settings(provider, values):
    keys = (
        {"client", "secret", "mailbox"} if provider == "gmail" else {"base", "secret"}
    )
    check(isinstance(values, dict) and set(values) == keys)
    for value in values.values():
        check(
            isinstance(value, str)
            and 0 < len(value) <= 4096
            and value.isascii()
            and value.isprintable()
            and " " not in value
        )
    try:
        if provider == "gmail":
            check(len(values["client"]) <= 256 and len(values["mailbox"]) <= 254)
            validate_email(values["mailbox"])
        else:
            url = values["base"]
            URLValidator(schemes=["https"])(url)
            parsed = urlsplit(url)
            check(
                parsed.scheme == "https"
                and parsed.hostname
                and not parsed.username
                and not parsed.password
                and "@" not in url
                and "?" not in url
                and "#" not in url
                and "\\" not in url
                and parsed.path in ("", "/")
                and (parsed.port is None or parsed.port > 0),
                "Use the HTTPS site origin without a path or credentials.",
            )
    except (Invalid, ValueError):
        check(False, "Check the mailbox or HTTPS site address.")
    return values


@sensitive_variables()
def reauthenticate(actor, password):
    now = timezone.now()
    key = salted_hmac(
        "integration.setup", str(actor.pk), algorithm="sha256"
    ).hexdigest()
    attempts, _ = Attempt.objects.select_for_update().get_or_create(
        bucket=key, defaults={"start": now}
    )
    if attempts.start <= now - timedelta(minutes=10):
        attempts.start, attempts.failures = now, 0
    if attempts.failures >= 5:
        return Response({"detail": "Try again in ten minutes."}, status=429)
    if (
        not isinstance(password, str)
        or not 0 < len(password) <= 1024
        or not actor.check_password(password)
    ):
        attempts.failures += 1
        attempts.save()
        record_history(Event, actor=actor.pk, action="setup.denied")
        return Response({"detail": "Check your current password."}, status=403)
    attempts.delete()
    return None


@sensitive_post_parameters()
@api_view(["GET", "POST"])
@permission_classes([Administration])
@parser_classes([JSONParser])
@transaction.atomic
@sensitive_variables()
def setup(request):
    if request.method == "GET":
        rows = {r.provider: r for r in IntegrationSetting.objects.all()}
        return Response(
            [
                profile(rows.get(key) or IntegrationSetting(provider=key))
                for key in PROVIDERS
            ]
        )
    actor = locked(request).user
    if not is_owner(actor):
        raise PermissionDenied()
    data = request.data
    check(
        isinstance(data, dict)
        and set(data)
        == {"provider", "action", "version", "settings", "current", "reason"}
    )
    provider = data["provider"]
    check(provider in PROVIDERS and data["action"] in ("save", "clear"))
    reason = data["reason"]
    check(
        isinstance(reason, str)
        and 0 < len(reason.strip()) <= 300
        and reason.isprintable(),
        "Enter a setup reason.",
    )
    clear = data["action"] == "clear"
    if clear:
        check(data["settings"] == {})
    else:
        validate_settings(provider, data["settings"])
    failure = reauthenticate(actor, data["current"])
    if failure is not None:
        return failure
    # The protected Administrator row lock also serializes first-time saves.
    row = IntegrationSetting.objects.select_for_update().filter(
        provider=provider
    ).first() or IntegrationSetting(provider=provider)
    expect_version(row.version, data["version"])
    state = profile(row)
    check(
        state["readable"],
        "Cannot verify existing settings. Restore the original key before changing setup.",
    )
    check(not clear or state["saved"], "No saved settings to clear.")
    row.version += 1
    nonce = os.urandom(12)
    try:
        payload = json.dumps({"settings": data["settings"]}).encode()
        row.sealed = nonce + cipher().encrypt(nonce, payload, binding(row))
        iv = os.urandom(12)
        protected = iv + cipher().encrypt(
            iv, reason.strip().encode(), binding(row) + b":reason"
        )
        if unseal(row)["settings"] != data["settings"]:
            raise InvalidTag
    except (InvalidTag, KeyError, OSError, ValueError):
        return Response(
            {"detail": "Protected storage unavailable. Nothing was saved."}, status=503
        )
    if row._state.adding:
        row.save(force_insert=True)
    else:
        row.save(update_fields=["version", "sealed", "updated"])
    record_history(
        IntegrationChange,
        actor=actor,
        setting=row,
        version=row.version,
        protected_reason=protected,
        action="setup.cleared" if clear else "setup.saved",
    )
    return Response(profile(row))
