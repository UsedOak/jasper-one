# ruff: noqa: RUF012
import hashlib
import json
import uuid

from django.db import migrations

WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def seed_document():
    return {
        "schema": 1,
        "business": {
            "display_name": "Jasper IT Solutions",
            "legal_name": "",
            "email": "",
            "phone": "",
            "website": "",
            "address_lines": [],
        },
        "branding": {"accent": "default"},
        "locale": {
            "timezone": "America/New_York",
            "currency": "USD",
            "locale": "en-US",
        },
        "hours": {
            "week": {day: [{"start": "00:00", "end": "24:00"}] for day in WEEKDAYS},
            "holidays": [],
        },
        "defaults": {
            "service": {"priority": None, "category": None, "follow_up_days": None},
            "pricing": {
                "labor_rate_cents": None,
                "after_hours_rate_cents": None,
                "service_call_fee_cents": None,
            },
            "deposit_percent": None,
            "quote_validity_days": None,
            "terms": "",
        },
        "numbering": {
            "customer": {"prefix": "CUS", "min_width": 6},
            "equipment": {"prefix": "EQ", "min_width": 6},
            "project": {"prefix": "PRJ", "min_width": 6},
            "service_ticket": {"prefix": "TKT", "min_width": 6},
            "service_order": {"prefix": "WO", "min_width": 6},
            "service_intake": {"prefix": "REQ", "min_width": 6},
        },
        "categories": [],
        "tags": [],
        "fields": [],
        "preview_policy": {
            "base_domain": "projects.example.test",
            "target_pattern": "{slug}.projects.example.test",
        },
    }


def digest(document):
    encoded = json.dumps(
        document, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def append_seed(apps, schema_editor):
    SettingsRevision = apps.get_model("configuration", "SettingsRevision")
    if SettingsRevision.objects.exists():
        return
    document = seed_document()
    SettingsRevision.objects.create(
        id=uuid.uuid4(),
        version=1,
        schema=1,
        document=document,
        actor=None,
        reason="Initial compatibility settings.",
        source="seed",
        digest=digest(document),
    )


class Migration(migrations.Migration):
    dependencies = [("configuration", "0001_initial")]

    operations = [
        migrations.RunPython(append_seed, migrations.RunPython.noop),
        migrations.RunSQL(
            """
            CREATE FUNCTION retain_settings_history() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
                IF TG_OP='DELETE' OR TG_OP='UPDATE' THEN
                    RAISE EXCEPTION 'Retain settings revisions and history';
                END IF;
                RETURN NEW;
            END $$;
            CREATE TRIGGER settings_revision_immutable BEFORE UPDATE OR DELETE ON configuration_settingsrevision
                FOR EACH ROW EXECUTE FUNCTION retain_settings_history();
            CREATE TRIGGER settings_log_immutable BEFORE UPDATE OR DELETE ON configuration_settingslog
                FOR EACH ROW EXECUTE FUNCTION retain_settings_history();
            CREATE FUNCTION retain_settings_definition() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN
                IF TG_OP='DELETE' THEN
                    RAISE EXCEPTION 'Archive settings definitions instead of deleting them';
                END IF;
                RETURN NEW;
            END $$;
            CREATE TRIGGER category_definition_retained BEFORE DELETE ON configuration_categorydefinition
                FOR EACH ROW EXECUTE FUNCTION retain_settings_definition();
            CREATE TRIGGER tag_definition_retained BEFORE DELETE ON configuration_tagdefinition
                FOR EACH ROW EXECUTE FUNCTION retain_settings_definition();
            CREATE TRIGGER field_definition_retained BEFORE DELETE ON configuration_fielddefinition
                FOR EACH ROW EXECUTE FUNCTION retain_settings_definition();
            """,
            """
            DROP FUNCTION retain_settings_history() CASCADE;
            DROP FUNCTION retain_settings_definition() CASCADE;
            """,
        ),
    ]
