#!/bin/bash
# Run as the unprivileged operator inside a fresh pg_virtualenv after upgrading.
set -euo pipefail
[[ $(psql -XAt -d postgres -c "SHOW data_directory") == /tmp/pg_virtualenv.*/data/18/regress ]]
JASPER_SECRET="$(openssl rand -hex 40)"
export JASPER_SECRET JASPER_HOSTS=localhost JASPER_MODE=development
export PYTHONDONTWRITEBYTECODE=1
root=${1:-/opt/jasper-one}
python=${2:-/opt/jasper-one/venv/bin/python}
JASPER_STORAGE="$(mktemp -d)"
export JASPER_STORAGE
trap 'rmdir "$JASPER_STORAGE"' EXIT
createdb jasperone
manage=("$python" "$root/backend/manage.py")
"${manage[@]}" migrate --noinput >/dev/null
"${manage[@]}" shell -c 'from django.contrib.auth.models import User; User.objects.create_superuser("SyntheticOwner")' >/dev/null
psql -Xq -v ON_ERROR_STOP=1 -d jasperone -c 'CREATE ROLE jasperone' -f scripts/runtime.sql
export PGOPTIONS="-c role=jasperone"
"${manage[@]}" shell <<'PY'
import secrets
from django.test import Client
from django.contrib.auth.models import User
from core.models import Account
from workflows.test_rules import spec, outcome
from foundation.ledger import verify
from workflows.engine import drain
from workflows.models import Task

admin = Client(HTTP_HOST="localhost")
employee = Client(HTTP_HOST="localhost")
admin.force_login(User.objects.get(is_superuser=True))
initial = secrets.token_urlsafe(30)
data = dict(action="create", username="SyntheticWorker", display="Synthetic", password=initial)
assert admin.post("/api/admin/manage",data,secure=True).status_code == 200
assert employee.post("/api/login",dict(username="syntheticworker",password=initial),secure=True).status_code == 200
assert employee.get("/api/overview",secure=True).status_code == 403
assert employee.post("/api/password",dict(current=initial,password=secrets.token_urlsafe(32)),secure=True).status_code == 200
for path in ("/admin","/system","/api/admin/accounts","/api/files/storage"):
    assert employee.get(path,secure=True).status_code == 403
assert "database" not in employee.get("/api/overview",secure=True).json()
def post(path,**data):
    response = employee.post("/api/"+path,data,secure=True,content_type="application/json")
    assert response.status_code in (200,201), path
    return response.json()
post("workflows",action="save",spec=spec(outcome("Review"),trigger="project.created"),version=0,confirmed=True,reason="Fixture")
c=post("customers",data=dict(name="Synthetic",kind="Business",status="Prospect"))
post("projects",action="create",customer=c["id"],name="Fixture",kind="Infrastructure",status="Planning")
drain()
assert Task.objects.get().state == "Ready"
from uuid import uuid4
ticket=post("service",action="new",key=str(uuid4()),customer=c["id"],title="Fixture",description="Synthetic")
order=post("service",action="order",key=str(uuid4()),id=ticket["id"],version=ticket["version"],description="Proposed")
assert order["parent"]["status"] == "Work Order Created"
assert employee.post("/api/service",dict(action="status",id=order["id"],version=1,status="Approved",reason="Fixture"),
    content_type="application/json",secure=True).status_code == 403
a=Account.objects.get(user__username="SyntheticWorker")
assert admin.post("/api/admin/manage",dict(action="retire",id=a.id,version=a.version,confirm="yes"),secure=True).status_code == 200
assert employee.get("/api/overview",secure=True).status_code == 403
assert employee.get("/api/service",secure=True).status_code == 403
assert admin.get("/api/service",{"id":ticket["id"]},secure=True).json()["history"][0]["actor"]=="SyntheticWorker"
assert verify()[0] > 0
print("Isolated runtime verified: sign-in, forced change, business workflow, restricted administration, retirement and audit")
PY
