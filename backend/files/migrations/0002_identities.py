from django.contrib.postgres.functions import RandomUUID
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("files", "0001_initial")]
    operations = [
        migrations.AddField(
            model_name=model,
            name="identity",
            field=models.UUIDField(
                unique=True, editable=False, db_default=RandomUUID()
            ),
        )
        for model in ("blob", "event", "link", "revision")
    ]
