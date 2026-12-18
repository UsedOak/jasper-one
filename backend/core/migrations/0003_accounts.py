import uuid
from django.db import migrations, models as m


class Migration(migrations.Migration):
    dependencies = [("core", "0002_username_identity")]
    operations = [
        migrations.AddField("event", "target", m.UUIDField(null=True)),
        migrations.CreateModel(name="Account", fields=[
            ("id", m.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)),
            ("user", m.OneToOneField("auth.User", on_delete=m.PROTECT)),
            ("display", m.CharField(max_length=100)),
            ("photo", m.BinaryField(default=bytes)),
            ("retired", m.BooleanField(default=False)),
            ("required", m.BooleanField(default=False)),
            ("generation", m.PositiveBigIntegerField(default=1)),
            ("version", m.PositiveBigIntegerField(default=1)),
            ("theme", m.CharField(max_length=8, default="system")),
            ("landing", m.CharField(max_length=24, default="/")),
            ("activity", m.BooleanField(default=True)),
            ("notifications", m.JSONField(default=dict)),
        ]),
        migrations.RunSQL("""
        LOCK TABLE auth_user IN ACCESS EXCLUSIVE MODE;
        DO $$ BEGIN
          IF EXISTS (SELECT FROM auth_user) AND
             ((SELECT count(*) FROM auth_user WHERE is_superuser) <> 1 OR
              NOT EXISTS (SELECT FROM auth_user WHERE is_staff AND is_superuser AND is_active))
          THEN RAISE EXCEPTION 'Expected one active owner. Review accounts before upgrade.'; END IF;
        END $$;
        CREATE UNIQUE INDEX jo_single_admin ON auth_user(is_superuser) WHERE is_superuser;
        INSERT INTO core_account
          (id,user_id,display,photo,retired,required,generation,version,theme,landing,activity,notifications)
          SELECT gen_random_uuid(),id,left(username,100), '',false,false,1,1,'system','/',true,'{}'
          FROM auth_user WHERE is_superuser;
        CREATE FUNCTION jo_identity_guard() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          IF TG_OP='DELETE' THEN RAISE EXCEPTION 'Retain account identity'; END IF;
          IF TG_TABLE_NAME='auth_user' THEN
            IF TG_OP='INSERT' THEN
              IF NEW.is_superuser AND (current_user='jasperone' OR NOT NEW.is_staff OR NOT NEW.is_active)
              THEN RAISE EXCEPTION 'Use owner bootstrap'; END IF;
              RETURN NEW;
            END IF;
            IF OLD.id<>NEW.id OR OLD.is_superuser<>NEW.is_superuser OR OLD.is_staff<>NEW.is_staff
              OR OLD.username COLLATE "C" <> NEW.username COLLATE "C"
              OR (OLD.is_superuser AND NOT NEW.is_active)
              OR (NEW.is_active AND EXISTS(SELECT FROM core_account WHERE user_id=NEW.id AND retired))
            THEN RAISE EXCEPTION 'Protected account' USING ERRCODE='23514'; END IF;
          ELSE
            IF OLD.id<>NEW.id OR OLD.user_id<>NEW.user_id OR OLD.retired OR NEW.generation<OLD.generation
              OR (NEW.retired AND EXISTS(SELECT FROM auth_user WHERE id=NEW.user_id AND (is_active OR is_superuser)))
              OR (NEW.required AND EXISTS(SELECT FROM auth_user WHERE id=NEW.user_id AND is_superuser))
            THEN RAISE EXCEPTION 'Protected profile'; END IF;
          END IF;
          RETURN NEW;
        END $$;
        CREATE TRIGGER jo_user BEFORE INSERT OR UPDATE OR DELETE ON auth_user
          FOR EACH ROW EXECUTE FUNCTION jo_identity_guard();
        CREATE TRIGGER jo_account BEFORE UPDATE OR DELETE ON core_account
          FOR EACH ROW EXECUTE FUNCTION jo_identity_guard();
        CREATE FUNCTION jo_bootstrap() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
          INSERT INTO core_account
          (id,user_id,display,photo,retired,required,generation,version,theme,landing,activity,notifications)
          VALUES(gen_random_uuid(),NEW.id,left(NEW.username,100),'',false,false,1,1,'system','/',true,'{}');
          RETURN NEW;
        END $$;
        CREATE TRIGGER jo_admin_profile AFTER INSERT ON auth_user
            FOR EACH ROW WHEN (NEW.is_superuser) EXECUTE FUNCTION jo_bootstrap();
        """, """DROP FUNCTION jo_bootstrap() CASCADE; DROP FUNCTION jo_identity_guard() CASCADE;
                DROP INDEX jo_single_admin;"""),
    ]
