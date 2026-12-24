# ruff: noqa: RUF012
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("service", "0004_reference")]

    operations = [
        migrations.AddField(
            model_name="event",
            name="request_key",
            field=models.UUIDField(null=True, blank=True, editable=False),
        ),
        migrations.AddConstraint(
            model_name="event",
            constraint=models.UniqueConstraint(
                fields=("record", "actor", "action", "request_key"),
                condition=models.Q(request_key__isnull=False),
                name="service_event_key",
            ),
        ),
    ]
