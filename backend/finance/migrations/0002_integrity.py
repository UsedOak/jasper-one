from django.db import migrations


def guard(apps,editor):
    from django.db.migrations.exceptions import IrreversibleError
    for model in apps.get_app_config("finance").get_models():
        if model.objects.using(editor.connection.alias).exists():
            raise IrreversibleError("Financial records exist. Use a compatible forward migration.")


class Migration(migrations.Migration):
    dependencies=[("finance","0001_initial")]
    operations=[
        migrations.RunSQL("""
        CREATE FUNCTION finance_preserve() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            IF TG_OP='DELETE' OR TG_TABLE_NAME IN ('finance_receipt','finance_revision',
                'finance_mileage','finance_allocation') OR NEW.id<>OLD.id OR NEW.created<>OLD.created THEN
                RAISE EXCEPTION 'Preserve financial history';
            END IF;
            IF TG_TABLE_NAME='finance_expense' THEN
                IF OLD.status='Reversed' OR NEW.reference<>OLD.reference
                  OR (OLD.status='Posted' AND NEW.status='Draft')
                  OR OLD.credit_id IS DISTINCT FROM NEW.credit_id
                  OR (OLD.renewal_id IS NOT NULL AND OLD.renewal_id IS DISTINCT FROM NEW.renewal_id)
                  OR (OLD.occurrence_id IS NOT NULL AND OLD.occurrence_id IS DISTINCT FROM NEW.occurrence_id) THEN
                    RAISE EXCEPTION 'Preserve posted evidence';
                END IF;
            ELSIF TG_TABLE_NAME='finance_work' AND (to_jsonb(OLD)->>'actor_id')<>(to_jsonb(NEW)->>'actor_id') THEN
                RAISE EXCEPTION 'Preserve labor attribution';
            END IF;
            RETURN NEW;
        END $$;
        """+"".join(
            f"CREATE TRIGGER protect_history BEFORE UPDATE OR DELETE ON finance_{name} FOR EACH ROW EXECUTE FUNCTION finance_preserve();"
            for name in ("expense","allocation","receipt","revision","schedule","occurrence","work","mileage")
        )+"""
        CREATE FUNCTION finance_check_split() RETURNS trigger LANGUAGE plpgsql AS $$
        DECLARE budget numeric; used numeric;
        BEGIN
            IF NEW.expense_id IS NOT NULL THEN
                SELECT cents INTO budget FROM finance_expense WHERE id=NEW.expense_id AND version=NEW.revision FOR UPDATE;
                SELECT SUM(cents) INTO used FROM finance_allocation WHERE expense_id=NEW.expense_id AND revision=NEW.revision;
            ELSIF NEW.schedule_id IS NOT NULL THEN
                SELECT cents INTO budget FROM finance_schedule WHERE id=NEW.schedule_id AND version=NEW.revision FOR UPDATE;
                SELECT SUM(cents) INTO used FROM finance_allocation WHERE schedule_id=NEW.schedule_id AND revision=NEW.revision;
            ELSE
                SELECT expected INTO budget FROM finance_occurrence WHERE id=NEW.occurrence_id AND version=NEW.revision FOR UPDATE;
                SELECT SUM(cents) INTO used FROM finance_allocation WHERE occurrence_id=NEW.occurrence_id AND revision=NEW.revision;
            END IF;
            IF budget IS NULL OR COALESCE(used,0)+NEW.cents>budget THEN
                RAISE EXCEPTION 'Allocation exceeds available amount';
            END IF;
            RETURN NEW;
        END $$;
        CREATE TRIGGER check_split BEFORE INSERT ON finance_allocation FOR EACH ROW EXECUTE FUNCTION finance_check_split();
        ""","DROP FUNCTION finance_check_split() CASCADE; DROP FUNCTION finance_preserve() CASCADE;"),
        migrations.RunPython(migrations.RunPython.noop,guard)
    ]
