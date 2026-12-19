from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("service", "0001_initial")]
    operations = [
        migrations.RunSQL(
            """
          CREATE SEQUENCE service_ticket_seq;
          CREATE SEQUENCE service_order_seq;
          CREATE SEQUENCE service_intake_seq;
          CREATE FUNCTION protect_service_record() RETURNS trigger LANGUAGE plpgsql AS $$
          BEGIN
            IF TG_OP='DELETE' OR TG_TABLE_NAME='service_event' THEN
              RAISE EXCEPTION 'Preserve service history';
            END IF;
            IF TG_OP='UPDATE' AND (
              (NEW.id,NEW.kind,NEW.number,NEW.created,NEW.intent,NEW.fingerprint)
              IS DISTINCT FROM (OLD.id,OLD.kind,OLD.number,OLD.created,OLD.intent,OLD.fingerprint)
              OR (OLD.ticket_id IS NOT NULL AND NEW.ticket_id IS DISTINCT FROM OLD.ticket_id)
              OR NEW.version<>OLD.version+1
            ) THEN RAISE EXCEPTION 'Invalid service change'; END IF;
            IF NEW.ticket_id IS NOT NULL AND NOT EXISTS
              (SELECT FROM service_record WHERE id=NEW.ticket_id AND kind='ticket'
               AND (NEW.kind='intake' OR customer_id=NEW.customer_id)) THEN
              RAISE EXCEPTION 'Invalid originating ticket';
            END IF;
            RETURN NEW;
          END $$;
          CREATE TRIGGER service_identity BEFORE INSERT OR UPDATE OR DELETE ON service_record
            FOR EACH ROW EXECUTE FUNCTION protect_service_record();
          CREATE TRIGGER service_history BEFORE UPDATE OR DELETE ON service_event
            FOR EACH ROW EXECUTE FUNCTION protect_service_record();
        """,
            """
          DROP FUNCTION protect_service_record() CASCADE;
          DROP SEQUENCE service_ticket_seq, service_order_seq, service_intake_seq;
        """,
        )
    ]
