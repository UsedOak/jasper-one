"""Development discovery. The scheduler owns leases. Only local associations change."""

import re
import time
from datetime import timedelta
from uuid import uuid4

from customers.models import Customer, Opportunity
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Exists, OuterRef, Q
from django.utils.timezone import now
from django.views.decorators.debug import sensitive_variables
from files.storage import lock
from foundation.policy import Conflict, is_owner
from rest_framework.exceptions import PermissionDenied

from . import connections
from . import provider_sync as sync
from .inbox import digest, reveal, store
from .models import DiscoveryRecord, DiscoveryScan, IntegrationSetting, ProviderLink
from .provider_contracts import ReviewRequired
from .provider_discovery import pages
from .provider_reads import cents, validate


def configure(provider, content):
    monitor = content["monitor"]
    monitor["discovery"] = True
    for kind in ("quote", "invoice") if "inkvoice" == provider else ("submission",):
        DiscoveryScan.objects.update_or_create(
            stream_id=monitor["stream"],
            kind=kind,
            defaults={
                "available": [],
                "due": now(),
                "lease": None,
                "failures": 0,
                "problem": "",
            },
        )


def pending(streams):
    linked = ProviderLink.objects.filter(
        stream_id=OuterRef("stream_id"), identity=OuterRef("identity")
    )
    visible = Q(pk__in=[])
    for scan in DiscoveryScan.objects.filter(
        stream_id__in=streams,
        due__isnull=False,
        checked__gte=now() - timedelta(minutes=10),
    ):
        visible |= Q(stream_id=scan.stream_id, identity__in=scan.available)
    return (
        DiscoveryRecord.objects.filter(visible)
        .filter(~Exists(linked))
        .select_related("evidence", "stream")
    )


def purposes(entry, data):
    if (
        entry.stream_id != entry.evidence.stream_id
        or entry.evidence.kind != "Discovery"
    ):
        return ()
    if entry.identity != digest(data["kind"] + ":" + data["key"]):
        return ()
    return sync.allowed(entry.stream.provider, data["kind"])


def choices(streams):
    result = []
    for entry in pending(streams).order_by("-evidence__created")[:300]:
        data = reveal(entry.evidence, entry.evidence.original)
        options = purposes(entry, data)
        if not options:
            continue
        result.append(
            {
                "provider": entry.stream.provider,
                "purposes": options,
                "id": entry.evidence_id,
                "title": data["summary"],
                "kind": data["kind"],
                "why": data.get("why", ""),
            }
        )
    return result


def resolve(streams, token, purpose):
    row = pending(streams).filter(evidence_id=token).first()
    if not row:
        raise Conflict("Discovery changed. Reload the review list.")
    data = reveal(row.evidence, row.evidence.original)
    sync.check(
        purpose in purposes(row, data),
        "Choose a purpose supported by this provider and document type.",
    )
    return {**data, "stream": str(row.stream_id)}


def health(monitor):
    if not monitor.get("discovery"):
        return None
    stream = monitor["stream"]
    return {
        "reviews": pending([stream]).count(),
        "scans": list(
            DiscoveryScan.objects.filter(stream_id=stream).values(
                "kind", "checked", "problem", "due"
            )
        ),
    }


def text(value):
    return (
        value.strip()
        if isinstance(value, str) and value.isprintable() and len(value) <= 200
        else ""
    )


def assess(kind, row):
    """Exact composite match only. Never infer a deposit, coverage or authority."""
    if kind == "submission":
        title = text(row.get("name"))
        people = [p for p in row["submitters"] if p.get("role") == "Buyer"]
        if len(people) != 1:
            return None, "Expected one signer with the Buyer role."
        name, email = text(people[0].get("name")), text(people[0].get("email"))
    else:
        items = row.get("items")
        if (
            not isinstance(items, list)
            or len(items) != 1
            or not isinstance(items[0], dict)
        ):
            return None, "Expected one line describing the opportunity."
        title = text(items[0].get("description"))
        name, email = text(row.get("customer_name")), text(row.get("customer_email"))
    if not title or not name or not email or "@" not in email:
        return None, "Missing job title, party name or email."
    owners = list(
        Customer.objects.filter(
            Q(email__iexact=email) | Q(contacts__email__iexact=email)
        ).distinct()[:2]
    )
    if len(owners) != 1:
        return None, "The email does not identify one customer."
    customer = owners[0]
    if kind == "submission":
        if not (
            (
                customer.kind == "Individual"
                and customer.name == name
                and customer.email.lower() == email.lower()
            )
            or customer.contact_set.filter(
                archived=False, person__email__iexact=email, person__name=name
            ).count()
            == 1
        ):
            return None, "Buyer details do not match a current contact or individual."
    elif customer.name != name or customer.email.lower() != email.lower():
        return None, "Billing name or primary email differs."
    jobs = list(Opportunity.objects.filter(customer=customer, name=title)[:2])
    if len(jobs) != 1 or jobs[0].stage in ("Lost", "Converted"):
        return None, "The title does not identify one current opportunity."
    try:
        sync.scope(jobs[0])
    except PermissionDenied:
        return None, "The opportunity is unavailable or restricted."
    return jobs[0], ""


def match(kind, row):
    return assess(kind, row)[0]


def label(kind, row):
    if kind == "submission":
        from .agreement_titles import titles

        title = titles(row)["documentTitle"]
        validate(title)
        buyer = [
            text(p.get("name")) for p in row["submitters"] if p.get("role") == "Buyer"
        ]
        return " · ".join(
            filter(
                None,
                [
                    "Agreement",
                    title,
                    buyer[0] if len(buyer) == 1 else "",
                    row["created_at"][:19],
                ],
            )
        )
    total = cents(row.get("total"))
    name = text(row.get("customer_name"))
    number = text(row.get(kind + "_number"))
    validate(name and number and row.get("currency") == "USD")
    return f"{kind.title()} {number} · {name} · USD {total / 100:,.2f}"


@transaction.atomic
def claim(stream):
    scan = (
        DiscoveryScan.objects.select_for_update(skip_locked=True)
        .filter(stream=stream, due__lte=now())
        .order_by("due", "pk")
        .first()
    )
    if scan:
        scan.due = now() + timedelta(minutes=3)
        scan.lease = uuid4()
        scan.save(update_fields=["due", "lease"])
    return scan


@sensitive_variables()
def fetch_batch(cfg, scan):
    _, stream, _, payload = cfg
    settings = payload["settings"]
    provider = stream.provider
    kind = scan.kind
    validate(sync.allowed(provider, kind))
    utc = provider == "inkvoice" and sync.InkvoiceClock(payload["monitor"]["utc"])
    validate(
        sync.account_key(provider, connections.probe(provider, settings))
        == str(stream.account)
    )
    host = connections.HOSTS[provider]
    headers = (
        {"X-Auth-Token": settings["secret"]}
        if provider == "docuseal"
        else {"Authorization": "Bearer " + settings["secret"]}
    )
    deadline = time.monotonic() + 14

    def fetch(path):
        validate(time.monotonic() < deadline)
        return connections.exchange(host, path, headers)

    rows = pages(kind, fetch)
    found = []
    seen = set()
    visible = []
    reads = 0
    revisit = scan.available[0] if scan.available else None
    problem = ""
    for row in rows:
        try:
            if sync.timestamp(row.get("created_at"), utc) < stream.activation:
                continue
            sync.eligible(row, stream, utc)
            if row.get("deleted_at") or row.get("archived_at"):
                continue
            key = row.get("id")
            if kind == "submission":
                validate(type(key) is int and 0 < key < 10**19)
            else:
                validate(
                    isinstance(key, str)
                    and re.fullmatch(
                        r"[a-f0-9]{32}|[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}", key
                    )
                )
            key = str(key)
            identity = digest(kind + ":" + key)
            if identity in seen:
                raise connections.Unavailable("Overlapping pages. Retry discovery.")
            seen.add(identity)
            if ProviderLink.objects.filter(stream=stream, identity=identity).exists():
                continue
            previous = (
                DiscoveryRecord.objects.filter(stream=stream, identity=identity)
                .select_related("evidence")
                .first()
            )
            if previous:
                prior = reveal(previous.evidence, previous.evidence.original)
                validate(prior["created"] == row["created_at"])
                if prior["updated"] == row.get("updated_at") and (
                    identity != revisit or reads >= 4 or time.monotonic() >= deadline
                ):
                    visible.append(identity)
                    continue
            if reads >= 4 or time.monotonic() >= deadline:
                continue
            reads += 1
            detail = connections.targeted_read(provider, settings, kind, key)
            if kind != "submission":
                validate(detail.get("success") is True)
                detail = detail.get("data")
            validate(
                isinstance(detail, dict)
                and detail.get("id") == row["id"]
                and detail.get("created_at") == row["created_at"]
                and detail.get("updated_at") == row.get("updated_at")
                and not detail.get("deleted_at")
                and not detail.get("archived_at")
            )
            validate(
                sync.eligible(detail, stream, utc)
                <= sync.timestamp(detail.get("updated_at"), utc)
                <= now()
            )
            if kind == "submission":
                parties = detail.get("submitters")
                validate(isinstance(parties, list) and 0 < len(parties) <= 100)
                for party in parties:
                    validate(
                        isinstance(party, dict)
                        and party.get("submission_id") == row["id"]
                    )
                    sync.eligible(party, stream, False)
            else:
                validate(
                    detail.get("customer_id")
                    and detail["customer_id"] == row.get("customer_id")
                )
            found.append((identity, key, detail, label(kind, detail)))
            visible.append(identity)
        except ReviewRequired as exc:
            problem = str(exc)[:160]
    # Rotate previously unmatched rows so local corrections can resolve them.
    order = {identity: n for n, identity in enumerate(scan.available)}
    visible.sort(key=lambda key: order.get(key, len(order)))
    if revisit in visible:
        visible.remove(revisit)
        visible.append(revisit)
    return found, problem, visible, seen


ABSENT = "Inkvoice 404. The linked ID is missing from the eligible quote list. Check newly discovered quotes for this job."
MISSING = "Inkvoice returned 404 for the linked quote. Check access and whether the record still exists."


def reconcile(stream, kind, actor, seen, complete):
    # Never retarget a binding or adopt a replacement by name or amount.
    if stream.provider != "inkvoice" or seen is None:
        return
    failed = (
        ProviderLink.objects.select_for_update()
        .filter(
            stream=stream,
            active=True,
            due=None,
            lease=None,
            problem__in=[sync.TIMEZONE, sync.LEGACY_MISSING, MISSING, ABSENT],
        )
        .select_related("binding")
    )
    for job in failed:
        data = sync.binding(job)
        if data["kind"] != kind or not sync.valid_target(job, data):
            continue
        if job.identity in seen:
            if job.failures >= 2:
                continue
            job.due = now()
            action = "refresh"
            reason = "Discovery verified the original provider ID and eligible creation time."
        elif (
            complete
            and kind == "quote"
            and job.problem in (sync.LEGACY_MISSING, MISSING)
        ):
            job.problem = ABSENT
            action = "sync.review"
            reason = ABSENT
        else:
            continue
        job.version += 1
        job.save(update_fields=["due", "problem", "version"])
        sync.note(job, actor, action, reason)


@transaction.atomic
@sensitive_variables()
def finish(cfg, scan, found, problem, retry=None, visible=None, seen=None):
    setting, stream, actor, _ = cfg
    actor = User.objects.select_for_update().get(pk=actor.pk)
    current = IntegrationSetting.objects.select_for_update().get(pk=setting.pk)
    lock()
    task = (
        DiscoveryScan.objects.select_for_update()
        .filter(pk=scan.pk, lease=scan.lease, due__gt=now())
        .first()
    )
    if not task or setting.version != current.version or not is_owner(actor):
        return
    kind = task.kind
    validate(sync.allowed(stream.provider, kind))
    reconcile(stream, kind, actor, seen, not problem)
    for identity, key, detail, summary in found:
        if ProviderLink.objects.filter(stream=stream, identity=identity).exists():
            continue
        opportunity, why = assess(kind, detail)
        evidence = store(
            stream,
            actor,
            "match:"
            + identity
            + ":"
            + digest(detail["updated_at"] + "|" + why + "|" + summary),
            identity,
            "Discovery",
            {
                "summary": summary,
                "why": why,
                "kind": kind,
                "key": key,
                "updated": detail["updated_at"],
                "created": detail["created_at"],
            },
            "Archived",
            source_action="discovered",
        )
        validate(evidence.kind == "Discovery")
        DiscoveryRecord.objects.update_or_create(
            stream=stream, identity=identity, defaults={"evidence": evidence}
        )
        if opportunity:
            purpose = "agreement" if kind == "submission" else kind
            sync.add(
                opportunity,
                "opportunity",
                {
                    "key": key,
                    "purpose": purpose,
                    "evidence": str(evidence.pk),
                    "automatic": True,
                    "title": summary,
                },
                actor,
                "Automatic match on exact job, party name and unique email",
            )
    task.lease = None
    task.available = visible or []
    task.problem = problem
    task.failures = task.failures + 1 if retry is not None else 0
    task.due = now() + timedelta(seconds=120 if retry is None else max(120, retry))
    if retry is not None and (retry < 0 or task.failures >= 2):
        task.due = None
    if retry is None:
        task.checked = now()
    task.save(
        update_fields=["available", "due", "lease", "checked", "failures", "problem"]
    )


@sensitive_variables()
def run(provider):
    cfg = sync.configuration(provider)
    if not cfg or not cfg[3]["monitor"].get("discovery"):
        return
    scan = claim(cfg[1])
    if not scan:
        return
    try:
        found, problem, visible, seen = fetch_batch(cfg, scan)
        finish(cfg, scan, found, problem, visible=visible, seen=seen)
    except connections.Unavailable as exc:
        finish(cfg, scan, [], str(exc)[:160], getattr(exc, "retry_after", -1))
    except (ReviewRequired, TypeError, KeyError, ValueError, OverflowError):
        finish(
            cfg, scan, [], "Check provider format, account and discovery limits.", -1
        )
