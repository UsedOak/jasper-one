#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(psql -XAt -d postgres -c 'SHOW data_directory') == /tmp/pg_virtualenv.*/data/18/regress ]]
root=$(mktemp -d)
trap 'rm -rf -- "$root"' EXIT
JASPER_SECRET=$(openssl rand -hex 40)
export JASPER_SECRET JASPER_MODE=development JASPER_HOSTS=localhost JASPER_STORAGE="$root"
createdb jasperone
python backend/manage.py makemigrations --check --dry-run
python backend/manage.py shell <<'PY'
from django.db import connection, transaction
from django.db.migrations.executor import MigrationExecutor
executor=MigrationExecutor(connection)
executor.migrate([target for target in executor.loader.graph.leaf_nodes() if target[0]!="finance"])
for name in ("0001_initial","0002_integrity","0003_paymentreview_paymentshare_and_more","0004_source_claims"):
    if name == "0004_source_claims":
        from datetime import date
        old=executor.loader.project_state([("finance","0003_paymentreview_paymentshare_and_more")]).apps
        start=date(2026,1,31)
        schedule=old.get_model("finance","Schedule").objects.create(vendor="Synthetic",category="Hosting",cents=4800,anchor=start,interval=12)
        for year,state in enumerate(("Draft","Reversed","Posted"),2026):
            item=old.get_model("finance","Occurrence").objects.create(schedule=schedule,nominal=start.replace(year=year),expected=4800,state="Recorded")
            old.get_model("finance","Expense").objects.create(reference="Synthetic-"+state,occurrence=item,vendor="Synthetic",category="Hosting",cents=4800,paid=start,status=state)
    with transaction.atomic():
        executor=MigrationExecutor(connection)
        executor.migrate([("finance",name)])
        transaction.set_rollback(True)
    executor=MigrationExecutor(connection)
    assert ("finance",name) not in executor.loader.applied_migrations
    executor.migrate([("finance",name)])
from finance.models import SourceClaim,Occurrence
assert SourceClaim.objects.filter(released=None).count()==2
assert Occurrence.objects.filter(state="Review").count()==2
assert SourceClaim.objects.get(expense__status="Reversed").released
PY
python backend/manage.py migrate --noinput
psql -Xq -v ON_ERROR_STOP=1 -d jasperone -c "CREATE ROLE jasperone"
psql -Xq -v ON_ERROR_STOP=1 -d jasperone -f scripts/runtime.sql
python backend/manage.py shell -c 'from django.contrib.auth.models import User;User.objects.create_superuser("SyntheticFinance")'
PGOPTIONS="-c role=jasperone" python backend/manage.py shell <<'PY'
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from rest_framework.test import APIRequestFactory,force_authenticate
from finance.api import finance,upload,receipt
from finance.models import Receipt
from files.models import Node
from files import storage
from configuration.calendar import today
from uuid import uuid4
from foundation.ledger import verify
actor=User.objects.get(username="SyntheticFinance")
factory=APIRequestFactory()
def run(view,r,*args):
    force_authenticate(r,user=actor)
    response=view(r,*args)
    assert response.status_code==200
    return response
request=factory.post('/api/finance',dict(action='expense',intent=str(uuid4()),vendor='Lab',paid=str(today()),
    amount='48',confirmed=True,category='Hosting',splits=[dict(kind='overhead',amount='48')]),format='json',secure=True)
row=run(finance,request).data
data=b'Synthetic evidence'
request=factory.post('/api/finance/receipt',dict(file=SimpleUploadedFile('synthetic.txt',data),
    expense=row['id'],intent=str(uuid4()),digest=storage.sha(data)),format='multipart',secure=True)
record=run(upload,request).data
assert run(receipt,factory.get('/api/finance/receipt/',secure=True),record['id']).content==data
assert not Node.objects.exists() and Receipt.objects.count()==1
assert storage.usage(verify=True)['orphan']==0
with connection.cursor() as cursor:
    for table in ('finance_receipt','finance_revision','finance_allocation','finance_paymentreview','finance_paymentshare'):
        cursor.execute("SELECT has_table_privilege(current_user,%s,'UPDATE,DELETE')",[table])
        assert not cursor.fetchone()[0]
verify()
print("Finance runtime receipt, history, role and integrity checks passed")
PY
python backend/manage.py migrate --noinput
python backend/manage.py shell <<'PY'
from django.db import connection,transaction
from django.db.migrations.executor import MigrationExecutor
from django.db.migrations.exceptions import IrreversibleError
from finance.models import Receipt
try:
    with transaction.atomic():
        MigrationExecutor(connection).migrate([("finance",None)])
        raise AssertionError('Populated reverse was accepted')
except IrreversibleError:
    pass
assert Receipt.objects.count()==1
print("Finance interruption, retry, repeat and populated reversal checks passed")
PY
