#!/bin/bash
# Isolated upgrade with a pinned baseline, no host services.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(psql -At -d postgres -c 'SHOW data_directory') == /tmp/pg_virtualenv.*/data/18/regress ]]
root=$(mktemp -d)
trap 'rm -rf -- "$root"' EXIT
umask 077
case "${1:-stage8}" in
    previous) git archive b9fdc69bcb1885d2957423c69d43cc867ddbfed5 | tar -xf - -C "$root" ;;
    websites) git archive d4ade8f46f78337f9413703a1c272a3d9fc278c9 | tar -xf - -C "$root" ;;
    baseline) git archive 31ee783b9e234da9c7f661f342c367864562af6e | tar -xf - -C "$root" ;;
    stage8) git archive 2d786dfcc822bf64568b047258aa79cafcbac4bb | tar -xf - -C "$root" ;;
    stage9) git archive da3ac7848209f4ac7f5eea20de1e0fb2c8476a77 | tar -xf - -C "$root" ;;
    fresh) cp -R backend VERSION "$root/" ;;
    *) echo 'Choose previous, baseline, websites, stage8, stage9 or fresh' >&2; exit 1 ;;
esac
export JASPER_MODE=development JASPER_HOSTS=localhost CREDENTIALS_DIRECTORY="$root" JASPER_STORAGE="$root/objects"
JASPER_SECRET=$(openssl rand -hex 40)
export JASPER_SECRET
mkdir "$JASPER_STORAGE"
openssl rand 32 >"$root/vault.key"
openssl rand 32 >"$root/push.key"
openssl req -nodes -newkey ec -pkeyopt ec_paramgen_curve:P-256 -x509 -days 1 -subj /CN=localhost -keyout "$root/tls.key" -out "$root/tls.crt"
echo localhost >"$root/extra-hosts"
createdb jasperone
python "$root/backend/manage.py" migrate --noinput >/dev/null
UPGRADE_CASE="${1:-stage8}" python "$root/backend/manage.py" shell <<'PY'
from django.contrib.auth.models import User
from core.models import Account
import uuid,hashlib,os
from pathlib import Path
from datetime import datetime,UTC
from credentials import crypto
from credentials.models import Entry
from customers.models import Customer
from projects.models import Project
from workflows.models import Task,Signal
from foundation.ledger import record_history
from core.models import Event
from files.models import Blob
from configuration.models import SettingsRevision
actor=User.objects.create_superuser("Owner")
Account.objects.create(user=User.objects.create_user("Operator"),display="Example",vault_access=True)
if not SettingsRevision.objects.exists():
    SettingsRevision.objects.create(actor=actor,version=1,document={},reason="Fixture",source="seed")
from configuration.services import store_logo
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from io import BytesIO
image=BytesIO()
Image.new("RGBA",(48,48),(0,64,128,180)).save(image,"PNG")
store_logo(SimpleUploadedFile("fixture.png",image.getvalue(),"image/png"),actor,"Synthetic upgrade check")
c=Customer.objects.create(name="Test",kind="Business",status="Client")
entry=Entry(customer=c,actor=actor)
entry.sealed=crypto.seal(entry.pk,1,1,{"title":"Fixture"})
entry.save()
p=Project.objects.create(customer=c,name="Synthetic",kind="Infrastructure",status="Planning")
stamp=datetime(2026,1,1,tzinfo=UTC)
signal=Signal.objects.create(token="test",project=p,actor=actor,occurred=stamp,context={},recipes=[],chain=[],processed=stamp)
Task.objects.create(project=p,signal=signal,slot="1",config={},state="Held",deadline=stamp)
record_history(Event,actor=actor.pk,action="login")
raw=b"Test"
key=hashlib.sha256(raw).hexdigest()
(Path(os.environ["JASPER_STORAGE"])/key).write_bytes(raw)
blob=Blob.objects.create(digest=key,size=len(raw),kind="text",pages=1)
from django.apps import apps
if apps.is_installed("finance"):
    from finance.models import Expense,Work,Receipt
    draft=Expense.objects.create(reference="Upgrade",vendor="Synthetic",category="Hosting",cents=4800,status="Draft")
    Work.objects.create(actor=actor,project=p,category="Testing",day=stamp.date(),seconds=3600)
    Receipt.objects.create(actor=actor,expense=draft,blob=blob,name="fixture.txt",number=1)
from projects import models as project_models
if hasattr(project_models,"RenewalDecision"):
    from projects.models import RenewalDecision,ProviderService,Website,Coverage
    site=Website.objects.create(customer=c,name="Synthetic",domain="fixture.example.org",platform="Static")
    term=ProviderService.objects.create(category="Hosting",resource=site.domain,state="Active",renewal="2028-01-08")
    Coverage.objects.create(service=term,site=site,included_through="2028-01-31")
    decision=RenewalDecision.objects.create(service=term,due="2028-01-08",cycle=1)
if os.environ["UPGRADE_CASE"] in ("previous","fresh"):
    from notifications.models import PushSubscription,PushDelivery,Notification
    from notifications.push import seal_subscription_fields,endpoint_hash
    from finance.models import SourceClaim
    from django.utils.timezone import now
    decision.follow_up="2028-01-05"
    decision.save()
    historical=RenewalDecision.objects.create(service=term,due="2027-01-08",cycle=2,state="Resolved")
    SourceClaim.objects.create(expense=draft,renewal=historical)
    account=Account.objects.get(user=actor)
    account.notifications={"push_enabled":True}
    account.save()
    endpoint="https://push.example.test/synthetic"
    device=PushSubscription(account=account,label="Synthetic",endpoint_hash=endpoint_hash(endpoint))
    seal_subscription_fields(device,endpoint,os.urandom(65),os.urandom(16))
    device.save()
    notice=Notification.objects.create(account=account,kind="test",priority="Standard",source_type="test",
        source_id=uuid.uuid4(),subject="Synthetic",dedupe_key="synthetic")
    PushDelivery.objects.create(notification=notice,subscription=device,next_attempt=now())
PY
(cd "$root" && { sha256sum -- extra-hosts tls.* *.key; find objects -type f -exec sha256sum {} +; } > checks)
psql -Xq -d jasperone -c 'CREATE ROLE jasperone'
for pass in 1 2; do
    mkdir -p "$root/previous-$pass"
    mv "$root/backend" "$root/previous-$pass/"
    cp -R backend VERSION "$root/"
    if [[ $pass == 1 && ${1:-} == previous ]]; then
        # Simulate a stop between independently committed schema changes.
        python "$root/backend/manage.py" migrate projects 0011 --noinput
    fi
    python "$root/backend/manage.py" migrate --noinput
    python "$root/backend/manage.py" migrate --check
    export JASPER_BUILD=aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
    printf '{"build":"%s","version":"%s","at":"2026-01-01T00:00:00+00:00"}' "$JASPER_BUILD" "$(cat VERSION)" >"$root/installation.json"
    psql -Xq -v ON_ERROR_STOP=1 -d jasperone -f scripts/runtime.sql
    PGOPTIONS="-c role=jasperone" python "$root/backend/manage.py" verify_installation
    PGOPTIONS="-c role=jasperone" python "$root/backend/manage.py" process_workflows --verify-build "$JASPER_BUILD"
    UPGRADE_CASE="${1:-stage8}" PGOPTIONS="-c role=jasperone" python "$root/backend/manage.py" shell <<'PY'
from core.models import Account
from credentials import crypto
from credentials.models import Entry
from files.storage import usage
from foundation.ledger import verify
from workflows.models import Task
from configuration.models import SettingsRevision
from core.platform import health
assert Account.objects.get(user__username="Operator").vault_access
assert crypto.unseal(Entry.objects.get())["title"]=="Fixture"
assert Task.objects.get().state=="Held" and Task.objects.get().deadline.year==2026
assert SettingsRevision.objects.count()>0
assert usage(verify=True)["objects"]==1
assert usage(verify=True)["branding_bytes"]>0
assert verify()[0]>=1
import os
if os.environ["UPGRADE_CASE"] in ("previous","fresh","websites"):
    from projects.models import RenewalDecision
    assert str(RenewalDecision.objects.exclude(state="Resolved").get().due)=="2028-01-08"
if os.environ["UPGRADE_CASE"] in ("previous","fresh"):
    from finance.models import Receipt,Work,SourceClaim
    from notifications.models import PushDelivery
    from notifications.push import unseal_subscription
    delivery=PushDelivery.objects.get()
    assert delivery.status=="queued" and not delivery.attempts and not delivery.notification.push_gate
    assert delivery.notification.account.notifications["push_enabled"]
    assert unseal_subscription(delivery.subscription)[0]=="https://push.example.test/synthetic"
    assert SourceClaim.objects.get().expense.status=="Draft"
    assert str(RenewalDecision.objects.get(cycle=1).follow_up)=="2028-01-05"
    assert Receipt.objects.get().expense.status=="Draft" and Work.objects.get().seconds==3600
from unittest.mock import patch
with patch.object(health,"service_state",return_value="active"):
    health.pulse(True)
health.check()
assert health.database()[0]=="verified"
print("Upgrade and role verified")
PY
    (cd "$root" && sha256sum -c checks >/dev/null)
done
