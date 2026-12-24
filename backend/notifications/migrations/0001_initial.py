# ruff: noqa: RUF012

import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL)]

    operations = [
        migrations.CreateModel(
            name="AlertOverride",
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
                ("alert_key", models.UUIDField(db_index=True)),
                ("fingerprint", models.CharField(max_length=64)),
                ("source_type", models.CharField(max_length=24)),
                ("source_id", models.UUIDField()),
                ("reason", models.CharField(max_length=500)),
                ("created", models.DateTimeField(auto_now_add=True, db_index=True)),
                (
                    "actor",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(
                        fields=("alert_key", "fingerprint"),
                        name="alert_override_once",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(
                            ("source_type__in", ("task", "website", "service"))
                        ),
                        name="alert_override_source",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("fingerprint__regex", "^[0-9a-f]{64}$")),
                        name="alert_override_fingerprint",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("reason", ""), _negated=True),
                        name="alert_override_reason",
                    ),
                ]
            },
        ),
        migrations.CreateModel(
            name="NotificationLog",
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
                ("action", models.CharField(max_length=48)),
                ("subject", models.UUIDField(db_index=True, null=True)),
                ("metadata", models.JSONField(default=dict)),
                ("created", models.DateTimeField(auto_now_add=True)),
                (
                    "actor",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="+",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
        ),
        migrations.RunSQL(
            """
            CREATE FUNCTION notifications_append_only() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN RAISE EXCEPTION 'Append-only notification history'; END $$;
            CREATE TRIGGER alert_override_history BEFORE UPDATE OR DELETE ON notifications_alertoverride
              FOR EACH ROW EXECUTE FUNCTION notifications_append_only();
            CREATE TRIGGER notification_log_history BEFORE UPDATE OR DELETE ON notifications_notificationlog
              FOR EACH ROW EXECUTE FUNCTION notifications_append_only();
            """,
            """
            DROP TRIGGER notification_log_history ON notifications_notificationlog;
            DROP TRIGGER alert_override_history ON notifications_alertoverride;
            DROP FUNCTION notifications_append_only();
            """,
        ),
    ]
