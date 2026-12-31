"""Only exact, unambiguous routing descriptions. Preserve title and billing verbatim."""
from django.db import migrations


def classify(apps, schema_editor):
    contacts = apps.get_model("customers", "Contact").objects.using(schema_editor.connection.alias)
    for title, key in (
        ("Primary point of contact", "primary"),
        ("IT support / technology contact", "it"),
        ("Photos, video & brand assets", "media"),
        ("Website content / copy", "content"),
    ):
        contacts.filter(role=title, duties=[]).update(duties=[key])


class Migration(migrations.Migration):
    dependencies = [("customers", "0006_logistics")]
    operations = [migrations.RunPython(classify, migrations.RunPython.noop)]
