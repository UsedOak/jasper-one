# ruff: noqa: RUF012
from django.db import migrations, models


def backfill(apps, schema_editor):
    Asset = apps.get_model("equipment", "Asset")
    for row in Asset.objects.all().iterator():
        row.reference = f"EQ-{row.number:06d}"
        row.save(update_fields=["reference"])


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):
    dependencies = [("equipment", "0002_acceptance")]

    operations = [
        migrations.AddField(
            model_name="asset",
            name="reference",
            field=models.CharField(max_length=32, null=True, editable=False),
        ),
        migrations.AddField(
            model_name="asset",
            name="numbering_revision",
            field=models.UUIDField(null=True, blank=True, editable=False),
        ),
        migrations.RunPython(backfill, noop),
        migrations.AlterField(
            model_name="asset",
            name="reference",
            field=models.CharField(max_length=32, unique=True, editable=False),
        ),
    ]
