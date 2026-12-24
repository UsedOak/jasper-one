# ruff: noqa: RUF012
from django.db import migrations, models


def backfill(apps, schema_editor):
    Customer = apps.get_model("customers", "Customer")
    for row in Customer.objects.all().iterator():
        row.reference = f"CUS-{row.serial:06d}"
        row.save(update_fields=["reference"])


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):
    dependencies = [("customers", "0003_acceptance")]

    operations = [
        migrations.AddField(
            model_name="customer",
            name="reference",
            field=models.CharField(max_length=32, null=True, editable=False),
        ),
        migrations.AddField(
            model_name="customer",
            name="numbering_revision",
            field=models.UUIDField(null=True, blank=True, editable=False),
        ),
        migrations.RunPython(backfill, noop),
        migrations.AlterField(
            model_name="customer",
            name="reference",
            field=models.CharField(max_length=32, unique=True, editable=False),
        ),
    ]
