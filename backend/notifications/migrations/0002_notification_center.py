# ruff: noqa: RUF012

import uuid

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0012_account_dashboard"),
        ("notifications", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="Notification",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("kind", models.CharField(max_length=24)),
                ("priority", models.CharField(max_length=20)),
                ("source_type", models.CharField(max_length=24)),
                ("source_id", models.UUIDField()),
                ("subject", models.CharField(max_length=160)),
                ("reference", models.CharField(blank=True, max_length=32)),
                ("target", models.CharField(blank=True, max_length=200)),
                (
                    "source_version",
                    models.PositiveBigIntegerField(blank=True, null=True),
                ),
                ("dedupe_key", models.CharField(max_length=240)),
                ("created", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("read_at", models.DateTimeField(blank=True, null=True)),
                ("dismissed_at", models.DateTimeField(blank=True, null=True)),
                ("resolved_at", models.DateTimeField(blank=True, null=True)),
                ("resolution", models.CharField(blank=True, max_length=24)),
                ("version", models.PositiveBigIntegerField(default=1)),
                (
                    "account",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to="core.account",
                    ),
                ),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(
                        fields=("account", "dedupe_key"),
                        name="notification_dedupe",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            (
                                "kind__in",
                                (
                                    "task_ready",
                                    "reminder",
                                    "overdue",
                                    "work_escalated",
                                    "service_followup",
                                ),
                            )
                        ),
                        name="notification_kind",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            (
                                "priority__in",
                                (
                                    "Critical",
                                    "High",
                                    "Standard",
                                    "Informational",
                                ),
                            )
                        ),
                        name="notification_priority",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            ("source_type__in", ("task", "website", "service"))
                        ),
                        name="notification_source",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            (
                                "resolution__in",
                                (
                                    "",
                                    "source_closed",
                                    "source_cancelled",
                                    "source_skipped",
                                    "condition_cleared",
                                    "deadline_changed",
                                    "restricted",
                                ),
                            )
                        ),
                        name="notification_resolution_code",
                    ),
                    models.CheckConstraint(
                        condition=(
                            models.Q(("resolution", ""), resolved_at__isnull=True)
                            | (
                                models.Q(resolved_at__isnull=False)
                                & models.Q(("resolution", ""), _negated=True)
                            )
                        ),
                        name="notification_resolution_state",
                    ),
                    models.CheckConstraint(
                        condition=(
                            models.Q(read_at__isnull=True)
                            | models.Q(read_at__gte=models.F("created"))
                        ),
                        name="notification_read_time",
                    ),
                    models.CheckConstraint(
                        condition=(
                            models.Q(dismissed_at__isnull=True)
                            | models.Q(dismissed_at__gte=models.F("created"))
                        ),
                        name="notification_dismissed_time",
                    ),
                    models.CheckConstraint(
                        condition=(
                            models.Q(resolved_at__isnull=True)
                            | models.Q(resolved_at__gte=models.F("created"))
                        ),
                        name="notification_resolved_time",
                    ),
                    models.CheckConstraint(
                        condition=(
                            models.Q(("subject", ""), _negated=True)
                            & models.Q(("dedupe_key", ""), _negated=True)
                            & models.Q(version__gt=0)
                        ),
                        name="notification_values",
                    ),
                ],
                "indexes": [
                    models.Index(
                        fields=["account", "created"],
                        name="notification_inbox",
                    ),
                    models.Index(
                        fields=["account", "resolved_at", "dismissed_at"],
                        name="notification_state",
                    ),
                ],
            },
        ),
        migrations.CreateModel(
            name="PushSubscription",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("label", models.CharField(max_length=80)),
                ("endpoint", models.BinaryField()),
                ("endpoint_hash", models.CharField(max_length=64)),
                ("p256dh", models.BinaryField()),
                ("auth", models.BinaryField()),
                ("created", models.DateTimeField(auto_now_add=True)),
                ("last_seen", models.DateTimeField(blank=True, null=True)),
                ("last_success", models.DateTimeField(blank=True, null=True)),
                ("failures", models.PositiveSmallIntegerField(default=0)),
                ("disabled_at", models.DateTimeField(blank=True, null=True)),
                ("failure", models.CharField(blank=True, max_length=24)),
                (
                    "account",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to="core.account",
                    ),
                ),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(
                        condition=models.Q(disabled_at__isnull=True),
                        fields=("endpoint_hash",),
                        name="one_active_push_endpoint",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("label", ""), _negated=True),
                        name="push_subscription_label",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("endpoint_hash__regex", "^[0-9a-f]{64}$")),
                        name="push_subscription_hash",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            (
                                "failure__in",
                                (
                                    "",
                                    "network",
                                    "rate_limited",
                                    "provider_error",
                                    "rejected",
                                    "expired",
                                ),
                            )
                        ),
                        name="push_subscription_failure",
                    ),
                ]
            },
        ),
        migrations.CreateModel(
            name="PushDelivery",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4,
                        editable=False,
                        primary_key=True,
                        serialize=False,
                    ),
                ),
                ("status", models.CharField(default="queued", max_length=12)),
                ("not_before", models.DateTimeField(blank=True, null=True)),
                ("attempts", models.PositiveSmallIntegerField(default=0)),
                ("next_attempt", models.DateTimeField(blank=True, null=True)),
                ("lease_owner", models.UUIDField(blank=True, null=True)),
                ("lease_expires", models.DateTimeField(blank=True, null=True)),
                ("last_attempt", models.DateTimeField(blank=True, null=True)),
                ("last_status", models.CharField(blank=True, max_length=12)),
                ("failure", models.CharField(blank=True, max_length=24)),
                ("sent_at", models.DateTimeField(blank=True, null=True)),
                (
                    "notification",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="deliveries",
                        to="notifications.notification",
                    ),
                ),
                (
                    "subscription",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="deliveries",
                        to="notifications.pushsubscription",
                    ),
                ),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(
                        fields=("notification", "subscription"),
                        name="push_delivery_once",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            (
                                "status__in",
                                ("queued", "sent", "failed", "cancelled"),
                            )
                        ),
                        name="push_delivery_status",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            (
                                "failure__in",
                                (
                                    "",
                                    "network",
                                    "rate_limited",
                                    "provider_error",
                                    "rejected",
                                    "expired",
                                ),
                            )
                        ),
                        name="push_delivery_failure",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("attempts__lte", 5)),
                        name="push_delivery_attempts",
                    ),
                ],
                "indexes": [
                    models.Index(
                        fields=["status", "next_attempt"],
                        name="push_delivery_due",
                    )
                ],
            },
        ),
    ]
