from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("workflows", "0002_service_subjects")]  # noqa: RUF012

    operations = [  # noqa: RUF012
        migrations.AddField(
            model_name="task",
            name="escalated",
            field=models.DateTimeField(db_index=True, null=True),
        ),
    ]
