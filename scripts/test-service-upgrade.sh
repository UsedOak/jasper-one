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
targets=[key for key in executor.loader.graph.leaf_nodes() if key[0] not in ("service","workflows")]
targets.append(("workflows","0001_initial"))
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
executor.migrate(executor.loader.graph.leaf_nodes())
from workflows.models import Task
live=Task.objects.select_related("signal").get(pk=task.pk)
assert live.project_id==live.signal.project_id==project.pk
assert live.service_id is None and live.signal.service_id is None
assert live.signal.actor_id==actor.pk and live.config==task.config and live.version==task.version
print("Existing workflow identity, subject, actor, config and version preserved.")
PY
python backend/manage.py migrate --check
