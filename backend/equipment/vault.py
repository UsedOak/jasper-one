from foundation.ledger import record_history
"""Equipment configuration vault. The database never receives plaintext configuration bytes."""

import base64
import hashlib
import json
import os
import re
from collections import Counter
from datetime import timedelta
from pathlib import Path

from core.models import Attempt
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from customers.api import BusinessAccess
from django.contrib.auth.hashers import check_password
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404 as get
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.utils.http import content_disposition_header
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from files.storage import lock
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import JSONParser
from rest_framework.response import Response

from .api import current, editable, record, uid, words
from .models import Asset, Backup, Event


def cipher():
    key = (Path(os.environ["CREDENTIALS_DIRECTORY"]) / "vault.key").read_bytes()
    if len(key) != 32:
        raise ValueError("Invalid key")
    return AESGCM(key)


def context(b):
    return f"jo1:{b.id}:{b.asset_id}:{b.customer_id}:{b.location_id}:{b.revision}:{b.actor_id}".encode()


@sensitive_variables()
def unpack(b):
    data = bytes(b.encrypted)
    clear = cipher().decrypt(data[:12], data[12:], context(b))
    meta, data = clear.split(b"\n", 1)
    meta = json.loads(meta)
    if hashlib.sha256(data).hexdigest() != meta["sha256"]:
        raise ValueError("Digest mismatch")
    return meta, data


def compare(left, right):
    result = {"identical": left == right, "bytesChanged": len(right) - len(left)}
    # Never return line content, parsed vendor data, values or snippets.
    if max(len(left), len(right)) <= 256 * 1024 and b"\0" not in left + right:
        try:
            a, b = [Counter(x.decode("utf8").splitlines()) for x in (left, right)]
            result.update(removed=(a - b).total(), added=(b - a).total())
        except UnicodeError:
            pass
    return result


@sensitive_post_parameters()
@api_view(["POST"])
@permission_classes([BusinessAccess])
@parser_classes([JSONParser])
@transaction.atomic
@sensitive_variables()
def vault(request):
    d = request.data
    if not isinstance(d, dict):
        raise ValidationError("Expected an object.")
    actor = request.user
    a = get(Asset, pk=uid(d.get("id")))
    action = words(d, "action", 20, True)

    def log(event, **changes):
        record_history(Event,
            actor=actor,
            asset=a,
            customer=a.customer,
            location=a.location,
            action=event,
            changes=changes,
        )

    now = timezone.now()
    if action == "unlock":
        bucket = salted_hmac(
            "equipment.vault", str(actor.pk), algorithm="sha256"
        ).hexdigest()
        counter, _ = Attempt.objects.select_for_update().get_or_create(
            bucket=bucket, defaults={"start": now}
        )
        if counter.start <= now - timedelta(minutes=10):
            counter.start, counter.failures = now, 0
        if counter.failures >= 5:
            return Response({"detail": "Try again in ten minutes."}, status=429)
        password = d.get("password")
        if (
            not isinstance(password, str)
            or not 0 < len(password) <= 1024
            or not check_password(password, actor.password)
        ):
            counter.failures += 1
            counter.save()
            log("Vault unlock denied")
            return Response({"detail": "Password verification failed."}, status=403)
        counter.delete()
        request.session["vault"] = [str(a.id), now.timestamp()]
        log("Vault unlocked")
        return Response({"seconds": 180})
    from foundation.policy import unlocked
    if not unlocked(request.session, a.id, now):
        log("Vault access denied")
        return Response({"detail": "Verify your password again."}, status=403)
    if action=="project":
        from projects.api import pin
        pin(actor,a,get(Backup,asset=a,pk=uid(d.get("backup"))),d,request.session)
        log("Configuration associated")
        return Response({})
    if action == "lock":
        request.session.pop("vault", None)
        log("Vault locked")
        return Response({})
    rows = Backup.objects.filter(asset=a).order_by("-revision")
    try:
        if action == "upload":
            lock()
            a.refresh_from_db()
            current(a, d)
            editable(a)
            latest = rows.first()
            if latest:
                unpack(latest)  # Refuse to append under a different or damaged key.
            raw = base64.b64decode(words(d, "content", 11200000, True), validate=True)
            if not 0 < len(raw) <= 8 * 1024 * 1024:
                raise ValidationError("Choose a non-empty configuration up to 8 MiB.")
            name = words(d, "filename", 160, True)
            if re.search(r"[/\\\x00-\x1f\x7f]", name) or name in (".", ".."):
                raise ValidationError("Invalid filename.")
            meta = dict(
                filename=name,
                notes=words(d, "notes", 1500, True),
                compatibility=words(d, "compatibility", 300, True),
                sha256=hashlib.sha256(raw).hexdigest(),
                size=len(raw),
            )
            b = Backup(
                asset=a,
                customer=a.customer,
                location=a.location,
                actor=actor,
                revision=latest.revision + 1 if latest else 1,
            )
            nonce = os.urandom(12)
            b.encrypted = nonce + cipher().encrypt(
                nonce, json.dumps(meta).encode() + b"\n" + raw, context(b)
            )
            b.save()
            record(actor, a, "Configuration stored", revision=b.revision)
            return Response({"version": a.version})
        if action == "history":
            result = []
            for b in rows.select_related("customer", "location", "actor").iterator(
                chunk_size=1
            ):
                meta, _ = unpack(b)
                result.append(
                    dict(
                        meta,
                        projects=list(b.configuration_set.filter(deployment__project__customer=a.customer).values_list("deployment__project__name",flat=True)),
                        id=b.pk,
                        revision=b.revision,
                        at=b.created,
                        actor=b.actor.username,
                        owner=b.customer.name,
                        site=b.location.name if b.location else "",
                    )
                )
            log("Configuration history viewed")
            return Response({"items": result})
        b = get(rows, pk=uid(d.get("backup")))
        meta, data = unpack(b)
        if action == "download":
            log("Configuration downloaded", revision=b.revision)
            response = HttpResponse(data, content_type="application/octet-stream")
            response["Content-Disposition"] = content_disposition_header(
                True, meta["filename"]
            )
            return response
        if action == "compare":
            other = get(rows, pk=uid(d.get("other")))
            log("Configurations compared", left=b.revision, right=other.revision)
            return Response(compare(data, unpack(other)[1]))
        raise ValidationError("Unknown vault action.")
    except (InvalidTag, ValueError, KeyError, OSError):
        log("Vault verification failed")
        return Response(
            {
                "detail": "Cannot verify configuration or key. Check storage and backup integrity."
            },
            status=422,
        )
