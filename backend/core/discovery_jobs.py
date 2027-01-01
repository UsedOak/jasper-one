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

from . import agreement_titles, connections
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
                "documents": data.get("documents", []),
                "documentTitle": data.get("documentTitle", ""),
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
                "kind", "checked", "problem", "due", "failures"
            )
        ),
    }


def text(value):
    return (
        value.strip()
        if isinstance(value, str) and value.isprintable() and len(value) <= 200
        else ""
    )


def billing_owner(stream, row):
    """Independent, successful, operator-assigned records establish account identity."""
    key = row.get("customer_id")
    if (
        not stream
        or not isinstance(key, str)
        or not key
        or stream.provider != "inkvoice"
    ):
        return None, ""
    owners = set()
    from .models import BillingSync

    mapped = BillingSync.objects.filter(stream=stream, identity=digest(key)).first()
    trusted = False
    if mapped:
        owners.add(str(mapped.customer_id))
        if mapped.problem or mapped.pending or not mapped.checked:
            return None, "Review the Inkvoice customer synchronization first."
        trusted = True
    links = ProviderLink.objects.filter(
        stream=stream, active=True, snapshot__isnull=False
    ).select_related("binding", "snapshot", "stream")
    # Discovery covers at most 100 documents per billing kind. Refuse
    # partial evidence if this development stream grows beyond the bound.
    for index, job in enumerate(links.order_by("pk")[:501].iterator(chunk_size=100)):
        if index == 500:
            return (
                None,
                "Too many billing links for a complete customer identity check.",
            )
        snapshot = reveal(job.snapshot, job.snapshot.original)
        if snapshot["facts"].get("customer") != digest(key):
            continue
        data = sync.binding(job)
        if snapshot["binding"] != str(job.binding_id) or not sync.valid_target(
            job, data
        ):
            return None, "The Inkvoice customer has a restricted or changed assignment."
        owners.add(data["customer"])
        if (
            not data.get("automatic")
            and not job.problem
            and job.checked
            and job.checked >= now() - timedelta(minutes=35)
        ):
            trusted = True
    if len(owners) > 1:
        return None, "This Inkvoice customer is linked to multiple Jasper customers."
    if trusted:
        return Customer.objects.get(pk=owners.pop()), ""
    if (
        owners
        and not Customer.objects.filter(
            pk=next(iter(owners)), email__iexact=text(row.get("customer_email"))
        )
        .exclude(email="")
        .exists()
    ):
        return (
            None,
            "No current independent check confirms this Inkvoice customer. Check the billing email.",
        )
    return None, ""


def invoice_purpose(row, opportunity):
    """An explicit single-line suffix labels billing only, never authorizes work."""
    title = text(row["items"][0]["description"])
    for purpose in ("deposit", "balance"):
        if title == f"{opportunity.name} [{purpose.title()}]":
            return purpose
    return "invoice"


def assess(kind, row, stream=None, roles=None):
    """Exact job and party only. Never infer deposit, coverage or authority."""
    signing = kind == "submission"
    verified = None
    if signing:
        title = agreement_titles.titles(row)["documentTitle"]
        allowed = {r.casefold() for r in (roles or sync.DEFAULT_ROLES)}
        people = [
            p for p in row["submitters"] if text(p.get("role")).casefold() in allowed
        ]
        if not people:
            # Some templates use a person's name in the role slot.
            # Only a unique, exact Jasper contact can resolve that case.
            people = [
                p
                for p in row["submitters"]
                if text(p.get("name"))
                and text(p.get("role")).casefold() == text(p.get("name")).casefold()
                and text(p.get("email"))
                and Customer.objects.filter(
                    Q(kind="Individual", name=p["name"], email__iexact=p["email"])
                    | Q(
                        contact__archived=False,
                        contact__person__name=p["name"],
                        contact__person__email__iexact=p["email"],
                    )
                ).exists()
            ]
            if not people:
                return (
                    None,
                    "No customer role or matching named signer. Check the contact name and email or DocuSeal signer roles.",
                )
        if len(people) != 1:
            return (
                None,
                "Multiple signers have customer roles. Verify the intended signer.",
            )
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
        verified, issue = billing_owner(stream, row)
        if issue:
            return None, issue
    if not title or not name:
        return None, "Missing job title or party name."
    if (not verified or row.get("customer_email")) and ("@" not in email):
        return None, "Missing or invalid party email."
    owners = (
        list(
            Customer.objects.filter(
                Q(email__iexact=email) | Q(contacts__email__iexact=email)
            ).distinct()[:2]
        )
        if email
        else []
    )
    if len(owners) > 1:
        return None, "Multiple Jasper customers share this email."
    if not owners and not verified:
        return None, "No Jasper customer or contact has this email."
    customer = verified or owners[0]
    if verified and owners and owners[0] != verified:
        return (
            None,
            "The billing email and verified Inkvoice customer identify different customers.",
        )
    if signing:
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
            return (
                None,
                "Signer name and email do not match a current contact or individual.",
            )
    elif (
        customer.name != name
        and (
            not verified
            or Customer.objects.filter(name__iexact=name)
            .exclude(pk=customer.pk)
            .exists()
        )
    ) or (
        email
        and customer.email
        and customer.email.lower() != email.lower()
        and not (
            verified
            and customer.contact_set.filter(
                archived=False, person__email__iexact=email
            ).exists()
        )
    ):
        return None, "Billing name or primary email differs."
    elif not verified and not customer.email:
        return None, "Missing Jasper primary billing email."
    titles = {title}
    if signing:
        # Only strip an explicit document type separated from the complete
        # opportunity name. A common project prefix alone is insufficient.
        base = re.sub(r"(?i)\.pdf$", "", title).strip()
        titles.add(base)
        for delimiter in (" - ", " · ", " — ", ": "):
            for left, _, right in (
                base.partition(delimiter),
                base.rpartition(delimiter),
            ):
                for name, category in ((left, right), (right, left)):
                    if name and any(
                        re.fullmatch(pattern, category, re.IGNORECASE)
                        for pattern in agreement_titles.PATTERNS.values()
                    ):
                        titles.add(name)
    titles_query = Q(name=title)
    if kind == "invoice":
        match = re.fullmatch(r"(.+) \[(?:Deposit|Balance)\]", title)
        if match:
            titles_query |= Q(name=match[1])
    if signing:
        # Include every case variant, even when one spelling matches exactly.
        titles_query = Q()
        for ref in titles:
            titles_query |= Q(name__iexact=ref)
            if re.fullmatch(
                r"[A-Z][A-Z0-9]{1,11}-[0-9]{2,10}", ref, re.IGNORECASE | re.ASCII
            ):
                titles_query |= Q(name__istartswith=ref + " ")
    jobs = list(Opportunity.objects.filter(titles_query, customer=customer)[:2])
    if not jobs:
        return None, "No opportunity matches the full job title for this customer."
    if len(jobs) > 1:
        return None, "Multiple opportunities match this job title for the customer."
    if jobs[0].stage in ("Lost", "Converted"):
        return None, "The matching opportunity is lost or converted."
    try:
        sync.scope(jobs[0])
    except PermissionDenied:
        return None, "The opportunity is unavailable or restricted."
    return jobs[0], ""


def match(kind, row, stream, roles):
    return assess(kind, row, stream, roles)[0]


def label(kind, row, roles=None):
    if kind == "submission":
        title = agreement_titles.titles(row)["documentTitle"] or "Untitled submission"
        buyer = [
            text(p.get("name"))
            for p in row["submitters"]
            if text(p.get("role")).casefold()
            in {role.casefold() for role in roles or sync.DEFAULT_ROLES}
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
    host = connections.destination(provider, settings)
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
            if sync.timestamp(row.get("created_at"), utc) < stream.eligible_from:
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
            found.append(
                (identity, key, detail, label(kind, detail, payload.get("roles")))
            )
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


def confirmed_quote(job, seen):
    # Only retire an unverified legacy pointer after a separate discovered
    # quote passed its own detail check and remains in this complete list.
    if job.snapshot_id or job.checked or sync.binding(job).get("evidence"):
        return None
    candidates = ProviderLink.objects.filter(
        stream=job.stream,
        subject=job.subject,
        target=job.target,
        active=True,
        problem="",
        snapshot__isnull=False,
        checked__gte=now() - timedelta(minutes=35),
        identity__in=seen,
    ).select_related("binding", "stream")
    matches = []
    for candidate in candidates:
        data = sync.binding(candidate)
        if (
            data["kind"] == "quote"
            and data.get("evidence")
            and sync.valid_target(candidate, data)
        ):
            matches.append(candidate)
    return matches[0] if len(matches) == 1 else None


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
            and job.problem == ABSENT
            and (replacement := confirmed_quote(job, seen))
        ):
            job.active = False
            job.version += 1
            job.save(update_fields=["active", "version"])
            sync.note(
                job,
                actor,
                "unlink",
                "Unverified quote ID absent on repeat discovery. A separate discovered quote was verified for this job.",
                confirmed=str(replacement.pk),
            )
            continue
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
        opportunity, why = assess(kind, detail, stream, cfg[3].get("roles"))
        metadata = agreement_titles.titles(detail) if kind == "submission" else {}
        evidence = store(
            stream,
            actor,
            "match:"
            + identity
            + ":"
            + digest(repr((detail["updated_at"], why, summary, metadata))),
            identity,
            "Discovery",
            {
                "summary": summary,
                **metadata,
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
            if kind == "invoice":
                purpose = invoice_purpose(detail, opportunity)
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
                "Automatic match on exact job and verified party identity",
            )
    task.lease = None
    task.available = visible or []
    task.problem = problem
    if retry is None:
        task.checked = now()
        task.failures = 0
        delay = 120
    else:
        task.failures = min(task.failures + 1, 32767)
        delay = connections.read_retry_delay(stream.provider, task.failures, retry)
    task.due = now() + timedelta(seconds=delay) if delay is not None else None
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
