# ruff: noqa: RUF012
from django.db import migrations, models


def backfill(apps, schema_editor):
    Project = apps.get_model("projects", "Project")
    for row in Project.objects.all().iterator():
        row.reference = f"PRJ-{row.number:06d}"
        row.save(update_fields=["reference"])


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):
    dependencies = [("projects", "0003_cancelled")]

    operations = [
        migrations.AddField(
            model_name="project",
            name="reference",
            field=models.CharField(max_length=32, null=True, editable=False),
        ),
        migrations.AddField(
            model_name="project",
            name="numbering_revision",
            field=models.UUIDField(null=True, blank=True, editable=False),
        ),
        migrations.RunPython(backfill, noop),
        migrations.AlterField(
            model_name="project",
            name="reference",
            field=models.CharField(max_length=32, unique=True, editable=False),
        ),
    ]
