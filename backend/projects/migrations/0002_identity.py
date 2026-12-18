from django.db import migrations

class Migration(migrations.Migration):
    dependencies=[("projects","0001_initial")]
    operations=[migrations.RunSQL("""
    CREATE FUNCTION protect_project_identity() RETURNS trigger LANGUAGE plpgsql AS $$
    BEGIN
        IF TG_OP='DELETE' OR NEW.id<>OLD.id OR NEW.created<>OLD.created
            OR (to_jsonb(NEW)->'number') IS DISTINCT FROM (to_jsonb(OLD)->'number')
            OR TG_TABLE_NAME='projects_event' THEN
            RAISE EXCEPTION 'Preserve project identity and history';
        END IF;
        RETURN NEW;
    END $$;
    """+"".join(f"CREATE TRIGGER protect_identity BEFORE UPDATE OR DELETE ON projects_{table} FOR EACH ROW EXECUTE FUNCTION protect_project_identity();" for table in ("project","website","event","milestone","deployment","configuration","material")),
    "DROP FUNCTION protect_project_identity() CASCADE")]
