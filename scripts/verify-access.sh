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
"${manage[@]}" shell <<'PY' >/dev/null
import hashlib
from uuid import uuid4
from core.models import Account
from django.contrib.auth.models import User
from service.intake import receive
from service.tests import synthetic

owner = User.objects.create_superuser("SyntheticOwner")
account = Account.objects.get(user=owner)
# Only the isolated fixture loader can inspect the PostgreSQL data directory.
message = synthetic(uuid4())
request = receive(message, owner)
assert receive(message, owner).pk == request.pk
PY
psql -Xq -v ON_ERROR_STOP=1 -d jasperone -c 'CREATE ROLE jasperone' -f scripts/runtime.sql
export PGOPTIONS="-c role=jasperone"
"${manage[@]}" shell <<'PY'
import json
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
from core.platform import health
health.pulse(True)
health.check()
assert admin.get("/api/admin/platform",secure=True).status_code==200
assert admin.get("/api/admin/audit",secure=True).status_code==200
initial = secrets.token_urlsafe(30)
data = dict(action="create", username="SyntheticWorker", display="Synthetic", password=initial)
assert admin.post("/api/admin/manage",data,secure=True).status_code == 200
assert employee.post("/api/login",dict(username="syntheticworker",password=initial),secure=True).status_code == 200
assert employee.get("/api/overview",secure=True).status_code == 403
rotated_password = secrets.token_urlsafe(32)
assert employee.post("/api/password",dict(current=initial,password=rotated_password),secure=True).status_code == 200
for path in ("/admin","/system","/api/admin/accounts","/api/admin/platform","/api/admin/audit","/api/admin/recovery","/api/admin/maintenance","/api/admin/development","/api/files/storage","/admin/integrations","/api/admin/integrations"):
    assert employee.get(path,secure=True).status_code == 403
assert employee.post("/api/admin/integrations",{},secure=True).status_code==403
assert employee.get("/api/business/settings",secure=True).status_code==403
assert admin.get("/api/business/settings",secure=True).status_code==200
settings=admin.get("/api/business/settings",secure=True).json()
assert settings["document"]["business"]["display_name"]=="Jasper IT Solutions"
preview=admin.post("/api/business/settings",json.dumps(dict(action="preview",document=settings["document"],base_version=settings["version"])),secure=True,content_type="application/json")
assert preview.status_code==200, preview.content
changed=json.loads(json.dumps(settings["document"]))
changed["business"]["display_name"]="Synthetic Settings"
preview=admin.post("/api/business/settings",json.dumps(dict(action="preview",document=changed,base_version=settings["version"])),secure=True,content_type="application/json")
assert preview.status_code==200, preview.content
saved=admin.post("/api/business/settings",json.dumps(dict(action="save",document=changed,base_version=settings["version"],token=preview.json()["token"],confirmed=True,reason="Synthetic access check")),secure=True,content_type="application/json")
assert saved.status_code==200, saved.content
assert saved.json()["version"]==2
assert employee.get("/api/business/settings/history",secure=True).status_code==403
assert employee.get("/api/admin/accounts",secure=True).status_code==403
profiles=admin.get("/api/admin/integrations",secure=True).json()
assert {x["provider"] for x in profiles}=={"gmail","inkvoice","docuseal"}
assert not any(x["saved"] for x in profiles)
assert employee.get("/api/inbox",secure=True).json()=={"items":[],"more":False}
assert "database" not in employee.get("/api/overview",secure=True).json()
for client in (employee, admin):
    for path in ("/api/reports", "/api/reports/history", "/api/exports/preview?scope=internal&fileFormat=json", "/api/search/library"):
        response = client.get(path, secure=True)
        assert response.status_code == (200 if client is admin or path == "/api/search/library" else 403), path
        assert response["Cache-Control"] == "no-store", path
    search_response = client.post("/api/search", json.dumps({"q": "Synthetic"}), secure=True, content_type="application/json")
    assert search_response.status_code == 200, search_response.content
    assert search_response["Cache-Control"] == "no-store"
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
critical = post("service", action="new", key=str(uuid4()), title="Synthetic critical alert",
                description="Synthetic", priority="Critical", customer=c["id"])
listed = employee.get("/api/alerts", secure=True)
assert listed.status_code == 200, listed.content
alert = next(x for x in listed.json()["alerts"] if x["sourceType"] == "service" and x["sourceId"] == critical["id"])
assert alert["lane"] == "actionable" and alert["nextAction"]["url"] == "/service/" + critical["id"]
override = employee.post("/api/alerts", json.dumps(dict(action="override", key=alert["key"],
    fingerprint=alert["fingerprint"], reason="Synthetic access check")), secure=True, content_type="application/json")
assert override.status_code == 200, override.content
assert all(x["key"] != alert["key"] for x in override.json()["alerts"])
stale = employee.post("/api/alerts", json.dumps(dict(action="override", key=alert["key"],
    fingerprint=alert["fingerprint"], reason="Again")), secure=True, content_type="application/json")
assert stale.status_code == 409, stale.content
assert employee.get("/api/service", {"id": critical["id"]}, secure=True).json()["status"] == "New"
from notifications.center import emit
account = Account.objects.get(user__username="SyntheticWorker")
admin_account = Account.objects.get(user__is_superuser=True)
created = emit(kind="task_ready", priority="High", source_type="service",
    source_id=critical["id"], subject="Synthetic worker notice",
    reference=critical["code"], target="/service/" + critical["id"],
    source_version=critical["version"], dedupe_key="verify:" + critical["id"],
    accounts=[account])
assert len(created) == 1
worker_notice = created[0]
admin_created = emit(kind="task_ready", priority="High", source_type="service",
    source_id=critical["id"], subject="Synthetic owner notice",
    reference=critical["code"], target="/service/" + critical["id"],
    source_version=critical["version"], dedupe_key="verify:" + critical["id"],
    accounts=[admin_account])
assert len(admin_created) == 1
admin_notice = admin_created[0]
assert employee.get("/api/notifications/summary", secure=True).json() == {
    "unread": 1, "open": 1, "urgent": 0}
listed = employee.get("/api/notifications", secure=True)
assert listed.status_code == 200, listed.content
items = listed.json()["items"]
assert [item["id"] for item in items] == [str(worker_notice.id)]
assert items[0]["subject"] == "Synthetic worker notice"
assert items[0]["nextAction"]["url"] == "/service/" + critical["id"]
admin_items = admin.get("/api/notifications", secure=True).json()["items"]
assert [item["id"] for item in admin_items] == [str(admin_notice.id)]
assert all(item["id"] != str(worker_notice.id) for item in admin_items)
read = employee.post("/api/notifications", json.dumps(dict(action="read", id=str(worker_notice.id), version=1)), secure=True, content_type="application/json")
assert read.status_code == 200 and read.json()["read"] and not read.json()["resolved"]
dismiss = employee.post("/api/notifications", json.dumps(dict(action="dismiss", id=str(worker_notice.id), version=2)), secure=True, content_type="application/json")
assert dismiss.status_code == 200 and dismiss.json()["dismissed"] and not dismiss.json()["resolved"]
restore = employee.post("/api/notifications", json.dumps(dict(action="restore", id=str(worker_notice.id), version=3)), secure=True, content_type="application/json")
assert restore.status_code == 200 and not restore.json()["dismissed"] and restore.json()["version"] == 4
assert employee.get("/api/notifications", {"view": "resolved"}, secure=True).json()["total"] == 0
assert employee.get("/api/service", {"id": critical["id"]}, secure=True).json()["status"] == "New"
assert employee.get("/api/service", {"id": critical["id"]}, secure=True).json()["version"] == critical["version"]
assert admin_notice.pk != worker_notice.pk
pref_read = employee.get("/api/notifications/preferences", secure=True)
assert pref_read.status_code == 200, pref_read.content
pref = pref_read.json()
assert pref["version"] == account.version and pref["preferences"]["push_enabled"] is False
assert pref["preferences"]["reminders"] == [1440, 60]
assert pref["timezone"] and pref["timezoneLabel"]
invalid = json.loads(json.dumps(pref["preferences"]))
invalid["quiet_bypass"] = True
bad_pref = employee.post("/api/notifications/preferences", json.dumps(
    dict(version=pref["version"], preferences=invalid)), secure=True, content_type="application/json")
assert bad_pref.status_code == 400, bad_pref.content
admin_pref = admin.get("/api/notifications/preferences", secure=True).json()
changed_pref = json.loads(json.dumps(admin_pref["preferences"]))
changed_pref["push_enabled"] = True
changed_pref["categories"] = {key: True for key in changed_pref["categories"]}
changed_pref["priorities"] = {key: True for key in changed_pref["priorities"]}
changed_pref["reminders"] = [60]
saved_pref = admin.post("/api/notifications/preferences", json.dumps(
    dict(version=admin_pref["version"], preferences=changed_pref)), secure=True, content_type="application/json")
assert saved_pref.status_code == 200, saved_pref.content
assert saved_pref.json()["version"] == admin_pref["version"] + 1
stale_pref = admin.post("/api/notifications/preferences", json.dumps(
    dict(version=admin_pref["version"], preferences=changed_pref)), secure=True, content_type="application/json")
assert stale_pref.status_code == 409, stale_pref.content
assert employee.get("/api/notifications/preferences", secure=True).json()["preferences"]["push_enabled"] is False
from notifications.models import PushDelivery, PushSubscription
from notifications import push as push_module
from notifications.push import PushReply, run_push_worker
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from django.utils.crypto import salted_hmac
from django.utils.timezone import now as _now
from datetime import timedelta as _td
from base64 import urlsafe_b64encode as _b64
import atexit, os as _os, shutil, tempfile

creds = tempfile.mkdtemp()
atexit.register(shutil.rmtree, creds, ignore_errors=True)
with open(_os.path.join(creds, "vault.key"), "wb") as handle:
    handle.write(_os.urandom(32))
with open(_os.path.join(creds, "push.key"), "wb") as handle:
    handle.write(_os.urandom(32))
_os.environ["CREDENTIALS_DIRECTORY"] = creds
push_module.DEFAULT_RESOLVER = lambda host, port: ["93.184.216.34"]
def _b64url(value):
    return _b64(value).rstrip(b"=").decode()
_device_private = ec.generate_private_key(ec.SECP256R1())
_device_public = _device_private.public_key().public_bytes(
    serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
)
_device_keys = {"p256dh": _b64url(_device_public), "auth": _b64url(_os.urandom(16))}
subs = admin.get("/api/notifications/subscriptions", secure=True)
assert subs.status_code == 200, subs.content
assert subs.json()["available"] and len(subs.json()["publicKey"]) > 40
assert subs.json()["devices"] == []
subscribed = admin.post("/api/notifications/subscriptions", json.dumps(dict(
    action="subscribe", endpoint="https://push.example.test/runtime",
    keys=_device_keys, label="Synthetic runtime device")), secure=True, content_type="application/json")
assert subscribed.status_code == 200, subscribed.content
assert "push.example.test" not in subscribed.content.decode()
assert "p256dh" not in subscribed.content.decode().lower()
sub_id = subscribed.json()["subscriptionId"]
assert len(subscribed.json()["devices"]) == 1
assert subscribed.json()["devices"][0]["label"] == "Synthetic runtime device"
assert subscribed.json()["devices"][0]["version"] == 1
raw_subscription = PushSubscription.objects.get(pk=sub_id)
assert b"push.example.test" not in bytes(raw_subscription.endpoint)
assert _device_public not in bytes(raw_subscription.p256dh)
assert raw_subscription.generation == admin_account.generation
assert raw_subscription.endpoint_hash == salted_hmac(
    "push.endpoint", "https://push.example.test/runtime", algorithm="sha256").hexdigest()
assert PushSubscription.objects.filter(account=admin_account, disabled_at__isnull=True).count() == 1
queued_notice = emit(kind="reminder", priority="Standard", source_type="service",
    source_id=critical["id"], subject="Synthetic runtime delivery",
    reference=critical["code"], target="/service/" + critical["id"],
    source_version=critical["version"], dedupe_key="verify:delivery:" + critical["id"],
    accounts=[admin_account])
assert len(queued_notice) == 1
queued_row = queued_notice[0]
delivery = PushDelivery.objects.get(notification=queued_row)
assert delivery.status == "queued" and delivery.not_before is not None
cancelled = admin.post("/api/notifications", json.dumps(dict(
    action="dismiss", id=str(queued_row.id), version=1)), secure=True, content_type="application/json")
assert cancelled.status_code == 200, cancelled.content
delivery.refresh_from_db()
assert delivery.status == "cancelled" and delivery.next_attempt is None
tested = admin.post("/api/notifications/subscriptions", json.dumps(dict(
    action="test", confirm=True)), secure=True, content_type="application/json")
assert tested.status_code == 200, tested.content
assert tested.json()["queued"] >= 1
from notifications.models import Notification as _Notification
_test_notice = _Notification.objects.filter(account=admin_account, kind="test").latest("created")
_sent_payloads = []
def _synthetic_transport(**kwargs):
    _sent_payloads.append(kwargs["payload"])
    return PushReply(201)
_summary = run_push_worker(transport=_synthetic_transport,
    resolver=lambda host, port: ["93.184.216.34"], at=_now() + _td(seconds=1))
assert _summary["sent"] >= 1, _summary
assert len(_sent_payloads) == _summary["sent"]
_payload = json.loads(_sent_payloads[-1])
assert set(_payload) == {"v", "id", "kind", "priority"}
assert _payload["kind"] == "test" and _payload["id"] == str(_test_notice.pk)
assert "Synthetic" not in _sent_payloads[-1]
_test_delivery = PushDelivery.objects.get(notification=_test_notice, subscription=raw_subscription)
assert _test_delivery.status == "sent" and _test_delivery.attempts == 1
assert _test_delivery.last_status == "2xx" and _test_delivery.sent_at is not None
raw_subscription.refresh_from_db()
assert raw_subscription.last_success is not None and raw_subscription.failures == 0
renamed = admin.post("/api/notifications/subscriptions", json.dumps(dict(
    action="rename", id=sub_id, label="Synthetic runtime renamed")), secure=True, content_type="application/json")
assert renamed.status_code == 200, renamed.content
assert PushSubscription.objects.get(pk=sub_id).label == "Synthetic runtime renamed"
removed = admin.post("/api/notifications/subscriptions", json.dumps(dict(
    action="remove", id=sub_id)), secure=True, content_type="application/json")
assert removed.status_code == 200, removed.content
assert PushSubscription.objects.get(pk=sub_id).disabled_at is not None
from service.models import Event, Record

request = Record.objects.get(kind="intake")
def read_service(client, pk):
    response = client.get("/api/service", {"id": str(pk)}, secure=True)
    assert response.status_code == 200
    return response.json()

review = read_service(admin, request.pk)
assert review["status"] == "Needs review"
assert read_service(employee, request.pk)["version"] == review["version"]
convert = dict(action="convert", key=str(uuid4()), id=review["id"],
               version=review["version"], customer=c["id"])
ticket = post("service", **convert)
assert ticket["customerId"] == c["id"]
assert post("service", **convert)["id"] == ticket["id"]
stale = dict(convert, key=str(uuid4()))
print("Testing stale Service edits in isolation. The next Conflict: /api/service (409) is expected.", flush=True)
assert admin.post("/api/service", stale, secure=True, content_type="application/json").status_code == 409
assert read_service(admin, request.pk)["parent"]["id"] == ticket["id"]
assert Record.objects.filter(kind="ticket").count() == 2

draft = dict(action="order", key=str(uuid4()), id=ticket["id"],
             version=ticket["version"], description="Proposed")
order = post("service", **draft)
assert order["parent"]["status"] == "Work Order Created"
waiting = post("service", action="status", id=ticket["id"], version=order["parent"]["version"],
               status="Awaiting Customer", reason="Confirm access")
events = Event.objects.count()
assert post("service", **draft)["id"] == order["id"]
assert Record.objects.filter(kind="order").count() == 1
assert read_service(admin, ticket["id"])["status"] == "Awaiting Customer"
approval = dict(action="status", id=order["id"], version=order["version"], status="Approved", reason="Fixture")
for client in (employee, admin):
    assert client.post("/api/service", approval, content_type="application/json", secure=True).status_code == 403
assert read_service(admin, order["id"])["status"] == "Draft"
assert Event.objects.count() == events

follow = post("service", action="follow", id=ticket["id"], version=waiting["version"], deadline="2026-01-01T08:00")
assert Task.objects.filter(service_id=ticket["id"]).count() == 1
done = post("service", action="done", id=ticket["id"], version=follow["version"], reason="Contacted")
assert done["status"] == "Awaiting Customer" and done["deadline"] is None
print("Service verified: synthetic review, stale rejection, retries, approval block and follow-up")
line = dict(item="Travel",billing="Unresolved")
scoped = post("service", action="coverage", id=order["id"], version=order["version"],
              lines=[line],reason="Review travel")
assert scoped["revision"] == 2 and not scoped["verified"]
rule = dict(name="Review",module="Service",category="Any",trigger="Ticket created",
            condition="Always",enabled=True,rows=[outcome("Inspect")])
post("workflows",action="save",spec=rule,version=0,confirmed=True,reason="Synthetic")
new = post("service",action="new",key=str(uuid4()),title="Synthetic task",description="Example")
task, = new["commitments"]
checked = post("service",action="finish",id=new["id"],version=new["version"],
               target=task["id"],targetVersion=task["version"],reason="Checked")
assert not checked["commitments"]
# Exercise the same encrypted link, runtime grants and parallel scheduler used on the VM.
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from django.core.management import call_command
from django.utils.timezone import now
from core.integrations import persist
from core.provider_sync import enable
from core.models import IntegrationSetting
import os

with TemporaryDirectory() as directory, patch.dict(os.environ,CREDENTIALS_DIRECTORY=directory), patch("core.connections.ProviderHTTPS") as network:
    (Path(directory)/"vault.key").write_bytes(os.urandom(32))
    actor=User.objects.get(is_superuser=True)
    from core.network import save_revision
    from django.db import transaction
    with transaction.atomic():
        save_revision(0, [], providers={"docuseal":"sign.example.test","inkvoice":"billing.example.test"})
    site="https://sign.example.test"
    profile={"settings":{"base":site,"secret":secrets.token_hex()},"verified":now().isoformat()}
    identity={"email":"synthetic@fixture.test","id":1}
    with patch("core.connections.exchange",return_value=identity):
        enable("docuseal",profile,actor,False)
    from django.db import transaction
    with transaction.atomic():
        persist(IntegrationSetting(provider="docuseal"),profile,actor,"setup.enable","Synthetic")
    path="provider-links/order/"+order["id"]
    link=post(path,action="link",key="123",purpose="agreement",version=scoped["version"],reason="Synthetic")
    assert link["items"][0]["state"] is None
    created=now().isoformat()
    submission={"name":"Master service agreement","id":123,"status":"completed","created_at":created,"updated_at":created,
        "submitters":[{"id":7,"status":"completed","created_at":created}]}
    with patch("core.connections.exchange",side_effect=[identity,submission]) as requests:
        call_command("process_workflows")
        assert requests.call_count==2
    observed=employee.get("/api/"+path,secure=True).json()["items"][0]
    assert observed["state"]=="completed" and not observed["stale"]
    assert observed["group"]=="Master service agreement"
    observed=post(path,action="classify",category="acceptance",id=observed["id"],revision=observed["version"],
        version=scoped["version"],reason="Synthetic scope verified")["items"][0]
    archive=employee.get("/api/customer-agreements/"+c["id"],secure=True).json()
    assert archive["items"][0]["group"]=="Project acceptance"
    assert not read_service(employee,order["id"])["verified"]
    assert not post(path,action="unlink",id=observed["id"],revision=observed["version"],
        version=scoped["version"],reason="Synthetic")["items"]
    from core.discovery_jobs import configure
    from core.models import DiscoveryScan
    with transaction.atomic():
        configure("docuseal",profile)
        persist(IntegrationSetting.objects.get(provider="docuseal"),profile,actor,"setup.discover","Synthetic")
    candidate=dict(submission,id=456,name="Synthetic scope",
        submitters=[dict(submission["submitters"][0],submission_id=456)])
    with patch("core.connections.exchange",side_effect=[identity,{"data":[candidate],"pagination":{"next":None}},candidate]):
        call_command("process_workflows")
    assert DiscoveryScan.objects.get().checked
    choices=employee.get("/api/"+path,secure=True).json()["candidates"]
    assert len(choices)==1 and "Synthetic scope" in choices[0]["title"]
    reviewed=post(path,action="review",candidate=choices[0]["id"],purpose="agreement",
        version=scoped["version"],reason="Synthetic")
    assert len(reviewed["items"])==1 and not reviewed["candidates"]
    from core import billing_sync
    from core.models import BillingSync
    profile={"settings":{"base":"https://billing.example.test","secret":secrets.token_hex()},"verified":now().isoformat()}
    account={"success":True,"data":identity}
    with patch("core.connections.exchange",return_value=account):
        enable("inkvoice",profile,actor,False)
    profile["monitor"]["publishCustomers"]=True
    with transaction.atomic():
        persist(IntegrationSetting(provider="inkvoice"),profile,actor,"setup.publishCustomers","Synthetic")
    enrolled=post("customers",data=dict(name="Billing fixture",kind="Business",status="Onboarding",email="billing@example.test"))
    def transport(host,path,headers=None,customer=None):
        if path.endswith("/me"):
            return account
        if path.endswith("/config"):
            return {"success":True,"data":{"server":{"version":"0.7.1","api_level":1}}}
        if "?" in path:
            return {"success":True,"data":{"items":[],"total":0,"page":1}}
        assert customer["email"]=="billing@example.test"
        return {"success":True,"data":dict(customer,id="a"*32,created_at=now().isoformat())}
    with patch("core.connections.exchange",side_effect=transport):
        billing_sync.run()
    assert BillingSync.objects.get().identity
    assert employee.get("/api/customer-sync/"+enrolled["id"],secure=True).json()["job"]["checked"]
    assert employee.post("/api/admin/integrations",{},secure=True,content_type="application/json").status_code==403
    print("Synthetic customer sync verified under runtime grants.")
    network.assert_not_called()
    print("Synthetic discovery and review verified under the runtime role.")
    print("Synthetic DocuSeal link, automatic read and unlink verified. Work authorization stayed blocked.")
from datetime import date as _vault_date, timedelta as _vault_delta
from customers.models import Customer as _VaultCustomer
vault_customer = _VaultCustomer.objects.create(name="Synthetic Vault Runtime", kind="Business", status="Client")
assert admin.post("/api/credentials", {"action":"list"}, secure=True, content_type="application/json").status_code == 403
assert employee.post("/api/credentials", {"action":"unlock","password":rotated_password}, secure=True, content_type="application/json").status_code == 403
worker = Account.objects.get(user__username="SyntheticWorker")
assert admin.post("/api/admin/manage", dict(action="grant_vault", id=str(worker.pk), version=worker.version, confirm="yes"), secure=True).status_code == 200
assert employee.post("/api/login",dict(username="syntheticworker",password=rotated_password),secure=True).status_code == 200
unlocked = employee.post("/api/credentials", {"action":"unlock","password":rotated_password}, secure=True, content_type="application/json")
assert unlocked.status_code == 200, unlocked.content
vault_created = employee.post("/api/credentials", {
    "action":"create", "customer":str(vault_customer.pk), "title":"Synthetic Runtime Vault",
    "category":"Network", "expiry":(_vault_date.today()+_vault_delta(days=20)).isoformat(),
    "fields":[{"label":"Username","kind":"username","value":"synthetic-runtime-user"},
              {"label":"Password","kind":"password","value":"synthetic-runtime-secret"}]},
    secure=True, content_type="application/json")
assert vault_created.status_code == 201, vault_created.content
vault_entry = vault_created.json()
assert vault_entry["title"] == "Synthetic Runtime Vault"
assert b"synthetic-runtime-user" not in vault_created.content
vault_list = employee.post("/api/credentials", {"action":"list"}, secure=True, content_type="application/json")
assert vault_list.status_code == 200
assert b"synthetic-runtime-secret" not in vault_list.content
assert b"synthetic-runtime-user" not in vault_list.content
vault_reveal = employee.post("/api/credentials", {"action":"reveal","id":vault_entry["id"],"index":1,"mode":"view"}, secure=True, content_type="application/json")
assert vault_reveal.status_code == 200 and vault_reveal.json()["value"] == "synthetic-runtime-secret"
vault_edit = employee.post("/api/credentials", {
    "action":"edit", "id":vault_entry["id"], "version":1, "customer":str(vault_customer.pk),
    "title":"Synthetic Runtime Vault", "category":"Account",
    "fields":[{"label":"Username","kind":"username","value":"synthetic-runtime-user"},
              {"label":"Password","kind":"password","value":"synthetic-runtime-secret"}]},
    secure=True, content_type="application/json")
assert vault_edit.status_code == 200, vault_edit.content
vault_archive = employee.post("/api/credentials", {"action":"archive","id":vault_entry["id"],"version":2}, secure=True, content_type="application/json")
assert vault_archive.status_code == 200, vault_archive.content
vault_restore = employee.post("/api/credentials", {"action":"restore","id":vault_entry["id"],"version":3}, secure=True, content_type="application/json")
assert vault_restore.status_code == 200, vault_restore.content
assert employee.post("/api/credentials", {"action":"lock"}, secure=True, content_type="application/json").status_code == 200
assert employee.post("/api/credentials", {"action":"list"}, secure=True, content_type="application/json").status_code == 403
print("Credential vault runtime grants verified for create, masked list, reveal, edit, archive, restore and lock.")
a=Account.objects.get(user__username="SyntheticWorker")
assert admin.post("/api/admin/manage",dict(action="retire",id=a.id,version=a.version,confirm="yes"),secure=True).status_code == 200
assert employee.get("/api/overview",secure=True).status_code == 403
assert employee.get("/api/service",secure=True).status_code == 403
assert admin.get("/api/service",{"id":ticket["id"]},secure=True).json()["history"][0]["actor"]=="SyntheticWorker"
assert verify()[0] > 0
print("Isolated runtime verified: sign-in, forced change, business workflow, restricted administration, retirement and audit")
PY
