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
if [[ -z "${CLEAN_START:-}" ]]; then
python backend/manage.py shell <<'PY'
from customers.models import Customer, Location
from service.tests import synthetic
from service.intake import receive
from django.contrib.auth.models import User
from django.utils.timezone import now
from core.models import Account
from notifications.models import Notification
from uuid import uuid4
actor = User.objects.get(username="operator")
from finance.models import Schedule, Occurrence
from datetime import date
nominal=date(2026,9,15)
schedule=Schedule.objects.create(vendor="Synthetic host",anchor=nominal,interval=12,category="Hosting",cents=4800)
Occurrence.objects.create(schedule=schedule,nominal=nominal,expected=4800)
account = Account.objects.get(user=actor)
c = Customer.objects.create(name="Service Fixture",kind="Business",status="Client")
Location.objects.create(customer=c,name="Service studio",address="Synthetic location")
receive(synthetic(uuid4()), actor)
linked = receive(synthetic(uuid4(),"Synthetic site project",channel="Project",business="Website Fixture",
                  email="studio@fixture.test"), actor, verified=True)
base = dict(
    account=account, source_type="service", source_id=linked.pk,
    reference=linked.code, source_version=linked.version,
    target=f"/service/{linked.pk}",
)
Notification.objects.create(
    **base, kind="task_ready", priority="High",
    subject="Synthetic unread alpha", dedupe_key="browser:unread-alpha",
)
Notification.objects.create(
    **base, kind="overdue", priority="Critical",
    subject="Synthetic unread beta", dedupe_key="browser:unread-beta",
)
for index in range(1, 25):
    item = Notification.objects.create(
        **base, kind="reminder", priority="Standard",
        subject=f"Synthetic queue item {index:02d}",
        dedupe_key=f"browser:queue-{index:02d}",
    )
    Notification.objects.filter(pk=item.pk).update(read_at=now())
resolved = Notification.objects.create(
    **base, kind="reminder", priority="Standard",
    subject="Synthetic resolved record", dedupe_key="browser:resolved",
)
Notification.objects.filter(pk=resolved.pk).update(
    read_at=now(), resolved_at=now(), resolution="source_closed", version=2,
)
dismissed = Notification.objects.create(
    **base, kind="reminder", priority="Standard",
    subject="Synthetic dismissed note", dedupe_key="browser:dismissed",
)
Notification.objects.filter(pk=dismissed.pk).update(
    read_at=now(), dismissed_at=now(), version=2,
)
PY
if [[ -n "${EXPERIENCE:-}" ]]; then
python backend/manage.py shell <<'FIXTURE'
from projects.models import Project
from projects.api import details
from customers.models import Customer
c=Customer.objects.create(id="11000000-0000-4000-8000-000000000001",name="Oak Street Design",kind="Business",status="Client")
p=Project(customer=c,kind="Infrastructure",name="Oak Street Studio",id="11000000-0000-4000-8000-000000000002")
names=["Confirm scope","Review assets","Prepare workspace","Check layouts","Confirm accessibility","Check mobile navigation","Review with team","Prepare handover"]
p.details=details({"checklist":[{"name":name,"done":i<5} for i,name in enumerate(names)]},p)
p.save()
import os
if os.environ.get("IDENTITY"):
    from core.models import Account
    from customers.models import Opportunity
    for stage,count in [("Quote Sent",3), ("Accepted",4), ("Converted",6)]:
        for number in range(count):
            Opportunity.objects.create(customer=c,name=f"Studio brief {stage} {number+1}", stage=stage)
    a=Account.objects.get(user__username="operator")
    a.dashboard={"favorites":["customers","projects","service","files"]}
    a.save(update_fields=["dashboard"])
    p=Project(id="11000000-0000-4000-8000-000000000014",kind="Infrastructure",customer=c)
    p.name="Oak Street Launch"
    p.details=details({"checklist":[{"name":name,"done":i<7} for i,name in enumerate(names[:4]+["Confirm domain settings","Test contact form","Review mobile layout","Check all page links"])]},p)
    p.save(force_insert=True)
FIXTURE
fi
fi
psql -X -v ON_ERROR_STOP=1 -d jasperone -c "CREATE ROLE jasperone" -f scripts/runtime.sql
export PGOPTIONS="-c role=jasperone"
[[ $(psql -XAt -d jasperone -c "SELECT bool_and(NOT has_table_privilege(current_user,t,'UPDATE,DELETE,TRUNCATE')) FROM unnest(ARRAY['core_networkrevision','service_event','service_delivery','service_context','files_event','files_revision','files_blob','equipment_event','equipment_backup','equipment_attachment','foundation_audit','foundation_business','workflows_log','workflows_recipe','projects_event','projects_siteevent','projects_configuration','projects_material','credentials_event']) t") == t ]]
[[ $(psql -XAt -d jasperone -c "SELECT NOT has_table_privilege(current_user,'credentials_entry','DELETE,TRUNCATE') AND NOT has_column_privilege(current_user,'credentials_entry','created','UPDATE') AND has_column_privilege(current_user,'credentials_entry','updated','UPDATE')") == t ]]
temp=$(mktemp -d)
export JASPER_STORAGE="$temp/objects"
mkdir -m 700 "$JASPER_STORAGE"
export CREDENTIALS_DIRECTORY="$temp"
openssl rand 32 > "$temp/vault.key"
openssl rand 32 > "$temp/push.key"
if [[ -z "${CLEAN_START:-}" ]]; then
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
fi
export SAMPLES="$temp/samples"
python scripts/samples.py
openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -subj /CN=localhost -keyout "$temp/key" -out "$temp/crt"
gunicorn --no-control-socket --threads 4 --chdir backend --bind 127.0.0.1:18443 --certfile "$temp/crt" --keyfile "$temp/key" core.wsgi:application &
pid=$!
trap 'kill "$pid" || true; rm -f "$temp/key" "$temp/crt"; rm -rf -- "$temp"' EXIT
bash scripts/ready.sh localhost "$temp/crt" 18443
kill -0 "$pid"
for ((i=1; i<=$#; i++)); do
    arg="${!i}"
    case "$arg" in
        --browser=webkit) export JASPER_TEST_BROWSER=webkit ;;
        --browser=chromium) export JASPER_TEST_BROWSER=chromium ;;
        --browser)
            j=$((i + 1)); next="${!j:-}"
            if [[ $next == webkit || $next == chromium ]]; then export JASPER_TEST_BROWSER=$next; fi
            ;;
    esac
done
cd frontend
npm test -- --workers=1 "$@"
cd ..
python backend/manage.py verifyledger
