"""Read-only development monitoring. Provider observations never confer authority."""

from foundation.policy import justified
import logging
import re
import time
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from cryptography.exceptions import InvalidTag
from customers.models import Opportunity
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Max
from django.shortcuts import get_object_or_404
from django.utils.timezone import now
from django.views.decorators.debug import sensitive_variables
from files.storage import lock
from foundation.policy import (
    BusinessAccess,
    Conflict,
    can_operate,
    expect_version,
    is_owner,
    require_new_business,
)
from projects.models import Project
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from service.models import Record

from . import agreement_titles, connections, evidence_trial
from .accounts import locked
from .inbox import digest, reveal, store
from .models import (
    InboxItem,
    InboxStream,
    IntegrationSetting,
    ProviderLink,
    WebsiteGate,
)
from .provider_contracts import ReviewRequired
from .provider_reads import cents, validate

# Payments are verified children of Inkvoice invoices, never independent links.
RESOURCES = {
    "quote": ("inkvoice", ("quote",)),
    "invoice": ("inkvoice", ("invoice", "deposit", "balance")),
    "submission": ("docuseal", ("agreement", "coverage")),
}
PURPOSES = {
    purpose: kind for kind, (_, options) in RESOURCES.items() for purpose in options
}


def allowed(provider, kind):
    source, options = RESOURCES.get(kind, (None, ()))
    return options if provider == source else ()


DEFAULT_ROLES = ("Buyer", "Customer", "Client", "Signer")

CLOSED = {
    "paid",
    "voided",
    "complete",
    "converted",
    "rejected",
    "expired",
    "declined",
    "completed",
    "archived",
}
STALE = "Review the customer, scope or record restriction before resuming."
IDENTITY = "Provider account changed. Check access in Administration."


def account_key(provider, account):
    # A numeric user ID can identify unrelated tenants on two different servers.
    sites = connections.endpoints.configured()
    host = connections.endpoints.approved(sites, provider)
    if not host:
        raise connections.Unavailable("Provider address required.")
    namespace = "development" if sites.get("legacy", {}).get(provider) == host else "site:" + host
    return str(UUID(digest(f"{namespace}:{provider}:{account}")[:32]))


def enable(provider, payload, actor, utc):
    account = account_key(provider, connections.probe(provider, payload["settings"]))
    stream, _ = InboxStream.objects.get_or_create(
        provider=provider, account=account, defaults={"activation": now()}
    )
    validate(stream.eligible_from)
    payload["monitor"] = {
        "actor": actor.pk,
        "account": account,
        "utc": utc,
        "stream": str(stream.pk),
        "since": stream.eligible_from.isoformat(),
    }


TIMEZONE = "Provider timezone is unverified. Review the UTC setting."
LEGACY_MISSING = (
    "Endpoint unavailable. Check the provider version or mailbox history window."
)


def confirm_utc(payload, actor, reason):
    from .models import DiscoveryScan

    monitor = payload["monitor"]
    check(not monitor.get("utc"), "UTC already confirmed.")
    stream = InboxStream.objects.get(
        pk=monitor["stream"], account=monitor["account"], provider="inkvoice"
    )
    check(
        account_key("inkvoice", connections.probe("inkvoice", payload["settings"]))
        == str(stream.account),
        IDENTITY,
    )
    lock()
    monitor["utc"] = True
    for job in ProviderLink.objects.select_for_update().filter(
        stream=stream, active=True, problem=TIMEZONE, due=None, lease=None
    ):
        job.due = now()
        job.failures = 0
        job.version += 1
        job.save(update_fields=["due", "failures", "version"])
        note(job, actor, "refresh", reason)
    if monitor.get("discovery"):
        DiscoveryScan.objects.filter(
            stream=stream, problem=TIMEZONE, lease=None, failures=0
        ).update(due=now())


def health(payload):
    from .discovery_jobs import health as discovery_health
    from .models import BillingSync

    monitor = payload.get("monitor")
    if not monitor:
        return None
    jobs = ProviderLink.objects.filter(stream_id=monitor["stream"], active=True)
    billing = BillingSync.objects.filter(stream_id=monitor["stream"]).exclude(problem="")
    return {
        "unreachable": any(group.filter(problem="Provider connection failed.").exists() for group in (jobs, billing)),
        "billingIssues": billing.count(),
        "since": monitor["since"],
        "utc": monitor.get("utc", False),
        "discovery": discovery_health(monitor),
        "count": jobs.count(),
        "issues": jobs.exclude(problem="").count(),
        "checked": jobs.aggregate(last=Max("checked"))["last"],
    }


def configuration(provider):
    from .integrations import unseal

    row = IntegrationSetting.objects.filter(provider=provider).first()
    if not row:
        return None
    try:
        payload = unseal(row)
    except (InvalidTag, OSError, ValueError):
        return None
    if not connections.endpoints.matches(payload.get("settings"), connections.endpoints.origin(provider)):
        return None
    monitor = payload.get("monitor")
    if not monitor or not payload.get("verified"):
        return None
    stream = InboxStream.objects.filter(
        pk=monitor["stream"],
        provider=provider,
        account=monitor["account"],
        activation__isnull=False,
    ).first()
    actor = User.objects.filter(pk=monitor["actor"]).first()
    if not stream or not is_owner(actor):
        return None
    return row, stream, actor, payload


def subject(name, key):
    if name == "opportunity":
        return get_object_or_404(Opportunity, pk=key)
    if name == "project":
        return get_object_or_404(Project, pk=key)
    if name in ("order", "ticket"):
        return get_object_or_404(Record, pk=key, kind=name)
    raise ValidationError("Unknown workspace.")


def scope(record):
    if record.archived or not record.customer_id:
        raise PermissionDenied()
    require_new_business(record.customer)
    if (
        isinstance(record, Record)
        and record.ticket_id
        and (record.ticket.archived or record.ticket.customer_id != record.customer_id)
    ):
        raise PermissionDenied()
    if isinstance(record, Project):
        return digest(record.details.get("scope", ""))
    if isinstance(record, Record):
        return str(record.revision)
    return ""


def binding(job):
    return reveal(job.binding, job.binding.original)


def report_targets(links):
    """Load the same scope dependencies as subject() for a bounded read batch."""
    targets = {}
    for name, model in (("opportunity", Opportunity), ("project", Project),
                        ("order", Record), ("ticket", Record)):
        keys = {job.target for job in links if job.subject == name}
        if not keys:
            continue
        rows = model.objects.filter(pk__in=keys).select_related("customer__retirement")
        if model is Record:
            rows = rows.filter(kind=name).select_related("ticket")
        for row in rows:
            targets[(name, row.pk)] = row
    return targets


def valid_target(job, data, *, targets=None):
    from django.http import Http404

    try:
        record = (subject(job.subject, job.target) if targets is None
                  else targets.get((job.subject, job.target)))
        if record is None:
            return False
        return (
            str(record.customer_id) == data["customer"]
            and scope(record) == data["scope"]
            and data["subject"] == job.subject
            and data["target"] == str(job.target)
            and job.binding.stream_id == job.stream_id
            and data["purpose"] in allowed(job.stream.provider, data["kind"])
        )
    except (PermissionDenied, Http404):
        return False


def note(job, actor, action, reason, **extra):
    return store(
        job.stream,
        actor,
        f"link:{job.pk}:{job.version}",
        str(job.pk),
        "Document type" if action == "classify" else "Provider change",
        {"summary": action, "reason": reason, "binding": str(job.binding_id), **extra},
        "Archived",
        source_action=action,
    )


def check(ok, message="Check the provider link fields."):
    if not ok:
        raise ValidationError({"detail": message})


def add(record, name, data, actor, reason):
    purpose = data["purpose"]
    check(isinstance(purpose, str) and purpose in PURPOSES)
    kind = PURPOSES[purpose]
    provider = RESOURCES[kind][0]
    key = data["key"]
    pattern = (
        r"[1-9][0-9]{0,18}"
        if provider == "docuseal"
        else r"(?:[a-f0-9]{32}|[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12})"
    )
    check(
        isinstance(key, str) and re.fullmatch(pattern, key),
        "Use the provider record ID only. URLs and document numbers are unsupported.",
    )
    cfg = configuration(provider)
    check(cfg, "Administrator must enable development sync first.")
    stream = cfg[1]
    check(
        data.get("stream", str(stream.pk)) == str(stream.pk),
        "Provider changed. Reload discovery.",
    )
    identity = digest(kind + ":" + key)
    existing = ProviderLink.objects.filter(
        stream=stream, identity=identity, active=True
    ).first()
    if existing:
        if (
            existing.subject == name
            and existing.target == record.pk
            and binding(existing)["purpose"] == purpose
        ):
            return
        raise Conflict(
            "Already linked. Review the existing assignment before changing it."
        )
    job = ProviderLink(
        stream=stream, identity=identity, subject=name, target=record.pk, due=now()
    )
    job.binding = store(
        stream,
        actor,
        "link:" + str(job.pk),
        str(job.pk),
        "Provider binding",
        {
            "summary": "Discovered development link"
            if data.get("evidence")
            else "Explicit development link",
            "evidence": data.get("evidence"),
            "automatic": data.get("automatic", False),
            "category": data.get("category", "auto"),
            "title": data.get("title", ""),
            "key": key,
            "purpose": purpose,
            "kind": kind,
            "customer": str(record.customer_id),
            "subject": name,
            "target": str(record.pk),
            "scope": scope(record),
            "reason": reason,
        },
        "Archived",
        source_action="linked",
    )
    job.save(force_insert=True)


def history(job):
    items = InboxItem.objects.filter(
        stream=job.stream,
        thread=digest(str(job.pk)),
        kind__in=["Provider change", "Document type"],
    ).order_by("-created")[:10]
    result = []
    for item in items:
        payload = reveal(item, item.original)
        if payload["binding"] != str(job.binding_id):
            raise InvalidTag
        facts = payload.get("facts", {})
        result.append(
            {
                "at": item.created,
                "action": payload["summary"],
                "state": facts.get("state"),
                "detail": agreement_titles.TYPES.get(
                    payload.get("category"), "Automatic classification"
                )
                if payload["summary"] == "classify"
                else facts.get("detail"),
            }
        )
    return result


def present(job, enabled, *, compact=False):
    data = binding(job)
    current = (
        reveal(job.snapshot, job.snapshot.original)["facts"]
        if job.snapshot_id
        else None
    )
    supported = job.stream_id in enabled
    valid = valid_target(job, data)
    problem = job.problem if valid else STALE
    if problem == LEGACY_MISSING:
        problem = f"{job.stream.provider.title()} returned 404. Check access and whether the linked record still exists."
    if not valid:
        current = None
    stale = not job.checked or job.checked < now() - timedelta(
        minutes=35 if current and current["state"] in CLOSED else 5
    )
    if compact:
        if not valid:
            return {"valid": False}
        row = {
            "id": job.pk,
            "valid": True,
            "purpose": data["purpose"],
            "enabled": supported,
            "checked": job.checked,
            "stale": stale or bool(job.checked and job.checked > now()),
            "problem": bool(problem),
            "busy": bool(job.lease and job.due and job.due > now()),
        }
        if data["kind"] == "submission":
            row["group"] = agreement_titles.display(job, data, current)["group"]
        if (
            current
            and supported
            and job.checked
            and not row["stale"]
            and not problem
            and not row["busy"]
        ):
            row["state"] = current["state"]
            if data["kind"] in ("invoice", "quote"):
                total = current.get("total")
                if total is not None:
                    row["total"] = total
                    if data["kind"] == "invoice" and "applied" in current:
                        paid = sum(current["applied"].values())
                        if 0 <= paid <= total:
                            row.update(credited=paid, remaining=total - paid)
                        else:
                            row["problem"] = True
        return row
    return {
        "id": job.pk,
        "version": job.version,
        "provider": job.stream.provider,
        "kind": data["kind"],
        "payments": [
            f"USD {amount / 100:,.2f}" for amount in current["applied"].values()
        ]
        if current and data["kind"] == "invoice" and "applied" in current
        else None,
        "purpose": data["purpose"]
        if data["purpose"] in allowed(job.stream.provider, data["kind"])
        else None,
        "key": data["key"] if valid else "Restricted link",
        "title": data.get("title", "") if valid else "",
        **(agreement_titles.display(job, data, current) if valid else {}),
        "valid": valid,
        "nameWarning": bool(current and current.get("nameWarning")),
        "history": history(job) if valid else [],
        "checked": job.checked,
        "active": job.active,
        "enabled": supported,
        "stale": stale or not supported or bool(problem),
        "problem": problem,
        "state": current["state"] if current else None,
        "detail": current["detail"] if current else "",
        "due": job.due if supported else None,
        "busy": bool(job.lease and job.due and job.due > now()),
    }


@api_view(["GET", "POST"])
@permission_classes([BusinessAccess])
@transaction.atomic
@sensitive_variables()
def links(request, name, key):
    from . import synthetic_kickoff
    from .discovery_jobs import choices, resolve

    with_write = request.method == "POST"
    if with_write:
        actor = locked(request).user
        if not can_operate(actor):
            raise PermissionDenied()
        lock()
    discovery = [
        cfg[1].pk
        for provider in connections.PROVIDERS
        if (cfg := configuration(provider)) and cfg[3]["monitor"].get("discovery")
    ]
    record = subject(name, key)
    compact = (
        not with_write
        and name == "opportunity"
        and request.query_params.get("view") == "readiness"
    )
    try:
        scope(record)
    except PermissionDenied:
        if compact:
            raise
        discovery = []
    rows = ProviderLink.objects.filter(subject=name, target=key).select_related(
        "binding", "snapshot"
    )
    if with_write:
        data = justified(request.user, request.data)
        check(isinstance(data, dict))
        starting = data.get("action") == "synthetic"
        reviewing = data.get("action") == "review"
        adding = reviewing or data.get("action") == "link"
        check(
            set(data)
            == {
                "action",
                "reason",
                "version",
                *(
                    ["category"]
                    if data.get("action") == "classify"
                    or (reviewing and "category" in data)
                    else []
                ),
                *(
                    ["revision", *(["template"] if "template" in data else [])]
                    if starting
                    else ["purpose", "candidate"]
                    if reviewing
                    else ["purpose", "key"]
                    if adding
                    else ["id", "revision"]
                ),
            }
        )
        expect_version(
            record.customer.version if name == "opportunity" else record.version,
            data["version"],
        )
        reason = data["reason"]
        check(
            isinstance(reason, str)
            and reason.strip()
            and reason.isprintable()
            and len(reason) <= 240,
            "Enter a short reason.",
        )
        if starting:
            scope(record)
            synthetic_kickoff.enable(
                record, actor, data["revision"], reason.strip(), data.get("template")
            )
        elif adding:
            scope(record)
            if reviewing:
                try:
                    token = UUID(str(data["candidate"]))
                except ValueError:
                    raise ValidationError("Invalid discovery.") from None
                check(isinstance(data["purpose"], str))
                evidence = resolve(discovery, token, data["purpose"])
                if "category" in data:
                    check(
                        evidence["kind"] == "submission"
                        and isinstance(data["category"], str)
                        and data["category"] in (*agreement_titles.TYPES, "auto")
                    )
                data = {
                    "purpose": data["purpose"],
                    "key": evidence["key"],
                    "category": data.get("category", "auto"),
                    "evidence": str(token),
                    "stream": evidence["stream"],
                    "title": evidence["summary"],
                }
            add(record, name, data, actor, reason.strip())
        else:
            check(data["action"] in ("refresh", "unlink", "classify"))
            try:
                pk = UUID(str(data["id"]))
            except ValueError:
                raise ValidationError("Invalid link.") from None
            job = get_object_or_404(
                rows.select_for_update(of=("self",)), pk=pk, active=True
            )
            expect_version(job.version, data["revision"])
            classifying = data["action"] == "classify"
            if classifying:
                check(
                    job.stream.provider == "docuseal"
                    and valid_target(job, binding(job))
                )
                check(
                    isinstance(data["category"], str)
                    and data["category"] in (*agreement_titles.TYPES, "auto")
                )
                if job.lease and job.due and job.due > now():
                    raise Conflict("A check is already running.")
            elif data["action"] == "refresh":
                cfg = configuration(job.stream.provider)
                check(
                    cfg
                    and cfg[1].pk == job.stream_id
                    and valid_target(job, binding(job)),
                    "Review the provider connection and workspace first.",
                )
                if job.lease and job.due > now():
                    raise Conflict("A check is already running.")
                if job.failures and job.due and job.due > now():
                    raise Conflict("Wait for the scheduled retry.")
                job.due = now()
                job.failures = 0
            else:
                job.active = False
                job.due = None
            job.lease = None
            job.version += 1
            job.save(update_fields=["active", "due", "lease", "version", "failures"])
            note(
                job,
                actor,
                data["action"],
                reason.strip(),
                **({"category": data["category"]} if classifying else {}),
            )
    enabled = {
        cfg[1].pk: provider
        for provider in connections.PROVIDERS
        if (cfg := configuration(provider))
    }
    try:
        available = list(
            rows.filter(active=True)
            .select_related("stream")
            .order_by("binding__created")
        )
        templates = None
        workflow = trial = activation = project = customer_version = None
        items = [present(j, enabled, compact=compact) for j in available]
        if name == "opportunity" and items and all(item["valid"] for item in items):
            from .kickoff import FRESH, READY, RELEASED, SYNTHETIC

            proof = {}
            trial = evidence_trial.progress(record, available, enabled, proof=proof)

            gate = WebsiteGate.objects.filter(opportunity=record).first()
            if not gate:
                activation = synthetic_kickoff.token(record, proof)
                if activation and "job" in proof["base"]:
                    templates = synthetic_kickoff.choices(proof["base"])
                    if not templates:
                        activation = None
            if gate and reveal(gate, gate.binding, "scope")["customer"] == str(
                record.customer_id
            ):
                workflow = gate.state
                settings = reveal(gate, gate.binding, "scope").get("synthetic")
                if settings:
                    customer_version = record.customer.version
                    for item in items:
                        if str(item["id"]) == settings["baseline"]["invoice"]:
                            item["purpose"] = "deposit"
                    if (
                        gate.signal_id
                        and gate.signal.project.customer_id == record.customer_id
                    ):
                        project = gate.signal.project_id
                if (
                    settings
                    and gate.signal_id
                    and proof.get("restored")
                    and synthetic_kickoff.current(gate, proof)
                ):
                    trial = "Original evidence restored and reviewed."
                    proof["passed"] = True
                if workflow in (READY, RELEASED, SYNTHETIC) and (
                    not gate.observed
                    or gate.observed < now() - FRESH
                    or gate.billing_id not in enabled
                    or gate.signing_id not in enabled
                    or (settings and not proof.get("passed"))
                    or any(
                        item["stale"]
                        for item in items
                        if not settings or item["purpose"] != "balance"
                    )
                ):
                    workflow = "Refresh workflow evidence"
        if compact:
            # Preserve navigation independently of the current evidence. Never
            # select an arbitrary project or expose a reassigned link.
            projects = list(
                Project.objects.filter(
                    origin=record, customer_id=record.customer_id, archived=False
                ).values("id", "status")[:2]
            )
            invalid = any(not item["valid"] for item in items)
            return Response(
                {
                    "items": [item for item in items if item["valid"]],
                    "review": invalid or len(projects) > 1,
                    "workflow": workflow,
                    "trial": trial,
                    "eligibleForTest": bool(activation),
                    "project": projects[0] if len(projects) == 1 else None,
                    "testOnly": evidence_trial.fixture(record) or bool(project),
                },
                headers={"Cache-Control": "private, no-store"},
            )
        return Response(
            {
                "items": items,
                "workflow": workflow,
                "trial": trial,
                "activation": activation,
                "templates": templates,
                "syntheticProject": project,
                "customerVersion": customer_version,
                "providers": list(enabled.values()),
                "discovery": [enabled[k] for k in discovery if k in enabled],
                "candidates": choices(discovery) if discovery else [],
            }
        )
    except (InvalidTag, OSError, ValueError):
        transaction.set_rollback(True)
        return Response({"detail": "Protected evidence unavailable."}, status=503)


class InkvoiceClock:
    """Check the published server contract only when a naive SQLite timestamp occurs."""

    def __init__(self, confirmed):
        self.verified = True if confirmed else None

    def __bool__(self):
        if self.verified is None:
            self.verified = False
            reply = connections.exchange(
                connections.destination("inkvoice"), "/api/v1/public/config"
            )
            data = reply.get("data")
            server = data.get("server") if isinstance(data, dict) else None
            self.verified = (
                reply.get("success") is True
                and isinstance(server, dict)
                and server.get("version") == "0.7.1"
                and type(server.get("api_level")) is int
                and server["api_level"] == 1
            )
        return self.verified


def timestamp(value, utc):
    validate(isinstance(value, str) and len(value) <= 40)
    try:
        result = datetime.fromisoformat(value)
    except ValueError:
        raise ReviewRequired("Review the provider timestamp.") from None
    if result.utcoffset() is None:
        if not utc or not re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d", value):
            raise ReviewRequired(TIMEZONE)
        result = result.replace(tzinfo=UTC)
    return result


def eligible(row, stream, utc):
    created = timestamp(row.get("created_at"), utc)
    if not stream.eligible_from or created < stream.eligible_from or created > now():
        raise ReviewRequired("Outside the development window. Check the creation time.")
    return created


@sensitive_variables()
def observe(stream, payload, data, job=None):
    provider = stream.provider
    settings = payload["settings"]
    kind, key = data["kind"], data["key"]
    validate(data.get("purpose") in allowed(provider, kind))
    utc = provider == "inkvoice" and InkvoiceClock(payload["monitor"]["utc"])

    def fetch(resource):
        try:
            response = connections.targeted_read(provider, settings, resource, key)
        except connections.Missing:
            label = "Inkvoice" if provider == "inkvoice" else "DocuSeal"
            raise ReviewRequired(
                f"{label} returned 404 for the linked {resource}. Check access and whether the record still exists."
            ) from None
        if provider == "inkvoice":
            validate(response.get("success") is True)
            return response.get("data")
        return response

    row = fetch(kind)
    validate(
        isinstance(row, dict)
        and str(row.get("id")) == key
        and not row.get("deleted_at")
    )
    created = eligible(row, stream, utc)
    updated = timestamp(row.get("updated_at"), utc)
    validate(created <= updated <= now())
    state = row.get("status")
    validate(
        isinstance(state, str)
        and state
        in {
            "quote": {"draft", "sent", "accepted", "rejected", "expired", "converted"},
            "invoice": {
                "draft",
                "sent",
                "viewed",
                "partially_paid",
                "paid",
                "overdue",
                "voided",
                "complete",
            },
            "submission": {
                "pending",
                "completed",
                "declined",
                "expired",
                "archived",
                "in_progress",
            },
        }[kind]
    )
    facts = {
        "created": created.isoformat(),
        "updated": updated.isoformat(),
        "state": state,
    }
    if kind == "submission":
        parties = row.get("submitters")
        validate(isinstance(parties, list) and 0 < len(parties) <= 100)
        signers = {}
        for party in parties:
            validate(
                isinstance(party, dict)
                and type(party.get("id")) is int
                and party["id"] > 0
            )
            eligible(party, stream, False)
            validate(
                str(party["id"]) not in signers
                and party.get("status")
                in ("completed", "declined", "sent", "opened", "pending", "awaiting")
            )
            signers[str(party["id"])] = party["status"]
        if row.get("archived_at"):
            facts["state"] = "archived"
        count = list(signers.values()).count("completed")
        validate(facts["state"] != "completed" or count == len(signers))
        facts.update(agreement_titles.titles(row))
        facts.update(signers=signers, detail=f"{count} of {len(signers)} signed")
    else:
        validate(
            row.get("currency") == "USD"
            and isinstance(row.get("customer_id"), str)
            and row["customer_id"]
        )
        total = cents(row.get("total"))
        facts.update(
            customer=digest(row["customer_id"]),
            total=total,
            detail=f"USD {total / 100:,.2f}",
        )
        if kind == "invoice":
            payments = fetch("payments")
            validate(isinstance(payments, list) and len(payments) <= 500)
            applied = {}
            times = {}
            for payment in payments:
                validate(
                    isinstance(payment, dict)
                    and payment.get("invoice_id") == key
                    and isinstance(payment.get("id"), str)
                    and payment["id"]
                )
                times[payment["id"]] = eligible(payment, stream, utc).isoformat()
                validate(payment["id"] not in applied)
                applied[payment["id"]] = cents(payment.get("amount"))
            if fetch("invoice") != row:
                raise connections.RetryLater("Invoice changed during verification.")
            paid = sum(applied.values())
            validate(paid == cents(row.get("amount_paid")))
            facts.update(
                applied=applied,
                detail=f"USD {paid / 100:,.2f} applied of {total / 100:,.2f}",
            )
    # Capture changes to line items even when the provider timestamp has coarse precision.
    if kind in ("quote", "invoice") and "items" in row:
        import json

        validate(isinstance(row["items"], list))
        facts["revision"] = digest(json.dumps(row["items"], sort_keys=True))
    if data.get("automatic"):
        from .discovery_jobs import invoice_purpose, match

        opportunity = match(kind, row, stream, payload.get("roles"))
        if (
            not opportunity
            or str(opportunity.pk) != data["target"]
            or str(opportunity.customer_id) != data["customer"]
        ):
            raise ReviewRequired(
                "Automatic match changed. Review the customer and job."
            )
        if kind == "invoice" and invoice_purpose(row, opportunity) != data["purpose"]:
            raise ReviewRequired(
                "Invoice purpose changed. Review the billing assignment."
            )
        if kind != "submission" and opportunity.customer.name != row.get(
            "customer_name"
        ):
            facts["nameWarning"] = True
        if job and evidence_trial.fixture(opportunity):
            facts["trial"] = True
            if kind == "invoice":
                facts["paymentTimes"] = times
            if kind == "submission":
                evidence_trial.submission(job, row, facts, fetch, opportunity)
    return facts


@transaction.atomic
def claim(stream):
    job = (
        ProviderLink.objects.select_for_update(skip_locked=True)
        .filter(stream=stream, active=True, due__lte=now())
        .order_by("due", "id")
        .first()
    )
    if job:
        job.lease = uuid4()
        job.due = now() + timedelta(minutes=3)
        job.save(update_fields=["lease", "due"])
    return job


@transaction.atomic
def commit(cfg, claimed, facts, problem, retry):
    row, stream, actor, _ = cfg
    actor = User.objects.select_for_update().get(pk=actor.pk)
    current = IntegrationSetting.objects.select_for_update().get(pk=row.pk)
    lock()
    job = (
        ProviderLink.objects.select_for_update()
        .filter(pk=claimed.pk, active=True, lease=claimed.lease)
        .first()
    )
    if not job:
        return
    job.lease = None
    if current.version != row.version or not is_owner(actor):
        job.due = now() + timedelta(minutes=1)
        job.save(update_fields=["lease", "due"])
        return
    if not valid_target(job, binding(job)):
        problem, retry = STALE, None
    previous = (
        reveal(job.snapshot, job.snapshot.original)["facts"]
        if job.snapshot_id
        else None
    )
    if (
        not problem
        and previous
        and (
            facts["created"] != previous["created"]
            or facts.get("customer") != previous.get("customer")
            or datetime.fromisoformat(facts["updated"])
            < datetime.fromisoformat(previous["updated"])
        )
    ):
        problem = "Provider identity or revision changed unexpectedly. Review the link."
    if problem:
        job.failures = min(job.failures + 1, 32767)
        delay = connections.read_retry_delay(stream.provider, job.failures, retry)
        job.due = now() + timedelta(seconds=delay) if delay is not None else None
        job.version += 1
        job.problem = problem
        note(job, actor, "sync.review", problem)
    else:
        archive = facts.pop("_archive", None)
        if archive:
            if archive.pop("acceptance", False):
                evidence_trial.save(
                    job.stream, actor, job.pk, "Acceptance PDFs", archive
                )
            else:
                evidence_trial.save(
                    job.stream, actor, job.target, "Trial PDFs", archive
                )
        if previous != facts or job.problem:
            job.version += 1
            job.snapshot = note(
                job, actor, "sync.observed", "Scheduled provider read", facts=facts
            )
        job.checked = now()
        job.failures = 0
        job.problem = ""

        bound = (
            job.subject == "opportunity"
            and WebsiteGate.objects.filter(opportunity_id=job.target).exists()
        )
        delay = (
            30
            if facts["state"] in CLOSED and not bound and not facts.get("trial")
            else 1
        )
        if facts.get("captureIssue"):
            delay = 4 if previous and previous.get("captureIssue") else 2
        job.due = now() + timedelta(minutes=delay)
    job.save(
        update_fields=[
            "version",
            "snapshot",
            "checked",
            "due",
            "lease",
            "failures",
            "problem",
        ]
    )
    if not problem and facts.get("trial"):
        evidence_trial.record_check(job, actor)


@sensitive_variables()
def tick(provider):
    cfg = configuration(provider)
    if not cfg:
        return
    _, stream, _, payload = cfg
    job = claim(stream)
    if not job:
        return
    try:
        data = binding(job)
        if not valid_target(job, data):
            raise ReviewRequired(STALE)
        account = connections.probe(provider, payload["settings"])
        if account_key(provider, account) != str(stream.account):
            raise ReviewRequired(IDENTITY)
        facts = observe(stream, payload, data, job)
    except (connections.Unavailable, ReviewRequired) as exc:
        commit(cfg, job, None, str(exc)[:160], getattr(exc, "retry_after", None))
    except (ValueError, TypeError, KeyError, OverflowError):
        commit(cfg, job, None, "Unexpected provider response. Review the record.", None)
    else:
        commit(cfg, job, facts, "", None)
        return True


def run(provider):
    # Bound the queue per provider. A failed check yields to the next timer cycle.
    deadline = time.monotonic() + 15
    try:
        from .discovery_jobs import run as discover

        if provider == "inkvoice":
            from .billing_sync import run as publish

            publish()

        for _ in range(5):
            if time.monotonic() >= deadline:
                return
            if not tick(provider):
                break
        discover(provider)
    except Exception:  # noqa: BLE001
        # An interrupted transaction leaves an expiring lease. Keep provider data out of logs.
        logging.getLogger(__name__).error("Provider check failed for %s", provider)
