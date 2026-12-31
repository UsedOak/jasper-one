#!/bin/bash
# Populate the schema shipped in 1.4.0, then resume a partially applied upgrade.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(psql -XAt -d postgres -c "SHOW data_directory") == /tmp/pg_virtualenv.*/data/18/regress ]]
createdb jasperone
JASPER_SECRET="$(openssl rand -hex 40)"
export JASPER_SECRET JASPER_MODE=development JASPER_HOSTS=localhost
python backend/manage.py shell <<'PY'
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

executor=MigrationExecutor(connection)
current=executor.loader.graph.leaf_nodes()
base=[key for key in current if key[0] not in ("customers","files")]
base.extend([("customers","0004_reference"),("files","0002_identities")])
executor.migrate(base)
old=executor.loader.project_state(base).apps
Customer=old.get_model("customers","Customer")
Contact=old.get_model("customers","Contact")
person=old.get_model("customers","Person").objects.create(name="Synthetic")
a,b=[Customer.objects.create(name=name,kind="Business",status="Client",reference=f"CUS-{i:06}") for i,name in enumerate(("One","Two"),1)]
primary=Contact.objects.create(customer=a,person=person,role="Primary point of contact",billing=True)
archived=Contact.objects.create(customer=b,person=person,role="Director",archived=True)
node=old.get_model("files","Node").objects.create(name="Synthetic")
link=old.get_model("files","Link").objects.create(customer=a,node=node)
executor=MigrationExecutor(connection)
executor.migrate([("customers","0005_responsibilities")])
for _ in range(2):
    executor=MigrationExecutor(connection)
    executor.migrate(current)
from customers.models import Contact
from files.models import Link
from importlib import import_module
from django.apps import apps
with connection.schema_editor() as editor:
    import_module("customers.migrations.0007_exact_responsibilities").classify(apps,editor)
first=Contact.objects.get(pk=primary.pk)
second=Contact.objects.get(pk=archived.pk)
assert first.duties==["primary"] and first.billing and first.role==primary.role
assert second.duties==[] and second.archived and second.role=="Director"
assert first.person_id==second.person_id==person.pk
assert not Link.objects.get(identity=link.identity,customer_id=a.pk,node_id=node.pk).tags.exists()
print("Customer upgrade verified with archived, shared, billing and company-wide records.")
PY
