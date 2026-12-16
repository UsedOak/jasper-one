from django.db import migrations

# Keep the auth model, password hashes and canonical display spelling intact.
# The column collation also governs exact lookup, Model.full_clean and UNIQUE.
class Migration(migrations.Migration):
    dependencies = [("auth", "0012_alter_user_first_name_max_length"),
                    ("core", "0001_initial")]
    operations = [
        migrations.RunSQL("""
            CREATE COLLATION jasper_username (
                provider = icu, locale = 'und-u-ks-level2', deterministic = false
            );
            LOCK TABLE auth_user IN ACCESS EXCLUSIVE MODE;
            DO $$
            BEGIN
                IF EXISTS (SELECT 1 FROM auth_user GROUP BY username COLLATE jasper_username
                           HAVING count(*) > 1) THEN
                    RAISE EXCEPTION 'Username collision. Owner review required before migration.';
                END IF;
            END $$;
            DROP INDEX IF EXISTS auth_user_username_6821ab7c_like;
            ALTER TABLE auth_user ALTER COLUMN username TYPE varchar(150)
                COLLATE jasper_username;
        """, """
            ALTER TABLE auth_user ALTER COLUMN username TYPE varchar(150) COLLATE "default";
            CREATE INDEX auth_user_username_6821ab7c_like ON auth_user (username varchar_pattern_ops);
            DROP COLLATION jasper_username;
        """)
    ]
