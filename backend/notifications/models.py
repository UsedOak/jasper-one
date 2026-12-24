# ruff: noqa: RUF012 - Django Meta options and migration lists are class attributes.

import uuid

from django.db import models as m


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
                condition=m.Q(source_type__in=("task", "website", "service")),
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
