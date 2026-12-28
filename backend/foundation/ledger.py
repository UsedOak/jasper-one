"""Transactional journal for domain writers. Never copy arbitrary request metadata."""

import hmac
from uuid import UUID, uuid4
import json
from django.conf import settings
from django.db import connection, transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac
from .models import Audit, Business


def fields(row):
    return {
        f.attname: getattr(row, f.attname)
        for f in row._meta.fields
        if f.name != "digest"
    }


def signature(audit, business):
    envelope = [fields(audit), fields(business) if business else None]
    data = json.dumps(envelope, sort_keys=True, separators=(",", ":"), default=str)
    return salted_hmac(
        "jo.audit.v1", data, secret=settings.SECRET_KEY, algorithm="sha256"
    ).hexdigest()


def verify():
    previous = "0" * 64
    count = 0
    for a in (
        Audit.objects.select_related("business")
        .order_by("position")
        .iterator(chunk_size=500)
    ):
        count += 1
        if (
            a.position != count
            or a.previous != previous
            or not hmac.compare_digest(
                signature(a, getattr(a, "business", None)), a.digest
            )
        ):
            raise ValueError(f"Integrity failure at position {count}")
        previous = a.digest
    return count, previous


def replay(after=0, limit=100):
    return Business.objects.filter(position__gt=after).order_by("position")[
        : max(1, min(limit, 500))
    ]


def project(row):
    source = row._meta.label_lower
    action = row.action
    actor = getattr(row, "actor_id", None)
    customer = getattr(row, "customer_id", None)
    subject = row.pk
    event = None
    entity = "session"
    safe = {}
    if source=="configuration.settingslog":
        entity="settings"
        subject=row.revision_id
        revision=row.revision
        safe["revision"]=str(row.revision_id)
        safe["version"]=revision.version
        safe["source"]=revision.source
        safe["digest"]=row.digest
        changes=row.changes if isinstance(row.changes,dict) else {}
        sections=changes.get("sections")
        keys=changes.get("keys")
        if isinstance(sections,list):
            safe["sections"]=[str(item)[:64] for item in sections[:20]]
        if isinstance(keys,list):
            safe["keys"]=[str(item)[:160] for item in keys[:200]]
        event=action
    elif source=="workflows.log":
        subject=row.subject
        entity="workflow"
        if row.changes.get("system"):
            safe.update(system=True, initiated_by=actor)
            actor=None
        safe["changes_mac"]=salted_hmac("jo.workflow",json.dumps(row.changes,sort_keys=True),algorithm="sha256").hexdigest()
        if row.project_id:
            safe["project"]=str(row.project_id)
            event=action
    elif source == "service.event":
        subject = row.record_id
        entity = "service"
        safe["version"] = row.version
        safe["snapshot_mac"] = salted_hmac(
            "jo.service", json.dumps(row.snapshot, sort_keys=True), algorithm="sha256"
        ).hexdigest()
        event = "service." + action
    elif source == "finance.revision":
        entity = "internal_record"
        subject = row.subject
        safe["revision_mac"] = salted_hmac(
            "jo.finance", json.dumps([row.snapshot,row.reason,row.fingerprint,row.result],sort_keys=True),
            algorithm="sha256"
        ).hexdigest()
    elif source == "projects.termrevision":
        entity = "website_service"
        subject = row.service_id
        safe["version"] = row.version
        safe["revision_mac"] = salted_hmac(
            "jo.term", json.dumps([row.snapshot, row.evidence], sort_keys=True), algorithm="sha256"
        ).hexdigest()
    elif source == "projects.siteevent":
        entity = "website"
        subject = row.site_id
        safe["version"] = row.version
        safe["snapshot_mac"] = salted_hmac(
            "jo.website", json.dumps(row.snapshot, sort_keys=True), algorithm="sha256"
        ).hexdigest()
    elif source=="projects.event":
        entity="project"
        subject=row.project_id
        safe["version"]=row.version
        safe["changes_mac"]=salted_hmac("jo.project",json.dumps(row.changes,sort_keys=True),algorithm="sha256").hexdigest()
        if action not in ("configuration_linked","handover_exported","website_checked","preview_publish_requested","preview_remove_requested"):
            event="project."+action
    elif source == "core.inboxchange":
        entity = "inbox"
        subject = row.item_id
        safe["version"] = row.version
        safe["evidence_mac"] = salted_hmac(
            "jo.inbox", bytes(row.evidence), algorithm="sha256"
        ).hexdigest()
    elif source == "core.integrationchange":
        entity = "integration"
        subject = row.setting_id
        safe["version"] = row.version
        safe["reason_mac"] = salted_hmac(
            "jo.setup.reason", bytes(row.protected_reason), algorithm="sha256"
        ).hexdigest()
    elif source == "notifications.notificationlog":
        entity = "notification"
        subject = row.subject or row.pk
        meta = row.metadata if isinstance(row.metadata, dict) else {}
        for key in (
            "alert",
            "source_type",
            "source_id",
            "fingerprint",
            "kind",
            "priority",
            "status",
        ):
            value = meta.get(key)
            if isinstance(value, (str, int, bool)) and 0 < len(str(value)) <= 64:
                safe[key] = value
    elif source == "credentials.event":
        entity = "credential"
        subject = row.entry_id or row.pk
        safe = {}
        changes = row.changes if isinstance(row.changes, dict) else {}
        for key in ("version", "fields", "mode", "kind"):
            value = changes.get(key)
            if (
                isinstance(value, (int, str))
                and not isinstance(value, bool)
                and 0 < len(str(value)) <= 64
            ):
                safe[key] = value
        event = {
            "Credential created": "credential.created",
            "Credential updated": "credential.updated",
            "Credential archived": "credential.archived",
            "Credential restored": "credential.restored",
        }.get(action)
    elif source == "core.event":
        actor = row.actor
        subject = row.target or row.pk
        entity = "account"
    elif source == "customers.activity":
        subject = row.subject
        entity = "customer"
        if action.startswith("Merged "):
            event = "customer.merged"
            safe["retired"] = str(subject)
            subject = customer
        elif action in ("Customer created", "Customer updated", "Relationship changed"):
            event = {
                "Customer created": "customer.created",
                "Customer updated": "customer.updated",
                "Relationship changed": "customer.status_changed",
            }[action]
        elif action.split()[0] in ("Opportunity", "Contact", "Location", "Shared"):
            entity = (
                "contact" if action.startswith("Shared") else action.split()[0].lower()
            )
            event = entity + "." + action.split()[-1]
        elif action.startswith("File "):
            entity = "document"
        elif action.startswith("QR "):
            entity = "qr"
        elif not action.startswith("Retired into "):
            entity = "equipment"
        for key in ("status", "stage", "kind", "archived", "billing"):
            if isinstance(row.changes.get(key), list):
                safe[key] = row.changes[key]
        safe["version"] = row.version
    elif source == "files.event":
        entity = "document"
        subject = row.node_id
        customer = row.context.get("customer") or row.context.get("target")
        safe["revision"] = row.revision
        if not customer and action in ("revision", "revision.restore"):
            links = list(row.node.link_set.values_list("customer_id", flat=True)[:2])
            if len(links) == 1:
                customer = links[0]
        for key in ("state", "parent", "number", "restored"):
            if key in row.context:
                safe[key] = row.context[key]
        if "before" in row.context:
            safe["before"] = {
                k: v
                for k, v in row.context["before"].items()
                if k in ("state", "generation", "parent")
            }
        if (
            action
            not in (
                "download",
                "preview",
                "export",
                "upload",
                "restoreVersion",
                "folder",
            )
            and not row.node.folder
        ):
            event = "document." + {
                "revision": "uploaded" if row.revision == 1 else "revised",
                "revision.restore": "restored_revision",
                "archive": "archived",
                "trash": "recycled",
            }.get(action, action)
    elif source == "equipment.event":
        entity = "qr" if row.label_id else "equipment"
        subject = row.label_id or row.asset_id
        if row.location_id:
            safe["location"] = str(row.location_id)
        if row.label_id and row.asset_id:
            safe["equipment"] = str(row.asset_id)
        for key in (
            "previous_location_id",
            "document",
            "revision",
            "left",
            "right",
            "from",
            "previous",
            "expires",
        ):
            if key in row.changes:
                safe[key] = row.changes[key]
        for key in ("placement","inventory"):
            if key in row.changes:
                safe[key+"_mac"]=salted_hmac("jo.asset."+key,json.dumps(row.changes[key],sort_keys=True),algorithm="sha256").hexdigest()
        if "category" in row.changes: safe["category"]=row.changes["category"]
        event = {
            "Customer merged": "equipment.assigned",
            "Label merged": "qr.reassigned",
            "Equipment assigned": "equipment.created",
            "Equipment transferred": "equipment.assigned",
            "Equipment relocated": "equipment.relocated",
            "Equipment retired": "equipment.retired",
            "Equipment edited": "equipment.updated",
            "Service note": "equipment.serviced",
            "Document linked": "equipment.document_linked",
            "Configuration stored": "configuration.revision_uploaded",
            "QR assigned": "qr.reassigned"
            if row.label_id and row.label.version > 1
            else "qr.assigned",
            "QR retired": "qr.retired",
            "QR released": "qr.released",
        }.get(action)
        if action.endswith("warranty saved"):
            event = "warranty.updated"
            safe["coverage"] = action.split()[0]
    else:
        raise ValueError("Register a typed projection first")
    # Reasons remain in the original protected ledger. Bind without duplicating free text.
    reason = getattr(row, "reason", "")
    if reason:
        safe["reason_mac"] = salted_hmac(
            "jo.reason", reason, algorithm="sha256"
        ).hexdigest()
    return source, actor, customer, entity, subject, event, safe


def next_link():
    # Serialize positions through commit, including correction-only events.
    with connection.cursor() as cur:
        cur.execute("SELECT pg_advisory_xact_lock(7102, 4)")
    last = Audit.objects.order_by("-position").first()
    return (last.position + 1, last.digest) if last else (1, "0" * 64)


@transaction.atomic
def correct(original, replacement, actor, request_id):
    """Associate two durable events. Never accept arbitrary correction payloads."""
    from .policy import is_owner

    if not is_owner(actor):
        raise PermissionError("Owner required")
    if (
        original.position >= replacement.position
        or original.subject != replacement.subject
        or original.entity != replacement.entity
    ):
        raise ValueError("A later event for the same record is required")
    if not replacement.metadata.get("reason_mac"):
        raise ValueError("Record a written reason on the replacement first")
    origin = "correction:" + str(UUID(str(request_id)))
    position, previous = next_link()
    metadata = {"original": str(original.pk), "replacement": str(replacement.pk)}
    existing = Audit.objects.filter(origin=origin).first()
    if existing:
        if existing.metadata != metadata or existing.actor_id != actor.pk:
            raise ValueError("Correction key already used")
        return existing
    row = Audit(
        origin=origin,
        source="foundation.correction",
        action="audit.corrected",
        actor=actor,
        entity=original.entity,
        customer_id=original.customer_id,
        subject=original.subject,
        previous=previous,
        position=position,
        metadata=metadata,
    )
    row.digest = signature(row, None)
    row.save(force_insert=True)
    return row


@transaction.atomic
def publish(row):
    source, actor, customer, entity, subject, event, safe = project(row)
    origin = f"{source}:{getattr(row, 'identity', row.pk)}"
    position, previous = next_link()
    existing = Audit.objects.filter(origin=origin).first()
    if existing:
        return existing
    common = dict(
        position=position,
        created=timezone.now(),
        actor_id=actor,
        source=source,
        customer_id=customer,
        entity=entity,
        subject=subject,
    )
    a = Audit(
        **common, origin=origin, previous=previous, action=row.action, metadata=safe
    )
    b = None
    if event:
        b = Business(
            **common,
            token=origin,
            audit=a,
            action=event,
            metadata={
                k: v
                for k, v in safe.items()
                if not k.endswith("_mac") and k not in ("left","right")
            },
        )
    a.digest = signature(a, b)
    a.save(force_insert=True)
    if b:
        b.save(force_insert=True)
        if source=="projects.event":
            from workflows.engine import project_event
            project_event(b,row)
    return a


@transaction.atomic
def record_history(model, **values):
    row = model.objects.create(**values)
    publish(row)
    return row


AUDIT_EXPORT_TYPES = {
    "internal_report.exported": ("report", False),
    "customer_handover.exported": ("export", True),
}


@transaction.atomic
def record_audit_event(*, actor, action, metadata, customer=None):
    """Append a metadata-only audit event for an export. Never creates a business event."""
    if action not in AUDIT_EXPORT_TYPES:
        raise ValueError("Unregistered audit event action")
    entity, needs_customer = AUDIT_EXPORT_TYPES[action]
    if needs_customer and customer is None:
        raise ValueError("Customer is required for this audit event")
    if customer is not None and needs_customer is False:
        raise ValueError("Unexpected customer for this audit event")
    if not actor or not actor.is_authenticated:
        raise ValueError("Actor is required for this audit event")
    if not isinstance(metadata, dict):
        raise TypeError("Audit metadata must be an object")
    identifier = uuid4()
    position, previous = next_link()
    row = Audit(
        id=identifier,
        origin=f"foundation.export:{identifier}",
        source="foundation.export",
        action=action,
        actor=actor,
        customer=customer,
        entity=entity,
        subject=identifier,
        previous=previous,
        position=position,
        metadata=metadata,
    )
    row.digest = signature(row, None)
    row.save(force_insert=True)
    return row


@transaction.atomic
def platform_event(actor, target, action, outcome):
    """Append a platform checkpoint without a business projection."""
    position, previous = next_link()
    identifier = uuid4()
    row = Audit(id=identifier, origin=f"platform:{identifier}", source="core.platform",
                action=action, actor=actor, entity="platform", subject=target,
                previous=previous, position=position, metadata={"outcome": outcome})
    row.digest = signature(row, None)
    row.save(force_insert=True)
