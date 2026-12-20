#!/bin/bash
# Exercise the application inbox with ten deliveries per batch and repeated message IDs.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(psql -XAt -d postgres -c 'SHOW data_directory') == /tmp/pg_virtualenv.*/data/18/regress ]]
createdb jasperone
JASPER_SECRET="$(openssl rand -hex 40)"
CREDENTIALS_DIRECTORY="$(mktemp -d /tmp/jo-fixture-XXXXXXXX)"
trap 'rm -rf -- "$CREDENTIALS_DIRECTORY"' EXIT
umask 077
openssl rand 32 > "$CREDENTIALS_DIRECTORY/vault.key"
export JASPER_SECRET CREDENTIALS_DIRECTORY JASPER_HOSTS=localhost JASPER_MODE=development
python backend/manage.py migrate --noinput >/dev/null
python backend/manage.py shell <<'PY'
from uuid import UUID
from random import Random
from django.db import connection
from core.test_accounts import operator
from core.test_connections import message, page
from core.inbox import mail_batch
from core.models import InboxItem, InboxStream, InboxChange
from customers.models import Customer, Opportunity
from foundation.ledger import verify
from service.models import Record
from service.tests import synthetic
from workflows.models import Task

with connection.cursor() as cur:
    cur.execute("SHOW data_directory")
    folder=cur.fetchone()[0]
    if not __debug__ or not folder.startswith("/tmp/pg_virtualenv.") or not folder.endswith("/data/18/regress"):
        raise RuntimeError("Require isolated PostgreSQL 18")
actor=operator()
stream=InboxStream.objects.create(provider="gmail",account=UUID(int=1))
rng=Random(71219)
messages={}
fixtures={}
for i in range(200):
    contact={"business":f"Studio {i}","email":f"studio{i}@fixture.test"}
    for j,channel in enumerate(("Project","Service","Contact","Contact","Service")):
        n=i*5+j+1
        key=str(n)
        raw=synthetic(UUID(int=n),channel=channel,**contact)
        messages[key]=message(key,raw)
        if j<4:
            fixtures[key]={"verified":True,"qualified":j==2}
ids=list(messages)
start=0
for cycle in range(10):
    rng.shuffle(ids)
    for offset in range(0,len(ids),10):
        end=start+10
        mail_batch(stream,actor,str(start),[page(end,*ids[offset:offset+10])],messages,fixtures)
        start=end
    connection.close()
stream.refresh_from_db()
assert stream.checkpoint=="10000"
assert InboxItem.objects.count()==1000
assert InboxItem.objects.filter(status="Unmatched").count()==200
assert InboxItem.objects.filter(status="Review").count()==200
assert InboxItem.objects.filter(status="Routed").count()==600
assert InboxChange.objects.count()==1800
assert Customer.objects.count()==Customer.objects.filter(status="Prospect").count()==200
assert Opportunity.objects.count()==Opportunity.objects.filter(stage="New Inquiry",follow_up__isnull=False).count()==400
assert Task.objects.count()==Record.objects.filter(kind="ticket").count()==200
assert Record.objects.filter(kind="intake").count()==800
assert not Record.objects.filter(kind="order").exists()
for item in InboxItem.objects.filter(status="Routed").select_related("customer","record"):
    assert item.customer.email==item.record.details["email"] and item.customer_id==item.record.customer_id
print("10000 deliveries, 1000 protected originals, 200 Prospects, 400 opportunities, 200 tickets, 400 reviews")
print("Verified audit entries",verify()[0])
PY
