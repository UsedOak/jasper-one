#!/bin/bash
# Exercise the Stage 5.5 workflow tables with populated project relationships.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(psql -XAt -d postgres -c 'SHOW data_directory') == /tmp/pg_virtualenv.*/data/18/regress ]]
createdb jasperone
JASPER_SECRET=$(openssl rand -hex 40)
export JASPER_SECRET JASPER_MODE=development JASPER_HOSTS=localhost
python backend/manage.py shell <<'PY'
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.utils.timezone import now
executor=MigrationExecutor(connection)
# notifications.0002 depends on core.0012, so keep notifications at 0001 in the
# core.0003 base state and let the final migration apply 0002/0003 after core.0012.
targets=[key for key in executor.loader.graph.leaf_nodes() if key[0] not in ("service","workflows","core","notifications","finance")]
targets.extend([("workflows","0001_initial"),("core","0003_accounts"),("notifications","0001_initial")])
executor.migrate(targets)
before=executor.loader.project_state(targets).apps
actor=before.get_model("auth","User").objects.create(username="SyntheticUpgrade",is_staff=True,is_superuser=True)
customer=before.get_model("customers","Customer").objects.create(name="Synthetic",kind="Business",status="Client")
project=before.get_model("projects","Project").objects.create(customer=customer,kind="Infrastructure",name="Synthetic")
signal=before.get_model("workflows","Signal").objects.create(project=project,actor=actor,token="synthetic-upgrade",
    context={},recipes=[],chain=[],name="Work requested",origin="Projects",occurred=now(),processed=now())
task=before.get_model("workflows","Task").objects.create(project=project,signal=signal,slot="manual",
    config={"title":"Synthetic follow-up"},state="Ready")
executor=MigrationExecutor(connection)
dev1=[("service","0002_integrity"),("workflows","0002_service_subjects")]
executor.migrate(dev1)
apps=executor.loader.project_state(dev1).apps
Record=apps.get_model("service","Record")
ticket=Record.objects.create(kind="ticket",number=1,title="Existing ticket",status="Work Order Created",
    customer_id=customer.pk,source="Manual",intent="fixture:ticket",fingerprint="ticket",version=2)
order=Record.objects.create(kind="order",number=1,title="Existing order",status="Draft",ticket=ticket,
    customer_id=customer.pk,source="TKT-000001",intent="fixture:order",fingerprint="order")
evidence=apps.get_model("service","Event").objects.create(record=order,actor_id=actor.pk,
    version=1,action="order_created",snapshot={"status":"Draft"})
executor=MigrationExecutor(connection)
executor.migrate([("service","0003_routing"),("workflows","0002_service_subjects"),("core","0003_accounts")])
executor=MigrationExecutor(connection)
dev3=[("core","0006_inbox")]
executor.migrate(dev3)
previous=executor.loader.project_state(dev3).apps
from uuid import uuid4
stream=previous.get_model("core","InboxStream").objects.create(provider="gmail",account=uuid4(),checkpoint="79")
source=previous.get_model("core","InboxItem").objects.create(stream_id=stream.pk,identity="fixture",thread="conversation",
    fingerprint="synthetic",kind="Mail",status="Linked",customer_id=customer.pk,original=b"opaque fixture")
profile=previous.get_model("core","IntegrationSetting").objects.create(provider="gmail",sealed=b"opaque setup",version=2)
executor=MigrationExecutor(connection)
executor.migrate(executor.loader.graph.leaf_nodes())
from core.models import IntegrationSetting, IntegrationChange
from core.models import InboxStream, InboxItem, InboxChange
from core.models import MailSchedule, WebsiteGate, ProviderLink
assert not any(model.objects.exists() for model in (MailSchedule, WebsiteGate, ProviderLink, InboxChange, IntegrationChange))
assert InboxStream.objects.get(pk=stream.pk).checkpoint=="79"
linked=InboxItem.objects.get(pk=source.pk)
assert linked.customer_id==customer.pk and bytes(linked.original)==bytes(source.original)
saved=IntegrationSetting.objects.get(pk=profile.pk)
assert saved.version==2 and bytes(saved.sealed)==bytes(profile.sealed)
print("Stage 7 dev.3 opaque profile, linked item and cursor preserved, no jobs enabled.")
assert actor.pk==apps.get_model("auth","User").objects.get(username="SyntheticUpgrade").pk
from service.models import Record, Event
assert Record.objects.get(pk=order.pk).ticket_id==ticket.pk
assert Record.objects.get(pk=ticket.pk).version==2
assert Event.objects.get(pk=evidence.pk).snapshot==evidence.snapshot
print("Stage 6 dev.1 ticket, draft, history and relationship preserved.")
from workflows.models import Task
live=Task.objects.select_related("signal").get(pk=task.pk)
assert live.project_id==live.signal.project_id==project.pk
assert live.service_id is None and live.signal.service_id is None
assert live.signal.actor_id==actor.pk and live.config==task.config and live.version==task.version
print("Existing workflow identity, subject, actor, config and version preserved.")
from notifications.models import AlertOverride, Notification, PushDelivery, PushSubscription
assert not any(model.objects.exists() for model in (AlertOverride, Notification, PushDelivery, PushSubscription))
assert Event.objects.get(pk=evidence.pk).request_key is None
print("Additive Stage 8.2 tables created with no backfilled notifications and existing Service event request key unchanged.")
PY
python backend/manage.py migrate --check
