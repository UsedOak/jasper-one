# ruff: noqa: RUF012
from django.db import migrations, models

PREFIX = {"ticket": "TKT", "order": "WO", "intake": "REQ"}


def backfill(apps, schema_editor):
    Record = apps.get_model("service", "Record")
    schema_editor.execute("ALTER TABLE service_record DISABLE TRIGGER service_identity")
    try:
        for row in Record.objects.all().iterator():
            schema_editor.execute(
                "UPDATE service_record SET reference = %s WHERE id = %s",
                [f"{PREFIX[row.kind]}-{row.number:06d}", row.pk],
            )
    finally:
        schema_editor.execute(
            "ALTER TABLE service_record ENABLE TRIGGER service_identity"
        )


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):
    dependencies = [("service", "0003_routing")]

    operations = [
        migrations.AddField(
            model_name="record",
            name="reference",
            field=models.CharField(max_length=32, null=True, editable=False),
        ),
        migrations.AddField(
            model_name="record",
            name="numbering_revision",
            field=models.UUIDField(null=True, blank=True, editable=False),
        ),
        migrations.RunPython(backfill, noop),
        migrations.AlterField(
            model_name="record",
            name="reference",
            field=models.CharField(max_length=32, unique=True, editable=False),
        ),
    ]
