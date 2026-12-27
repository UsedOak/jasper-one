from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0013_account_search")]
    operations = [
        migrations.AddField(
            model_name="account",
            name="vault_access",
            field=models.BooleanField(default=False, db_default=False),
        ),
    ]
