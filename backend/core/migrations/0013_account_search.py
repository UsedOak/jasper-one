# ruff: noqa: RUF012
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("core", "0012_account_dashboard")]
    operations = [
        migrations.AddField(
            model_name="account",
            name="search",
            field=models.JSONField(default=dict),
        ),
        migrations.RunSQL(
            """
            CREATE OR REPLACE FUNCTION jo_bootstrap() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
              INSERT INTO core_account
              (id,user_id,display,photo,retired,required,generation,version,theme,landing,activity,notifications,dashboard,search)
              VALUES(gen_random_uuid(),NEW.id,left(NEW.username,100),'',false,false,1,1,'system','/',true,'{}','{}','{}');
              RETURN NEW;
            END $$;
            """,
            """
            CREATE OR REPLACE FUNCTION jo_bootstrap() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
              INSERT INTO core_account
              (id,user_id,display,photo,retired,required,generation,version,theme,landing,activity,notifications,dashboard)
              VALUES(gen_random_uuid(),NEW.id,left(NEW.username,100),'',false,false,1,1,'system','/',true,'{}','{}');
              RETURN NEW;
            END $$;
            """,
        ),
    ]
