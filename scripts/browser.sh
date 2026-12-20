#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(psql -At -d postgres -c "SHOW data_directory") == /tmp/pg_virtualenv.*/data/18/regress ]] || exit 1
JASPER_SECRET="$(openssl rand -hex 40)"
export JASPER_SECRET JASPER_HOSTS=localhost JASPER_MODE=development
TEST_PASSWORD="$(openssl rand -hex 32)"
export TEST_PASSWORD
createdb jasperone
python backend/manage.py migrate --noinput >/dev/null
python backend/manage.py migrate --noinput --check
python backend/manage.py migrate --noinput >/dev/null
python backend/manage.py shell -c 'import os; from django.contrib.auth.models import User; User.objects.create_superuser("operator",password=os.environ["TEST_PASSWORD"])'
python backend/manage.py shell <<'PY'
from customers.models import Customer, Location
from service.tests import synthetic
from service.intake import receive
from django.contrib.auth.models import User
from uuid import uuid4
actor = User.objects.get(username="operator")
c = Customer.objects.create(name="Service Fixture",kind="Business",status="Client")
Location.objects.create(customer=c,name="Service studio",address="Synthetic location")
receive(synthetic(uuid4()), actor)
receive(synthetic(uuid4(),"Synthetic site project",channel="Project",business="Website Fixture",
                  email="studio@fixture.test"), actor, verified=True)
PY
psql -X -v ON_ERROR_STOP=1 -d jasperone -c "CREATE ROLE jasperone" -f scripts/runtime.sql
export PGOPTIONS="-c role=jasperone"
[[ $(psql -XAt -d jasperone -c "SELECT bool_and(NOT has_table_privilege(current_user,t,'UPDATE,DELETE,TRUNCATE')) FROM unnest(ARRAY['service_event','service_delivery','service_context','files_event','files_revision','files_blob','equipment_event','equipment_backup','equipment_attachment','foundation_audit','foundation_business','workflows_log','workflows_recipe','projects_event','projects_configuration','projects_material']) t") == t ]]
temp=$(mktemp -d)
export JASPER_STORAGE="$temp/objects"
mkdir -m 700 "$JASPER_STORAGE"
export CREDENTIALS_DIRECTORY="$temp"
openssl rand 32 > "$temp/vault.key"
python backend/manage.py shell <<'PY'
from core.inbox import mail_batch
from core.models import InboxStream
from uuid import uuid4
from base64 import urlsafe_b64encode
from django.contrib.auth.models import User
mail_batch(InboxStream.objects.create(provider="gmail",account=uuid4()),
    User.objects.get(username="operator"),"0",[{"historyId":"1","history":[{"id":"1",
    "messagesAdded":[{"message":{"id":"a"}}]}]}],{"a":{"id":"a","threadId":"thread1",
    "raw":urlsafe_b64encode(b"From: studio@fixture.test\nSubject: Fixture correspondence\n\nPrivate").decode()}})
PY
export SAMPLES="$temp/samples"
python scripts/samples.py
openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -subj /CN=localhost -keyout "$temp/key" -out "$temp/crt"
gunicorn --no-control-socket --threads 4 --chdir backend --bind 127.0.0.1:18443 --certfile "$temp/crt" --keyfile "$temp/key" core.wsgi:application &
pid=$!
trap 'kill "$pid" || true; rm -f "$temp/key" "$temp/crt"; rm -rf -- "$temp"' EXIT
curl -kfsS --retry 5 --retry-connrefused https://localhost:18443/healthz
kill -0 "$pid"
cd frontend
npm test -- --workers=1 "$@"
cd ..
python backend/manage.py verifyledger
