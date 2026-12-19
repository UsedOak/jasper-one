#!/bin/bash
# Supply a verified export of 0.4.0-dev.2 as the first argument.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(psql -At -d postgres -c 'SHOW data_directory') == /tmp/pg_virtualenv.*/data/18/regress ]]
[[ $(cat "$1/VERSION") == 0.4.0-dev.2 ]]
umask 077
base=$(mktemp -d)
trap 'rm -rf -- "$base"' EXIT
JASPER_SECRET="$(openssl rand -hex 40)"
export JASPER_MODE=development JASPER_HOSTS=localhost JASPER_SECRET
export CREDENTIALS_DIRECTORY=$base JASPER_STORAGE=$base/objects
mkdir "$JASPER_STORAGE"
openssl rand 32 > "$base/vault.key"
createdb jasperone
python "$1/backend/manage.py" migrate --noinput >/dev/null
python "$1/backend/manage.py" shell <<'PY'
import os,hashlib,json
from django.contrib.auth.models import User
from customers.models import Customer
from equipment.models import Asset,Backup
from equipment.vault import cipher,context
c=Customer.objects.create(name="Synthetic",source="Legacy community reference",kind="Business",status="Client")
a=Asset.objects.create(customer=c,name="Switch",specifications="Retain this original")
actor=User.objects.create_superuser("operator")
from files.models import Node,Blob,Link,Revision,Event
node=Node.objects.create(name="Fixture.txt",current=1)
obj=Blob.objects.create(digest=hashlib.sha256(b"sample").hexdigest(),size=6,kind="TXT",pages=0)
Link.objects.create(node=node,customer=c)
Revision.objects.create(node=node,actor=actor,number=1,blob=obj,original=node.name)
Event.objects.create(node=node,actor=actor,action="revision",revision=1)
for i in (1,2):
    b=Backup(asset=a,customer=c,actor=actor,revision=i)
    nonce=os.urandom(12)
    payload=f"fixture-{i}".encode()
    meta=json.dumps(dict(sha256=hashlib.sha256(payload).hexdigest())).encode()
    b.encrypted=nonce+cipher().encrypt(nonce,meta+b"\n"+payload,context(b))
    b.save()
PY
pg_dump -Fc jasperone > "$base/old.dump"
export SNAPSHOT="$base/old.dump"
for pass in 1 2; do
 export PASS=$pass
 python backend/manage.py migrate --noinput
 python - <<'PY'
from scripts.verify_stage4 import snapshot, verify
import os
verify(snapshot(["pg_restore","--data-only","-f","-",os.environ["SNAPSHOT"]]),snapshot(["pg_dump","--no-owner","jasperone"],acceptance=os.environ["PASS"]=="1"))
PY
 export SNAPSHOT="$base/installed.dump"
 pg_dump -Fc jasperone > "$SNAPSHOT"
done
python backend/manage.py shell -c '
from customers.models import Customer,Activity
from foundation.ledger import record_history
from django.contrib.auth.models import User
c=Customer.objects.get()
record_history(Activity,customer=c,actor=User.objects.get(),subject=c.pk,action="Customer updated",version=2)'
pg_dump -Fc jasperone > "$base/new.dump"
cp "$base/vault.key" "$base/restored.key"
createdb restored
pg_restore --exit-on-error --no-owner --no-privileges -d restored "$base/new.dump"
mkdir "$base/restore"
cp "$base/restored.key" "$base/restore/vault.key"
CREDENTIALS_DIRECTORY="$base/restore" python backend/manage.py shell -c '
from django.db import connection
connection.close()
connection.settings_dict["NAME"]="restored"
from equipment.models import Backup
from equipment.vault import unpack
from foundation.ledger import verify,replay
with connection.cursor() as cur:
    cur.execute("SELECT current_database()")
    assert cur.fetchone()[0]=="restored"
from equipment.models import Asset
from customers.models import Customer
assert Customer.objects.get().source=="Legacy community reference" and Customer.objects.get().acquisition=="Unrecorded"
assert Asset.objects.get().specifications=="Retain this original" and Asset.objects.get().inventory==[]
assert [unpack(b)[1] for b in Backup.objects.order_by("revision")]==[b"fixture-1",b"fixture-2"]
assert verify()[0]==1 and replay()[0].action=="customer.updated"
print("Two restored encrypted revisions, business replay and audit chain verified")'
python backend/manage.py shell -c '
from time import perf_counter
from django.db import connection
from foundation.search import results
from foundation.overview import dashboard
with connection.cursor() as cur:
    cur.execute("""INSERT INTO customers_customer(acquisition,id,created,updated,name,kind,status,version,legal_name,industry,website,email,phone,source,preferences,tags,notes)
    SELECT $$Unrecorded$$,gen_random_uuid(),now(),now(),concat(md5(i::text),i),$$Business$$,$$Client$$,1,$$$$,$$$$,$$$$,$$$$,$$$$,$$$$,$$$$,$$$$,$$$$ FROM generate_series(1,10000) i""")
    cur.execute("""INSERT INTO equipment_asset(category,inventory,notes,placement,id,created,name,customer_id,version,manufacturer,model,serial,mac,specifications,firmware)
    SELECT $$General equipment$$,$$[]$$::jsonb,$$$$,$$$$,gen_random_uuid(),now(),concat($$Device $$,serial),id,1,$$Example$$,$$Switch$$,concat($$QA-$$,serial),$$$$,$$$$,$$$$ FROM customers_customer""")
    cur.execute("ANALYZE")
for label,call in [("serial",lambda:results("QA-9826")),("fuzzy",lambda:results("Devic")),("overview",dashboard)]:
    samples=[]
    for _ in range(11):
        start=perf_counter()
        assert call()
        samples.append((perf_counter()-start)*1000)
    print(label,"median ms",round(sorted(samples)[5],1),"max ms",round(max(samples),1))'
