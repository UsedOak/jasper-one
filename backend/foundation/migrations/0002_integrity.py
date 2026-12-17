from django.db import migrations

# Owner-only schema operations. Ordinary runtime grants cannot disable these guards.
immutable = (
    "foundation_audit",
    "foundation_business",
    "customers_activity",
    "customers_merge",
    "equipment_event",
    "equipment_attachment",
    "equipment_backup",
    "files_revision",
    "files_event",
    "files_blob",
    "core_event",
)
identities = (
    "customers_contact",
    "customers_person",
    "customers_location",
    "customers_opportunity",
    "files_node",
    "equipment_warranty",
    "equipment_label",
)
search = {
    "customers_customer": ["name", "legal_name", "website"],
    "customers_person": ["name"],
    "equipment_asset": ["name", "manufacturer", "model", "serial", "mac"],
    "files_node": ["name"],
    "equipment_label": ["payload"],
}
forward = """
CREATE EXTENSION IF NOT EXISTS pg_trgm;
ALTER TABLE customers_location ADD CONSTRAINT jo_location_owner UNIQUE (id, customer_id);
ALTER TABLE equipment_asset ADD CONSTRAINT jo_asset_owner FOREIGN KEY(location_id,customer_id)
 REFERENCES customers_location(id,customer_id) DEFERRABLE INITIALLY DEFERRED;
ALTER TABLE equipment_attachment ADD CONSTRAINT jo_attachment_asset UNIQUE(id,asset_id);
ALTER TABLE equipment_warranty ADD CONSTRAINT jo_warranty_asset FOREIGN KEY(document_id,asset_id)
 REFERENCES equipment_attachment(id,asset_id) DEFERRABLE INITIALLY DEFERRED;
CREATE FUNCTION jo_keep_link() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN IF NEW.identity IS DISTINCT FROM OLD.identity THEN RAISE EXCEPTION 'Permanent link identity'; END IF;
RETURN NEW; END $$;
CREATE TRIGGER jo_link BEFORE UPDATE OF identity ON files_link FOR EACH ROW EXECUTE FUNCTION jo_keep_link();
CREATE FUNCTION jo_reject_history_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'Append-only Jasper One record'; END $$;
CREATE FUNCTION jo_keep_identity() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN IF NEW.id IS DISTINCT FROM OLD.id THEN RAISE EXCEPTION 'Permanent Jasper One identity'; END IF;
RETURN NEW; END $$;
"""
reverse = """
DROP TRIGGER jo_link ON files_link;
DROP FUNCTION jo_keep_link();
ALTER TABLE equipment_warranty DROP CONSTRAINT jo_warranty_asset;
ALTER TABLE equipment_attachment DROP CONSTRAINT jo_attachment_asset;
ALTER TABLE equipment_asset DROP CONSTRAINT jo_asset_owner;
ALTER TABLE customers_location DROP CONSTRAINT jo_location_owner;
"""
for table in immutable:
    forward += f"CREATE TRIGGER jo_history BEFORE UPDATE OR DELETE ON {table} FOR EACH ROW EXECUTE FUNCTION jo_reject_history_change();"
    reverse += f"DROP TRIGGER jo_history ON {table};"
for table in identities:
    forward += f"CREATE TRIGGER jo_identity BEFORE UPDATE OF id ON {table} FOR EACH ROW EXECUTE FUNCTION jo_keep_identity();"
    reverse += f"DROP TRIGGER jo_identity ON {table};"
for table, columns in search.items():
    for field in columns:
        name = f"jo_{table}_{field}_trgm"
        forward += (
            f"CREATE INDEX {name} ON {table} USING gin (lower({field}) gin_trgm_ops);"
        )
        reverse += f"DROP INDEX {name};"
reverse += "DROP FUNCTION jo_reject_history_change(); DROP FUNCTION jo_keep_identity();"


class Migration(migrations.Migration):
    dependencies = [
        ("foundation", "0001_initial"),
        ("equipment", "0001_initial"),
        ("files", "0002_identities"),
        ("core", "0002_username_identity"),
    ]
    operations = [migrations.RunSQL(forward, reverse)]
