#!/bin/bash
# Exercise production setup with an isolated PostgreSQL cluster and stripped runtime.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(psql -At -d postgres -c 'SHOW data_directory') == /tmp/pg_virtualenv.*/data/18/regress ]]
root=$(mktemp -d)
trap 'rm -rf -- "$root"' EXIT
tar --exclude='test*.py' --exclude='tests' --exclude='__pycache__' -cf - backend VERSION | tar xf - -C "$root"
cd "$root"
export JASPER_MODE=production JASPER_HOSTS=localhost JASPER_STORAGE="$root/objects"
JASPER_SECRET=$(openssl rand -hex 40)
export JASPER_SECRET
mkdir "$JASPER_STORAGE"
createdb jasperone
python backend/manage.py migrate --noinput >/dev/null
python backend/manage.py migrate --check
python backend/manage.py initial_domain portal.example.test --inkvoice=billing.example.test --docuseal=sign.example.test
python backend/manage.py shell <<'PY'
from django.test import Client
from django.contrib.auth.models import User
from customers.models import Customer
from projects.models import Project
from credentials.models import Entry
from configuration.models import SettingsRevision
from workflows.models import Task
assert SettingsRevision.objects.count() == 1
assert not any(model.objects.exists() for model in (User, Customer, Project, Entry, Task))
from core.endpoints import origin
assert origin("inkvoice") == "https://billing.example.test"
assert origin("docuseal") == "https://sign.example.test"
client = Client(HTTP_HOST="localhost")
assert client.get("/healthz", secure=True, HTTP_HOST="billing.example.test").status_code == 400
assert client.get("/api/session", secure=True).json()["setup"]
assert client.get("/api/session", secure=True, HTTP_HOST="portal.example.test").json()["setup"]
assert client.get("/healthz", secure=True, HTTP_HOST="unknown.example.test").status_code == 400
assert client.get("/api/customers", secure=True).status_code == 403
print("Production setup has no accounts, customers, projects, vault entries or tasks.")
PY
