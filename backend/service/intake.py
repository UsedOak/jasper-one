"""Provisional synthetic envelope. Never register as an HTTP or mailbox adapter."""

import json
from email import policy
from email.parser import BytesParser

from django.db import connection, transaction
from django.utils.timezone import now
from files.storage import lock
from foundation.policy import can_operate
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied

from .operations import check, create, existing


class Fixture(serializers.Serializer):
    schema = serializers.ChoiceField(choices=["synthetic-v1"])
    request = serializers.UUIDField()
    title = serializers.CharField(max_length=160)
    description = serializers.CharField(max_length=4000)
    requester = serializers.CharField(max_length=150)
    category = serializers.CharField(max_length=100, required=False)
    impact = serializers.CharField(max_length=500, required=False)
    email = serializers.EmailField(max_length=254)


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError
    return dict(pairs)


@transaction.atomic
def receive(raw, actor):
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
            not msg.defects and len(parts) == 1 and len(list(msg.walk())) == 3,
            "Expected a single provisional JSON attachment.",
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
    except (ValueError, AttributeError, TypeError, RecursionError):
        check(False, "Malformed synthetic message.")
    check(
        isinstance(data, dict)
        and set(data) <= set(Fixture().fields)
        and all(isinstance(v, str) for v in data.values()),
        "Unsupported fixture fields.",
    )
    form = Fixture(data=data)
    check(form.is_valid(), "Unsupported fixture format or version.")
    fields = form.validated_data
    check(
        fields["email"].endswith(".test"),
        "Only fictional .test addresses are supported.",
    )
    intent = "synthetic:" + str(fields["request"])
    lock()
    return existing(intent, data) or create(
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
            "email": fields["email"],
            "category": fields.get("category", ""),
            "impact": fields.get("impact", ""),
            "request": str(fields["request"]),
            "schema": fields["schema"],
            "received": now().isoformat(),
        },
    )
