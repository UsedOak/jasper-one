"""Opt-in development billing outbox. No payment, quote or submission writes."""

import json
import logging
import re
from datetime import timedelta

from customers.models import Customer
from django.core.exceptions import ValidationError as Invalid
from django.core.validators import validate_email
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils.timezone import now
from django.views.decorators.debug import sensitive_variables
from foundation.policy import (
    BusinessAccess,
    Conflict,
    expect_version,
    require_new_business,
)
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from . import connections
from . import provider_sync as sync
from .inbox import digest, store
from .models import BillingSync, IntegrationSetting, ProviderLink
from .provider_contracts import ReviewRequired
from .provider_reads import validate

ACTIVE = ("Onboarding", "Client")
FIELDS = (
    "name",
    "email",
    "phone",
    "contact_person",
    "address_line1",
    "city",
    "state",
    "postal_code",
    "country",
    "notes",
)
EXTRA = (
    "extra_emails",
    "address_line2",
    "tax_id",
    "tax_number",
    "einvoice_format",
    "leitweg_id",
    "einvoice_receiver_id",
    "einvoice_receiver_scheme",
    "siren",
    "siret",
    "language",
    "default_template_id",
    "currency",
)
UNCERTAIN = "Write outcome uncertain. Recheck the original Inkvoice customer. No automatic resend."


def config():
    cfg = sync.configuration("inkvoice")
    return cfg if cfg and cfg[3]["monitor"].get("publishCustomers") else None


def event(job, actor, action, reason):
    store(
        job.stream,
        actor,
        f"billing:{job.pk}:{job.revision}",
        str(job.pk),
        "Billing sync",
        {
            "summary": action,
            "reason": reason,
            "customer": str(job.customer_id),
            "revision": job.revision,
            "fingerprint": job.fingerprint,
            "pending": job.pending,
            "identity": job.identity,
        },
        "Archived",
        source_action=action,
    )


def enqueue(customer, actor, changes):
    entering = (
        customer.status in ACTIVE
        and "status" in changes
        and changes["status"][0] not in ACTIVE
    )
    jobs = BillingSync.objects.select_for_update().filter(customer=customer)
    if entering and (cfg := config()):
        jobs.get_or_create(customer=customer, stream=cfg[1])
    for job in jobs:
        job.revision += 1
        job.due = (
            now()
            if customer.status in ACTIVE and not hasattr(customer, "retirement")
            else None
        )
        job.failures = 0
        job.problem = "" if job.due else "Customer no longer eligible for sync."
        job.save(update_fields=["revision", "due", "failures", "problem"])
        event(job, actor, "billing.queue", "Customer record changed")


def ensure(condition, message):
    if not condition:
        raise ReviewRequired(message)


def payload(job):
    customer = job.customer
    require_new_business(customer)
    ensure(
        customer.status in ACTIVE, "Customer is outside onboarding or client status."
    )
    contacts = list(
        customer.contact_set.filter(billing=True, archived=False).select_related(
            "person"
        )[:2]
    )
    locations = list(customer.location_set.filter(billing=True, archived=False)[:2])
    ensure(
        len(contacts) <= 1 and len(locations) <= 1,
        "Choose one billing contact and one billing location.",
    )
    person = contacts[0].person if contacts else None
    email = (person.email if person else customer.email).strip()
    try:
        validate_email(email)
    except Invalid:
        raise ReviewRequired("Enter a valid billing email in Jasper One.") from None
    ensure(
        not Customer.objects.exclude(pk=customer.pk)
        .filter(
            Q(email__iexact=email)
            | Q(contacts__email__iexact=email)
            | Q(name__iexact=customer.name)
        )
        .exists(),
        "Another Jasper customer shares this billing email or name.",
    )
    values = dict.fromkeys(FIELDS, "")
    values.update(
        name=customer.name,
        email=email,
        phone=(person.phone if person else "") or customer.phone,
        contact_person=person.name if person else "",
        notes="Jasper One " + str(job.pk),
    )
    if locations:
        addr = locations[0]
        country = addr.country.strip().upper()
        if country in ("UNITED STATES", "UNITED STATES OF AMERICA", "USA"):
            country = "US"
        ensure(
            not country or re.fullmatch("[A-Z]{2}", country),
            "Use a two-letter billing country code.",
        )
        ensure(
            len(addr.city) <= 100
            and len(addr.region) <= 100
            and len(addr.postal) <= 20,
            "Check billing city, region and postal code lengths.",
        )
        values.update(
            address_line1=addr.address,
            city=addr.city,
            state=addr.region,
            postal_code=addr.postal,
            country=country,
        )
    return values


def fingerprint(data):
    return digest(
        json.dumps({key: data.get(key) or "" for key in FIELDS}, sort_keys=True)
    )


def request(settings, path="", values=None):
    headers = {"Authorization": "Bearer " + settings["secret"]}
    reply = connections.exchange(
        connections.destination("inkvoice", settings),
        "/api/v1/customers" + path,
        headers,
        customer=values,
    )
    validate(reply.get("success") is True)
    return reply["data"]


def inspect(job, settings, values):
    validate(bool(sync.InkvoiceClock(False)))
    listing = request(settings, "?limit=100&page=1")
    rows = listing["items"]
    ensure(
        isinstance(rows, list)
        and listing["page"] == 1
        and len(rows) == listing["total"] <= 100,
        "Customer list incomplete. Resolve the development list limit before exporting.",
    )
    seen = set()
    matches = []
    for row in rows:
        key = row["id"]
        validate(re.fullmatch("[a-f0-9]{32}", key) and key not in seen)
        seen.add(key)
        if row.get("notes") == values["notes"]:
            matches.append(row)
        else:
            ensure(
                row["name"].strip().casefold() != values["name"].casefold()
                and (row.get("email") or "").strip().casefold()
                != values["email"].casefold(),
                "Existing Inkvoice customer shares the name or email. No changes sent.",
            )
    ensure(len(matches) <= 1, "Multiple Inkvoice records contain this assignment.")
    if not matches:
        ensure(not job.identity and not job.pending, UNCERTAIN)
        # A previously assigned invoice may identify an existing billing
        # account even when its spelling and primary email have changed.
        links = ProviderLink.objects.filter(
            stream=job.stream, active=True, snapshot__isnull=False
        ).select_related("binding")
        for index, link in enumerate(links.order_by("pk")[:501]):
            ensure(index < 500, "Too many checked links to rule out a duplicate.")
            ensure(
                sync.binding(link)["customer"] != str(job.customer_id),
                "A checked billing document already links this customer. Existing Inkvoice records were preserved.",
            )
        return ""
    row = matches[0]
    ensure(
        job.identity or job.pending,
        "Unexpected customer reference. Check the Inkvoice account.",
    )
    validate(not job.identity or job.identity == digest(row["id"]))
    validate(
        sync.eligible(row, job.stream, True) >= job.enrolled.replace(microsecond=0)
    )
    return "/" + row["id"]


@transaction.atomic
def claim(stream):
    job = (
        BillingSync.objects.select_for_update(skip_locked=True)
        .filter(stream=stream, due__lte=now())
        .order_by("due")
        .first()
    )
    if job:
        job.revision += 1
        job.due = now() + timedelta(minutes=3)
        job.save(update_fields=["revision", "due"])
    return job


def locked(job, cfg):
    customer = Customer.objects.select_for_update().get(pk=job.customer_id)
    setting = IntegrationSetting.objects.select_for_update().get(pk=cfg[0].pk)
    current = BillingSync.objects.select_for_update().get(pk=job.pk)
    if (
        setting.version != cfg[0].version
        or current.revision != job.revision
        or not config()
    ):
        return None
    current.customer = customer
    return current


def complete(job, actor, row, expected):
    validate(
        re.fullmatch("[a-f0-9]{32}", row["id"])
        and (not job.identity or digest(row["id"]) == job.identity)
    )
    validate(
        sync.eligible(row, job.stream, True) >= job.enrolled.replace(microsecond=0)
    )
    validate(fingerprint(row) == expected)
    job.identity = digest(row["id"])
    job.fingerprint = expected
    job.pending = ""
    job.problem = ""
    job.failures = 0
    job.checked = now()
    job.due = None
    job.revision += 1
    job.save(
        update_fields=[
            "identity",
            "fingerprint",
            "pending",
            "problem",
            "failures",
            "checked",
            "due",
            "revision",
        ]
    )
    event(job, actor, "billing.checked", "Verified provider customer")


@sensitive_variables()
def process(job, cfg):
    _, stream, actor, content = cfg
    settings = content["settings"]
    values = payload(job)
    expected = fingerprint(values)
    validate(
        sync.account_key("inkvoice", connections.probe("inkvoice", settings))
        == str(stream.account)
    )
    path = inspect(job, settings, values)
    with transaction.atomic():
        current = locked(job, cfg)
        if not current:
            return
        validate(payload(current) == values)
        if path:
            remote = request(settings, path)
            validate("/" + remote["id"] == path and remote["notes"] == values["notes"])
            if fingerprint(remote) == expected:
                complete(current, actor, remote, expected)
                return
            ensure(not current.pending, UNCERTAIN)
            ensure(
                current.identity and fingerprint(remote) == current.fingerprint,
                "Billing details changed in Inkvoice. Review before updating.",
            )
            ensure(
                all(k in remote and not remote[k] for k in EXTRA),
                "Inkvoice has additional billing settings. Update withheld to preserve them.",
            )
        current.pending = expected
        current.revision += 1
        current.save(update_fields=["pending", "revision"])
        event(
            current,
            actor,
            "billing.intent",
            "Update billing customer" if path else "Create billing customer",
        )
    # Commit intent before dispatch. A crash or timeout can only reconcile by marker.
    job.revision = current.revision
    with transaction.atomic():
        current = locked(job, cfg)
        if not current:
            return
        validate(payload(current) == values)
        if path:
            # Recheck the complete update payload after committing our intent.
            ensure(
                request(settings, path) == remote,
                "Inkvoice customer changed before update.",
            )
        row = request(settings, path, values)
        complete(current, actor, row, expected)


def run():
    denied = False
    delay = None
    cfg = config()
    if not cfg or not (job := claim(cfg[1])):
        return
    try:
        process(job, cfg)
        return
    except connections.CustomerDenied as exc:
        denied = True
        problem = str(exc)
    except PermissionDenied:
        problem = "Customer unavailable or restricted."
    except (ReviewRequired, connections.Unavailable) as exc:
        problem = str(exc)[:160]
        delay = getattr(exc, "retry_after", None)
    except Exception:  # noqa: BLE001
        logging.getLogger(__name__).error("Billing customer check failed")
        problem = "Customer response could not be verified."
    with transaction.atomic():
        current = locked(job, cfg)
        if not current:
            return
        if denied:
            current.pending = ""
        current.failures += 1
        current.problem = UNCERTAIN if current.pending else problem
        current.due = None
        if current.failures < 2 and (current.pending or delay is not None):
            current.due = now() + timedelta(seconds=max(120, delay or 0))
        current.revision += 1
        current.save(
            update_fields=["failures", "problem", "due", "revision", "pending"]
        )
        event(current, cfg[2], "billing.review", current.problem)


def recipients(customer):
    require_new_business(customer)
    rows = [
        (str(c.pk), c.person)
        for c in customer.contact_set.filter(archived=False)
        .select_related("person")
        .order_by("pk")
    ]
    if customer.kind == "Individual":
        rows.insert(0, (str(customer.pk), customer))
    return [
        {"id": key, "name": p.name, "email": p.email}
        for key, p in rows
        if p.email and p.name
    ]


def prepare_recipient(customer, contact_id, role):
    cfg = sync.configuration("docuseal")
    sync.check(
        cfg and role in cfg[3].get("roles", sync.DEFAULT_ROLES),
        "Choose a configured customer role.",
    )
    person = next((p for p in recipients(customer) if p["id"] == contact_id), None)
    sync.check(person, "Choose a current contact with an email.")
    return {
        "name": person["name"],
        "email": person["email"],
        "role": role,
        "send_email": False,
        "send_sms": False,
    }


@api_view(["GET", "POST"])
@permission_classes([BusinessAccess])
@transaction.atomic
def workspace(request, key):
    customer = get_object_or_404(
        Customer.objects.select_for_update() if request.method == "POST" else Customer,
        pk=key,
    )
    require_new_business(customer)
    cfg = config()
    job = (
        BillingSync.objects.filter(customer=customer, stream=cfg[1]).first()
        if cfg
        else None
    )
    if request.method == "POST":
        data = request.data
        sync.check(isinstance(data, dict))
        expect_version(customer.version, data.get("version"))
        if set(data) == {"version", "role", "contact"}:
            return Response(prepare_recipient(customer, data["contact"], data["role"]))
        sync.check(
            set(data) == {"version", "retry", "revision"}
            and job
            and str(job.pk) == data["retry"]
        )
        job = BillingSync.objects.select_for_update().get(pk=job.pk)
        expect_version(job.revision, data["revision"])
        if not job.problem or job.due or customer.status not in ACTIVE:
            raise Conflict("No stopped check to retry.")
        job.revision += 1
        job.due = now()
        job.failures = 0
        job.save(update_fields=["revision", "due", "failures"])
        event(job, request.user, "billing.retry", "Requested reconciliation")
    signing = sync.configuration("docuseal")
    return Response(
        {
            "enabled": bool(cfg),
            "job": None
            if not job
            else {
                "id": job.id,
                "revision": job.revision,
                "checked": job.checked,
                "problem": job.problem,
                "queued": bool(job.due),
            },
            "roles": signing[3].get("roles", sync.DEFAULT_ROLES) if signing else [],
            "recipients": recipients(customer) if signing else [],
            "version": customer.version,
        }
    )
