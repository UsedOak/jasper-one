"""Recheck bound website scopes after provider reads. No provider writes or HTTP issuer."""

import logging
from base64 import b64decode
from datetime import datetime

from cryptography.exceptions import InvalidTag
from customers.api import audit
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import F
from django.utils.timezone import now
from files.storage import lock
from foundation.policy import is_owner
from rest_framework.exceptions import PermissionDenied, ValidationError

from . import kickoff, provider_sync
from .inbox import digest, reveal
from .models import InboxItem, ProviderLink, WebsiteGate

PURPOSES = ("quote", "deposit", "agreement")


def observations(gate, scope):
    """Require the exact three active assignments, down to the designated invoice."""
    result = {}
    for purpose, stream, field in (
        ("quote", gate.billing, "quote"),
        ("deposit", gate.billing, "deposit"),
        ("agreement", gate.signing, "submission"),
    ):
        key = scope[field]
        kind = provider_sync.PURPOSES[purpose]
        link = (
            ProviderLink.objects.select_related("binding", "snapshot")
            .filter(
                stream=stream,
                subject="opportunity",
                target=gate.opportunity_id,
                identity=digest(f"{kind}:{key}"),
                active=True,
                problem="",
                checked__gte=now() - kickoff.FRESH,
                checked__lte=now(),
                snapshot__isnull=False,
                lease__isnull=True,
            )
            .first()
        )
        if not link:
            continue
        data = provider_sync.binding(link)
        evidence = reveal(link.snapshot, link.snapshot.original)
        if (
            data["purpose"] != purpose
            or data["key"] != key
            or not provider_sync.valid_target(link, data)
            or link.snapshot.stream_id != stream.pk
            or evidence["binding"] != str(link.binding_id)
        ):
            return {}
        result[purpose] = (link, evidence["facts"])
    return result


def qualification(gate, purpose, link):
    # Only an independent verifier can supply consent, effective times, allocation
    # provenance and signed bytes. Current issuers exist in isolated tests only.
    thread = f"authority:{gate.pk}:{purpose}"
    item = (
        InboxItem.objects.filter(
            stream=link.stream,
            thread=digest(thread),
            kind="Qualification",
            status="Archived",
        )
        .order_by("-created", "-pk")
        .first()
    )
    if item:
        proof = reveal(item, item.original)
        if proof["snapshot"] == str(link.snapshot_id) and proof["gate"] == str(gate.pk):
            return proof
    return {}


def normalize(gate, rows):
    facts = {}
    files = (None, None)
    for purpose in rows:
        link, row = rows[purpose]
        proof = qualification(gate, purpose, link)
        roles = tuple(tuple(pair) for pair in proof.get("parties", []))
        if purpose == "agreement" and (
            set(row["signers"]) != {party for _, party in roles}
            or any(state != "completed" for state in row["signers"].values())
        ):
            roles = ()
        facts[purpose] = kickoff.Fact(
            str(link.stream.account),
            provider_sync.binding(link)["key"],
            datetime.fromisoformat(row["created"]),
            proof.get("scope", ""),
            row["state"],
            datetime.fromisoformat(proof["at"]) if proof else None,
            customer_ref=row.get("customer", ""),
            revision=row.get("revision", ""),
            currency="USD",
            cents=row.get("total", 0),
            applied=tuple(row.get("applied", {}).items())
            if proof.get("allocated") is True
            else (),
            parties=roles,
            authenticated=bool(proof),
            precise=bool(proof),
            customer_accepted=proof.get("accepted") is True,
        )
        if purpose == "agreement":
            files = tuple(
                b64decode(proof[k], validate=True) if proof.get(k) else None
                for k in ("signed", "audit")
            )
    return facts, files


def advance(gate, actor, stage):
    opportunity = gate.opportunity
    old = opportunity.stage
    opportunity.stage = stage
    opportunity.save(update_fields=["stage"])
    audit(
        opportunity.customer,
        actor,
        opportunity.pk,
        "Opportunity updated",
        {"stage": [old, stage]},
        "Synthetic project kickoff"
        if "synthetic" in reveal(gate, gate.binding, "scope")
        else "Verified website workflow evidence",
    )


def stop(gate, actor, reason):
    before, gate.state = gate.state, reason
    kickoff.hold(gate, actor)
    gate.observed = now()
    if before != reason:
        kickoff.save(gate, actor, before)
    else:
        gate.version += 1
        gate.save(update_fields=["observed", "version"])


@transaction.atomic
def process(pk):
    lock()
    gate = WebsiteGate.objects.select_for_update().get(pk=pk)
    configs = [provider_sync.configuration(name) for name in ("inkvoice", "docuseal")]
    actor = next((cfg[2] for cfg in configs if cfg), None)
    if not actor:
        actor = User.objects.filter(is_superuser=True, is_active=True).first()
    if not is_owner(actor):
        return
    if any(
        not cfg or cfg[1].pk != stream or cfg[2].pk != actor.pk
        for cfg, stream in zip(configs, (gate.billing_id, gate.signing_id), strict=True)
    ):
        stop(gate, actor, "Review provider access")
        return
    try:
        kickoff.check_actor(actor, gate.opportunity)
        scope = reveal(gate, gate.binding, "scope")
        if scope["customer"] != str(
            gate.opportunity.customer_id
        ) or gate.opportunity.stage in ("Lost", "Deferred"):
            stop(gate, actor, "Review opportunity or customer")
            return
        if "synthetic" in scope:
            from . import synthetic_kickoff

            try:
                with transaction.atomic():
                    synthetic_kickoff.process(gate, actor, scope["synthetic"])
            except (
                ValidationError,
                ValueError,
                KeyError,
                TypeError,
                OSError,
                InvalidTag,
                PermissionDenied,
            ):
                gate.refresh_from_db()
                stop(
                    gate, actor, "Review synthetic project setup and protected evidence"
                )
            return
        rows = observations(gate, scope)
        by_purpose, files = normalize(gate, rows)
    except (PermissionDenied, InvalidTag, ValueError, KeyError, TypeError, OSError):
        stop(gate, actor, "Review protected website evidence")
        return
    if (
        not gate.signal_id
        and gate.opportunity.stage == "Quote Sent"
        and "quote" in by_purpose
        and kickoff.verified_quote(gate, scope, by_purpose["quote"])
    ):
        advance(gate, actor, "Agreement Pending")
    if len(by_purpose) != len(PURPOSES):
        stop(gate, actor, "Refresh the assigned quote, deposit and agreement")
        return
    facts = tuple(by_purpose[p] for p in PURPOSES)
    _, eligible = kickoff.assess(gate, scope, facts, *files)
    if (
        eligible
        and not gate.signal_id
        and gate.opportunity.stage == "Agreement Pending"
    ):
        advance(gate, actor, "Accepted")
    kickoff.reconcile(
        pk,
        actor,
        gate.version,
        facts,
        *files,
        observed=min(link.checked for link, _ in rows.values()),
    )


def tick():
    # Oldest observation first. A failed gate must not starve other customers.
    ids = WebsiteGate.objects.order_by(
        F("observed").asc(nulls_first=True), "pk"
    ).values_list("pk", flat=True)[:12]
    for pk in list(ids):
        try:
            process(pk)
        except Exception:  # noqa: BLE001 - no protected data in worker logs
            logging.getLogger(__name__).error(
                "Website reconciliation failed. Check protected evidence."
            )
