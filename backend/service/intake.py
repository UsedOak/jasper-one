"""Provisional synthetic envelope. Never register as an HTTP or mailbox adapter."""

import json
from email import policy
from email.parser import BytesParser
from pathlib import Path
from uuid import UUID

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection, transaction
from django.utils.timezone import now
from files import storage
from files.api import filename
from files.storage import lock
from foundation.policy import Conflict, can_operate
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied

from . import routing
from .models import Delivery
from .operations import check, create, existing


class Fixture(serializers.Serializer):
    schema = serializers.ChoiceField(choices=["synthetic-v1"])
    request = serializers.UUIDField()
    title = serializers.CharField(max_length=160)
    description = serializers.CharField(max_length=4000)
    requester = serializers.CharField(max_length=150)
    category = serializers.CharField(max_length=100, required=False)
    impact = serializers.CharField(max_length=500, required=False)
    channel = serializers.ChoiceField(
        choices=["Project", "Service", "Contact"], required=False, default="Service"
    )
    business = serializers.CharField(max_length=180, required=False)
    phone = serializers.RegexField(r"^\+?[0-9(). -]{3,39}$", required=False)
    existing = serializers.ChoiceField(choices=["Yes", "No", "Unknown"], required=False)
    onset = serializers.CharField(max_length=160, required=False)
    method = serializers.CharField(max_length=100, required=False)
    location = serializers.CharField(max_length=240, required=False)
    availability = serializers.CharField(max_length=300, required=False)
    email = serializers.EmailField(max_length=254)


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError
    return dict(pairs)


@transaction.atomic
def receive(raw, actor, *, delivery=None, verified=False, qualified=False):
    if not can_operate(actor):
        raise PermissionDenied()
    with connection.cursor() as cur:
        cur.execute("SHOW data_directory")
        path = cur.fetchone()[0]
    if not (
        path.startswith("/tmp/pg_virtualenv.") and path.endswith("/data/18/regress")
    ):
        raise PermissionDenied()
    check(
        isinstance(raw, bytes) and len(raw) <= 65536, "Invalid synthetic message size."
    )
    try:
        msg = BytesParser(policy=policy.default).parsebytes(raw)
        parts = list(msg.iter_attachments())
        check(
            msg.get_content_type() == "multipart/mixed"
            and msg.get_payload(0).get_content_type() == "text/plain",
            "Unsupported synthetic envelope.",
        )
        check(
            not msg.defects
            and 1 <= len(parts) <= 4
            and len(list(msg.walk())) == len(parts) + 2,
            "Expected a JSON request and up to three supporting files.",
        )
        item = parts[0]
        check(
            item.get_filename() == "service-request.json"
            and item.get_content_type() == "application/json",
            "Unsupported synthetic attachment.",
        )
        data = json.loads(
            item.get_payload(decode=True).decode("utf-8"), object_pairs_hook=unique
        )
        check(
            not any(part.defects for part in msg.walk()) and item.is_attachment(),
            "Malformed synthetic attachment.",
        )
    except (IndexError, ValueError, AttributeError, TypeError, RecursionError):
        check(False, "Malformed synthetic message.")
    check(
        isinstance(data, dict)
        and set(data) <= set(Fixture().fields)
        and all(isinstance(v, str) for v in data.values()),
        "Unsupported fixture fields.",
    )
    supporting = []
    if len(parts) > 1:
        root = Path(settings.JASPER_STORAGE).resolve()
        check(
            root.is_relative_to("/tmp") and root.name.startswith("jo-fixture-"),
            "Use disposable fixture storage.",
        )
        for part in parts[1:]:
            name = filename(part.get_filename())
            kind = storage.kind_of(name)
            mime = {
                "JPEG": "image/jpeg",
                "PNG": "image/png",
                "PDF": "application/pdf",
                "TXT": "text/plain",
            }
            check(
                part.is_attachment()
                and mime.get(kind) == part.get_content_type()
                and len(name) <= 100,
                "Unsupported supporting file.",
            )
            payload = part.get_payload(decode=True)
            check(payload and not part.defects, "Invalid file encoding.")
            supporting.append(
                (name, storage.inspect(SimpleUploadedFile(name, payload), name))
            )
    form = Fixture(data=data)
    check(form.is_valid(), "Unsupported fixture format or version.")
    fields = form.validated_data
    if fields.get("phone"):
        check(
            3 <= sum(c.isdigit() for c in fields["phone"]) <= 15,
            "Invalid synthetic phone.",
        )
    check(
        fields["email"].endswith(".test"),
        "Only fictional .test addresses are supported.",
    )
    if supporting:
        data["attachments"] = [
            (name, storage.sha(content[0])) for name, content in supporting
        ]
    intent = "synthetic:" + str(fields["request"])
    lock()
    check(delivery is None or isinstance(delivery, UUID), "Invalid delivery identity.")
    message = delivery or fields["request"]
    previous = existing(intent, data)
    seen = Delivery.objects.filter(source="synthetic", message=message).first()
    if seen and (not previous or previous.pk != seen.record_id):
        raise Conflict("This delivery already identifies a different request.")
    if previous:
        if not seen:
            Delivery.objects.create(
                record=previous, source="synthetic", message=message
            )
        return previous
    customer = None
    review = "Unverified submission. Review before routing."
    if verified is True:
        if fields["channel"] == "Contact" and qualified is not True:
            review = "Confirm that this general contact is a sales inquiry."
        else:
            customer, review = routing.candidates(fields)
    row = create(
        "intake",
        actor,
        intent,
        data,
        source="Synthetic email",
        status="Needs review",
        title=fields["title"],
        description=fields["description"],
        requester=fields["requester"],
        details={
            **{k: fields[k] for k in routing.CONTEXT if k in fields},
            "email": fields["email"],
            "channel": fields["channel"],
            "review": review,
            "attachments": [name for name, _ in supporting],
            "heldFiles": [
                str(storage.publish(*content).identity) for _, content in supporting
            ],
            "verifiedFixture": verified is True,
            "delivery": str(message),
            "request": str(fields["request"]),
            "schema": fields["schema"],
            "received": now().isoformat(),
        },
    )
    Delivery.objects.create(record=row, source="synthetic", message=message)
    if not review:
        routing.route(
            row,
            actor,
            customer or routing.prospect(fields, actor),
            "Verified synthetic website inquiry",
        )
    return row
