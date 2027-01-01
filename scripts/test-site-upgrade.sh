#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(psql -At -d postgres -c "SHOW data_directory") == /tmp/pg_virtualenv.*/data/18/regress ]] || exit 1
JASPER_SECRET="$(openssl rand -hex 40)"
export JASPER_SECRET JASPER_HOSTS=localhost JASPER_MODE=development
createdb jasperone
python backend/manage.py migrate customers 0004 --noinput >/dev/null
python backend/manage.py migrate projects 0004 --noinput >/dev/null
python backend/manage.py shell <<'PY'
from django.db import connection, transaction
from django.db.migrations.executor import MigrationExecutor
executor = MigrationExecutor(connection)
apps = executor.loader.project_state([("projects","0004_reference"),("customers","0004_reference")]).apps
Customer = apps.get_model("customers", "Customer")
Site = apps.get_model("projects", "Website")
for i, host in enumerate(["Example.org", "example.org", "unique.example.org"]):
    customer = Customer.objects.create(name=f"Fixture {i}", reference=f"FIX-{i}", status="Client", kind="Business")
    Site.objects.create(customer=customer, name="Fixture", domain=host, platform="WordPress",
                        wordpress=True, metadata={"domainRenewal":"2028-01-15"})
with transaction.atomic():
    executor.migrate([("projects", "0005_site_registry")])
    transaction.set_rollback(True)
assert "projects_sitedomain" not in connection.introspection.table_names()
PY
python backend/manage.py migrate --noinput >/dev/null
python backend/manage.py migrate --noinput >/dev/null
python backend/manage.py shell <<'PY'
from projects.models import SiteDomain, Website, SitePreview
assert SitePreview.objects.filter(image=None,captured=None).count() == 3
assert Website.objects.filter(domain_review=True).count() == 2
assert SiteDomain.objects.get().host == "unique.example.org"
from projects.models import ProviderService, RenewalDecision
assert ProviderService.objects.filter(state="Draft", renewal="2028-01-15", expires=None, payer="Unknown").count()==3
assert not RenewalDecision.objects.exists()
assert Website.objects.filter(wordpress=True, metadata__domainRenewal="2028-01-15").count() == 3
from django.db import connection, transaction
from django.db.migrations.executor import MigrationExecutor
from django.db.migrations.exceptions import IrreversibleError
try:
    with transaction.atomic():
        MigrationExecutor(connection).migrate([("projects","0004_reference")])
        raise AssertionError("Unexpected rollback of populated service terms")
except IrreversibleError:
    pass
assert ProviderService.objects.count()==3
print("Website upgrade, collision review, interruption, repeat and rollback guard passed")
PY
