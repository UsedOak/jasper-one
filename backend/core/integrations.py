"""Explicit Administrator setup and bounded development checks."""

from foundation.policy import justified
import json
import os
import secrets
import time
from datetime import datetime, timedelta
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

from . import connections, mail_sync, provider_sync
from .accounts import locked
from .inbox import mail_batch
from .models import Attempt, Event, InboxStream, IntegrationChange, IntegrationSetting
from .provider_contracts import ReviewRequired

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
def profile(row, request):
    configured = False
    payload = {}
    readable = True
    if row.version:
        try:
            payload = unseal(row)
            configured = bool(payload["settings"])
        except (KeyError, InvalidTag, OSError, ValueError):
            readable = False
    result = {
        "provider": row.provider,
        "version": row.version,
        "saved": configured,
        "readable": readable,
        "updated": row.updated,
        "verified": payload.get("verified"),
        "authorized": bool(payload.get("refresh")),
        "roles": payload.get("roles", provider_sync.DEFAULT_ROLES)
        if row.provider == "docuseal"
        else None,
        "publishing": bool((payload.get("monitor") or {}).get("publishCustomers")),
        "monitor": provider_sync.health(payload) if row.provider != "gmail" else None,
        "pending": payload.get("pending", {}).get("until", 0) > time.time(),
        "failure": payload.get("failure", ""),
        "synced": payload.get("synced"),
        "schedule": mail_sync.status(row)
        if row.provider == "gmail" and row.version
        else None,
        "origin": connections.endpoints.origin(row.provider)
        if row.provider != "gmail"
        else request.build_absolute_uri("/oauth/google"),
    }
    if row.provider != "gmail" and not result["origin"]:
        result.update(verified=None, monitor=None, publishing=False,
                      health={"tone": "neutral", "label": "Address required"})
    else:
        result["health"] = connection_health(result)
    return result


def connection_health(row):
    """Use stored observations only. An old manual grant cannot clear a current sync error."""

    def badge(tone, label):
        return {"tone": tone, "label": label}

    if not row["readable"]:
        return badge("warning", "Storage unavailable")
    monitor = row.get("monitor") or {}
    schedule = row.get("schedule") or {}
    scans = (monitor.get("discovery") or {}).get("scans", [])
    sources = [schedule, *scans]
    errors = [row.get("failure"), *(s.get("problem") for s in sources)]
    if monitor.get("unreachable") or any(
        e
        in (
            "Provider connection failed.",
            "Mailbox request timed out. Checkpoint retained.",
        )
        for e in errors
    ):
        return badge("offline", "Connection failed")
    if row.get("failure"):
        return badge("warning", "Check failed")
    if (
        any(errors)
        or monitor.get("issues")
        or monitor.get("billingIssues")
        or any(not s.get("due") for s in scans)
    ):
        return badge("warning", "Sync needs attention")
    if row.get("pending"):
        return badge("warning", "Consent pending")
    if not row.get("saved"):
        return badge("neutral", "Not configured")
    if not row.get("verified"):
        return badge("neutral", "Saved · Unverified")
    now = timezone.now()
    cutoff = now - timedelta(minutes=15)
    if any(s.get("due") and s["due"] < cutoff for s in sources):
        return badge("warning", "Sync overdue")
    checks = [
        row["verified"],
        row.get("synced"),
        monitor.get("checked"),
        *(s.get("checked") for s in sources),
    ]
    for checked in checks:
        if isinstance(checked, str):
            try:
                checked = datetime.fromisoformat(checked)
            except ValueError:
                continue
        if checked and timezone.is_aware(checked) and cutoff <= checked <= now:
            return badge("healthy", "Recently connected")
    return badge("warning", "Check overdue")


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
@sensitive_variables()
def setup(request):
    prepared = prepare(request)
    if isinstance(prepared, Response):
        return prepared
    row, content, reason = prepared
    stream = InboxStream.objects.get(
        provider="gmail", account=mail_sync.mailbox(content)
    )
    start = stream.checkpoint
    audit = "setup.sync"
    try:
        headers, _ = connections.scheduled_google(content)
        pages, messages = connections.additions(headers, start)
    except (connections.Unavailable, ReviewRequired) as exc:
        content["failure"] = str(exc)
        audit = "setup.failed"
    with transaction.atomic():
        actor = locked(request).user
        if not is_owner(actor):
            raise PermissionDenied()
        current = IntegrationSetting.objects.select_for_update().get(pk=row.pk)
        expect_version(current.version, row.version)
        if audit == "setup.sync":
            mail_batch(stream, actor, start, pages, messages)
            content["synced"] = content["verified"] = timezone.now().isoformat()
        return finish(request, current, content, actor, audit, reason, None)


@transaction.atomic
@sensitive_variables()
def prepare(request):
    if request.method == "GET":
        rows = {r.provider: r for r in IntegrationSetting.objects.all()}
        return Response(
            [
                profile(rows.get(key) or IntegrationSetting(provider=key), request)
                for key in PROVIDERS
            ]
        )
    actor = locked(request).user
    if not is_owner(actor):
        raise PermissionDenied()
    data = justified(request.user, request.data)
    check(
        isinstance(data, dict)
        and set(data)
        == {"provider", "action", "version", "settings", "current", "reason"}
    )
    action = data["action"]
    provider = data["provider"]
    check(
        provider in PROVIDERS
        and action
        in (
            "save",
            "clear",
            "connect",
            "check",
            "disconnect",
            "sync",
            "callback",
            "switch",
            "discover",
            "roles",
            "publishCustomers",
            "stopPublishing",
            "confirmUTC",
            "enable",
            "pause",
        )
    )
    reason = data["reason"]
    check(
        isinstance(reason, str)
        and 0 < len(reason.strip()) <= 300
        and reason.isprintable(),
        "Enter a setup reason.",
    )
    if provider != "gmail" and action != "clear":
        origin = connections.endpoints.origin(provider)
        check(bool(origin), "Configure this provider in Admin → Network access first.")
        if action == "save":
            check(connections.endpoints.matches(data["settings"], origin),
                  "Use the approved provider address. Refresh Integrations.")
    if action == "save":
        validate_settings(provider, data["settings"])
    elif action == "switch":
        check(
            provider == "gmail"
            and isinstance(data["settings"], dict)
            and set(data["settings"]) == {"client", "secret"}
        )
    elif action == "roles":
        settings = data["settings"]
        check(
            provider == "docuseal"
            and isinstance(settings, dict)
            and set(settings) == {"roles"}
            and isinstance(settings["roles"], str)
        )
        roles = [value.strip() for value in settings["roles"].split(",")]
        check(
            1 <= len(roles) <= 12
            and all(0 < len(value) <= 60 and value.isprintable() for value in roles)
            and len({value.casefold() for value in roles}) == len(roles),
            "Enter 1 to 12 distinct customer role names, separated by commas.",
        )
    elif action == "confirmUTC":
        check(provider == "inkvoice" and data["settings"] == {"utc": "on"})
    elif action == "enable" and provider == "inkvoice":
        check(data["settings"] in ({"utc": "on"}, {}))
    elif action != "callback":
        check(data["settings"] == {})
    if action != "callback":
        failure = reauthenticate(actor, data["current"])
        if failure is not None:
            return failure
    # The protected Administrator row lock also serializes first-time saves.
    row = IntegrationSetting.objects.select_for_update().filter(
        provider=provider
    ).first() or IntegrationSetting(provider=provider)
    if action != "callback":
        expect_version(row.version, data["version"])
    state = profile(row, request)
    check(
        state["readable"],
        "Cannot verify existing settings. Restore the original key before changing setup.",
    )
    redirect = None
    if action in ("save", "clear"):
        check(action == "save" or state["saved"], "No saved settings to clear.")
        content = {"settings": data["settings"]}
        audit = "setup.saved" if action == "save" else "setup.cleared"
    else:
        check(state["saved"], "Save the profile first.")
        content = unseal(row)
        if provider != "gmail":
            check(connections.endpoints.matches(content.get("settings"), origin),
                  "Clear this profile before using another address.")
        session = salted_hmac(
            "gmail.session", request.session.session_key, algorithm="sha256"
        ).hexdigest()
        gmail = provider == "gmail"
        audit = "setup." + action
        content.pop("failure", None)
        try:
            if action in ("publishCustomers", "stopPublishing"):
                check(
                    provider == "inkvoice"
                    and state["verified"]
                    and content.get("monitor"),
                    "Enable Inkvoice monitoring first.",
                )
                content["monitor"]["publishCustomers"] = action == "publishCustomers"
            elif action == "roles":
                check(
                    state["verified"] and content.get("monitor"), "Enable sync first."
                )
                content["roles"] = roles
            elif action == "confirmUTC":
                check(
                    state["verified"] and content.get("monitor"), "Enable sync first."
                )
                provider_sync.confirm_utc(content, actor, reason.strip())
            elif action == "discover":
                from .discovery_jobs import configure

                check(
                    not gmail and state["verified"] and content.get("monitor"),
                    "Enable sync first.",
                )
                configure(provider, content)
            elif not gmail and action in ("enable", "pause"):
                if action == "enable":
                    check(
                        state["verified"] and not content.get("monitor"),
                        "Check access first.",
                    )
                    provider_sync.enable(
                        provider, content, actor, data["settings"].get("utc") == "on"
                    )
                else:
                    check(content.get("monitor"), "Monitoring is already paused.")
                    content.pop("monitor")
            elif action in ("enable", "pause"):
                check(
                    gmail
                    and (
                        action == "pause" or (state["verified"] and state["authorized"])
                    ),
                    "Verify Gmail access first.",
                )
                content["automation"] = actor.pk if action == "enable" else None
                mail_sync.configure(row, actor, action == "enable")
            elif action == "disconnect":
                content = {"settings": content["settings"]}
            elif gmail and action in ("connect", "switch"):
                redirect = connections.begin(content, session, state["origin"])
                if action == "switch":
                    check(state["authorized"], "Connect the original mailbox first.")
                    candidate = validate_settings(
                        "gmail", {**content["settings"], **data["settings"]}
                    )
                    content["pending"]["candidate"] = candidate
                    redirect = connections.authorization_url(
                        content["pending"], candidate["client"]
                    )
            elif gmail and action == "sync":
                check("refresh" in content, "Connect Gmail first.")
                return row, content, reason
            elif gmail and action in ("callback", "check"):
                code = None
                if action == "callback":
                    pending = content.get("pending", {})
                    response = data["settings"]
                    check(
                        isinstance(response, dict)
                        and set(response) == {"state", "code"}
                        and all(
                            isinstance(v, str) and v.isascii() and 0 < len(v) <= 4096
                            for v in response.values()
                        )
                        and pending.get("until", 0) > time.time()
                        and pending.get("session") == session
                        and pending.get("redirect_uri") == state["origin"]
                        and secrets.compare_digest(pending["state"], response["state"]),
                        "Consent expired or invalid. Start again from Integrations.",
                    )
                    code = response["code"]
                else:
                    check("refresh" in content, "Connect Gmail first.")
                # A replacement is promoted only after successful consent for the
                # same mailbox. Keep the previous grant available on any failure.
                attempt = content.copy()
                if code and pending.get("candidate"):
                    attempt["settings"] = pending["candidate"]
                _, cursor = connections.google(attempt, code)
                content = attempt
                account = mail_sync.mailbox(content)
                stream, _ = InboxStream.objects.get_or_create(
                    provider="gmail", account=account, defaults={"checkpoint": cursor}
                )
                if (
                    action == "callback"
                    and "verified" not in content
                    and not state["authorized"]
                ):
                    # Fresh consent after a local disconnect skips the disconnected interval.
                    stream.checkpoint = cursor
                    stream.save(update_fields=["checkpoint"])
                content["verified"] = timezone.now().isoformat()
            else:
                check(not gmail and action in ("connect", "check"))
                account = connections.probe(provider, content["settings"])
                if (
                    content.get("monitor")
                    and provider_sync.account_key(provider, account)
                    != content["monitor"]["account"]
                ):
                    raise connections.Unavailable(
                        "Account changed. Review the connection before resuming."
                    )
                content["verified"] = timezone.now().isoformat()
        except (connections.Unavailable, ReviewRequired) as exc:
            if action == "confirmUTC":
                raise ValidationError(
                    {
                        "detail": "Could not verify Inkvoice access. UTC and sync settings are unchanged."
                    }
                ) from None
            if action != "sync" and not (action == "callback" and state["authorized"]):
                content.pop("verified", None)
            if not gmail:
                content.pop("monitor", None)
            content["failure"] = str(exc)
            audit = "setup.failed"
        if action not in ("connect", "switch") or not gmail:
            content.pop("pending", None)
    if (
        provider == "gmail"
        and row.version
        and action in ("disconnect", "save", "clear")
    ):
        mail_sync.configure(row, actor, False, reset=True)
    return finish(request, row, content, actor, audit, reason, redirect)


@sensitive_variables()
def finish(request, row, content, actor, audit, reason, redirect):
    try:
        persist(row, content, actor, audit, reason)
    except InvalidTag:
        transaction.set_rollback(True)
        return Response(
            {"detail": "Protected storage unavailable. Nothing was saved."}, status=503
        )
    result = profile(row, request)
    if redirect:
        result["redirect"] = redirect
    return Response(result)


@sensitive_variables()
def persist(row, content, actor, audit, reason):
    row.version += 1
    nonce = os.urandom(12)
    try:
        payload = json.dumps(content).encode()
        row.sealed = nonce + cipher().encrypt(nonce, payload, binding(row))
        iv = os.urandom(12)
        protected = iv + cipher().encrypt(
            iv, reason.strip().encode(), binding(row) + b":reason"
        )
        if unseal(row) != content:
            raise InvalidTag
    except (InvalidTag, KeyError, OSError, ValueError):
        raise InvalidTag from None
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
        action=audit,
    )
