# ruff: noqa: RUF012

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("notifications", "0002_notification_center"),
    ]

    operations = [
        migrations.AddField(
            model_name="pushsubscription",
            name="version",
            field=models.PositiveBigIntegerField(default=1),
        ),
        migrations.AddField(
            model_name="pushsubscription",
            name="generation",
            field=models.PositiveBigIntegerField(default=1),
        ),
        migrations.AddConstraint(
            model_name="pushsubscription",
            constraint=models.CheckConstraint(
                condition=models.Q(version__gt=0) & models.Q(generation__gt=0),
                name="push_subscription_values",
            ),
        ),
        migrations.RemoveConstraint(
            model_name="notification",
            name="notification_kind",
        ),
        migrations.AddConstraint(
            model_name="notification",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    (
                        "kind__in",
                        (
                            "task_ready",
                            "reminder",
                            "overdue",
                            "work_escalated",
                            "service_followup",
                            "test",
                        ),
                    )
                ),
                name="notification_kind",
            ),
        ),
        migrations.RemoveConstraint(
            model_name="notification",
            name="notification_source",
        ),
        migrations.AddConstraint(
            model_name="notification",
            constraint=models.CheckConstraint(
                condition=models.Q(
                    ("source_type__in", ("task", "website", "service", "test"))
                ),
                name="notification_source",
            ),
        ),
    ]
