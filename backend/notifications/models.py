# ruff: noqa: RUF012 - Django Meta options and migration lists are class attributes.

import uuid

from django.db import models as m
from workflows.rules import PRIORITIES

NOTIFICATION_KINDS = (
    "task_ready",
    "reminder",
    "overdue",
    "work_escalated",
    "service_followup",
    "correspondence",
    "vault_expiry",
    "backup_health",
    "test",
)
NOTIFICATION_SOURCE_TYPES = ("task", "website", "service", "renewal", "correspondence", "credential", "platform", "test")
NOTIFICATION_RESOLUTIONS = (
    "source_closed",
    "source_cancelled",
    "source_skipped",
    "condition_cleared",
    "deadline_changed",
    "restricted",
)
DELIVERY_STATUSES = ("queued", "sent", "failed", "cancelled")
DELIVERY_FAILURES = (
    "",
    "network",
    "rate_limited",
    "provider_error",
    "rejected",
    "expired",
)


class AlertOverride(m.Model):
    """Append-only reasoned override for one alert condition fingerprint."""

    id = m.UUIDField(
        primary_key=True, default=uuid.uuid4, editable=False, serialize=False
    )
    alert_key = m.UUIDField(db_index=True)
    fingerprint = m.CharField(max_length=64)
    source_type = m.CharField(max_length=24)
    source_id = m.UUIDField()
    actor = m.ForeignKey("auth.User", related_name="+", on_delete=m.PROTECT)
    reason = m.CharField(max_length=500)
    created = m.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        constraints = [
            m.UniqueConstraint(
                fields=["alert_key", "fingerprint"], name="alert_override_once"
            ),
            m.CheckConstraint(
                condition=m.Q(source_type__in=("task", "website", "service", "renewal")),
                name="alert_override_source",
            ),
            m.CheckConstraint(
                condition=m.Q(fingerprint__regex=r"^[0-9a-f]{64}$"),
                name="alert_override_fingerprint",
            ),
            m.CheckConstraint(
                condition=~m.Q(reason=""),
                name="alert_override_reason",
            ),
        ]


class Notification(m.Model):
    """One personal inbox row per recipient and source event."""

    id = m.UUIDField(
        primary_key=True, default=uuid.uuid4, editable=False, serialize=False
    )
    account = m.ForeignKey("core.Account", related_name="+", on_delete=m.PROTECT)
    kind = m.CharField(max_length=24)
    priority = m.CharField(max_length=20)
    source_type = m.CharField(max_length=24)
    source_id = m.UUIDField()
    subject = m.CharField(max_length=160)
    reference = m.CharField(max_length=32, blank=True)
    target = m.CharField(max_length=200, blank=True)
    source_version = m.PositiveBigIntegerField(null=True, blank=True)
    push_gate = m.CharField(max_length=64, blank=True)
    dedupe_key = m.CharField(max_length=240)
    created = m.DateTimeField(auto_now_add=True, db_index=True)
    read_at = m.DateTimeField(null=True, blank=True)
    dismissed_at = m.DateTimeField(null=True, blank=True)
    resolved_at = m.DateTimeField(null=True, blank=True)
    resolution = m.CharField(max_length=24, blank=True)
    version = m.PositiveBigIntegerField(default=1)

    class Meta:
        constraints = [
            m.UniqueConstraint(
                fields=["account", "dedupe_key"], name="notification_dedupe"
            ),
            m.CheckConstraint(
                condition=m.Q(kind__in=NOTIFICATION_KINDS),
                name="notification_kind",
            ),
            m.CheckConstraint(
                condition=m.Q(priority__in=PRIORITIES),
                name="notification_priority",
            ),
            m.CheckConstraint(
                condition=m.Q(source_type__in=NOTIFICATION_SOURCE_TYPES),
                name="notification_source",
            ),
            m.CheckConstraint(
                condition=m.Q(resolution__in=("", *NOTIFICATION_RESOLUTIONS)),
                name="notification_resolution_code",
            ),
            m.CheckConstraint(
                condition=(
                    m.Q(resolved_at__isnull=True, resolution="")
                    | (m.Q(resolved_at__isnull=False) & ~m.Q(resolution=""))
                ),
                name="notification_resolution_state",
            ),
            m.CheckConstraint(
                condition=(
                    m.Q(read_at__isnull=True) | m.Q(read_at__gte=m.F("created"))
                ),
                name="notification_read_time",
            ),
            m.CheckConstraint(
                condition=(
                    m.Q(dismissed_at__isnull=True)
                    | m.Q(dismissed_at__gte=m.F("created"))
                ),
                name="notification_dismissed_time",
            ),
            m.CheckConstraint(
                condition=(
                    m.Q(resolved_at__isnull=True) | m.Q(resolved_at__gte=m.F("created"))
                ),
                name="notification_resolved_time",
            ),
            m.CheckConstraint(
                condition=(~m.Q(subject="") & ~m.Q(dedupe_key="") & m.Q(version__gt=0)),
                name="notification_values",
            ),
        ]
        indexes = [
            m.Index(fields=["account", "created"], name="notification_inbox"),
            m.Index(
                fields=["account", "resolved_at", "dismissed_at"],
                name="notification_state",
            ),
        ]


class PushSubscription(m.Model):
    """Encrypted browser subscription. Ciphertext stays inside the sender."""

    id = m.UUIDField(
        primary_key=True, default=uuid.uuid4, editable=False, serialize=False
    )
    account = m.ForeignKey("core.Account", related_name="+", on_delete=m.PROTECT)
    label = m.CharField(max_length=80)
    endpoint = m.BinaryField()
    endpoint_hash = m.CharField(max_length=64)
    p256dh = m.BinaryField()
    auth = m.BinaryField()
    created = m.DateTimeField(auto_now_add=True)
    last_seen = m.DateTimeField(null=True, blank=True)
    last_success = m.DateTimeField(null=True, blank=True)
    failures = m.PositiveSmallIntegerField(default=0)
    disabled_at = m.DateTimeField(null=True, blank=True)
    failure = m.CharField(max_length=24, blank=True)
    version = m.PositiveBigIntegerField(default=1)
    generation = m.PositiveBigIntegerField(default=1)

    class Meta:
        constraints = [
            m.UniqueConstraint(
                fields=["endpoint_hash"],
                condition=m.Q(disabled_at__isnull=True),
                name="one_active_push_endpoint",
            ),
            m.CheckConstraint(condition=~m.Q(label=""), name="push_subscription_label"),
            m.CheckConstraint(
                condition=m.Q(endpoint_hash__regex=r"^[0-9a-f]{64}$"),
                name="push_subscription_hash",
            ),
            m.CheckConstraint(
                condition=m.Q(failure__in=DELIVERY_FAILURES),
                name="push_subscription_failure",
            ),
            m.CheckConstraint(
                condition=m.Q(version__gt=0) & m.Q(generation__gt=0),
                name="push_subscription_values",
            ),
        ]


class PushDelivery(m.Model):
    """Per-device delivery state without endpoints or push payloads."""

    id = m.UUIDField(
        primary_key=True, default=uuid.uuid4, editable=False, serialize=False
    )
    notification = m.ForeignKey(
        Notification, related_name="deliveries", on_delete=m.PROTECT
    )
    subscription = m.ForeignKey(
        PushSubscription, related_name="deliveries", on_delete=m.PROTECT
    )
    status = m.CharField(max_length=12, default="queued")
    not_before = m.DateTimeField(null=True, blank=True)
    attempts = m.PositiveSmallIntegerField(default=0)
    next_attempt = m.DateTimeField(null=True, blank=True)
    lease_owner = m.UUIDField(null=True, blank=True)
    lease_expires = m.DateTimeField(null=True, blank=True)
    last_attempt = m.DateTimeField(null=True, blank=True)
    last_status = m.CharField(max_length=12, blank=True)
    failure = m.CharField(max_length=24, blank=True)
    sent_at = m.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            m.UniqueConstraint(
                fields=["notification", "subscription"],
                name="push_delivery_once",
            ),
            m.CheckConstraint(
                condition=m.Q(status__in=DELIVERY_STATUSES),
                name="push_delivery_status",
            ),
            m.CheckConstraint(
                condition=m.Q(failure__in=DELIVERY_FAILURES),
                name="push_delivery_failure",
            ),
            m.CheckConstraint(
                condition=m.Q(attempts__lte=5), name="push_delivery_attempts"
            ),
        ]
        indexes = [m.Index(fields=["status", "next_attempt"], name="push_delivery_due")]


class NotificationLog(m.Model):
    """Protected append-only source row for the audit ledger. Metadata only in projections."""

    id = m.UUIDField(
        primary_key=True, default=uuid.uuid4, editable=False, serialize=False
    )
    actor = m.ForeignKey(
        "auth.User", null=True, blank=True, related_name="+", on_delete=m.PROTECT
    )
    action = m.CharField(max_length=48)
    subject = m.UUIDField(null=True, db_index=True)
    metadata = m.JSONField(default=dict)
    created = m.DateTimeField(auto_now_add=True)
