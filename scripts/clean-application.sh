#!/bin/bash
# Fresh application + runtime role rehearsal, never targets system PostgreSQL or systemd.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(psql -At -d postgres -c 'SHOW data_directory') == /tmp/pg_virtualenv.*/data/18/regress ]] || exit 1
base=$(mktemp -d)
trap 'rm -rf -- "$base"' EXIT
umask 077
JASPER_SECRET="$(openssl rand -hex 40)"
export JASPER_MODE=development JASPER_HOSTS=localhost JASPER_SECRET
export CREDENTIALS_DIRECTORY=$base JASPER_STORAGE=$base/objects
mkdir "$JASPER_STORAGE" "$base/frontend"
openssl rand 32 > "$base/vault.key"
sha256sum "$base/vault.key" > "$base/checks"
createdb jasperone
psql -d jasperone -v ON_ERROR_STOP=1 -c 'CREATE ROLE jasperone'
for pass in 1 2; do
    python3.14 -m venv "$base/venv"
    "$base/venv/bin/pip" install --only-binary=:all: -r backend/requirements.txt
    "$base/venv/bin/pip" check
    (cd frontend && npm ci --ignore-scripts --no-fund --no-audit && npm run build)
    cp -R backend VERSION "$base/"
    if [[ $pass == 2 ]]; then
        touch "$base/frontend/dist/assets/obsolete.js"
    fi
    bash scripts/install-frontend.sh "$base/frontend"
    diff -qr frontend/dist "$base/frontend/dist"
    if [[ $pass == 2 ]]; then
        previous=("$base"/frontend/.release.*/dist/assets/obsolete.js)
        [[ ${#previous[@]} == 1 && -f ${previous[0]} ]]
    fi
    manage=("$base/venv/bin/python" "$base/backend/manage.py")
    "${manage[@]}" migrate --noinput
    "${manage[@]}" migrate --check
    psql -X -v ON_ERROR_STOP=1 -d jasperone -f scripts/runtime.sql
    PGOPTIONS="-c role=jasperone" "${manage[@]}" verifyledger
    sha256sum -c "$base/checks"
    PGOPTIONS="-c role=jasperone" "${manage[@]}" checkobjects
    PGOPTIONS="-c role=jasperone" "${manage[@]}" shell -c '
from django.test import Client
from equipment.vault import cipher
from equipment.models import Asset
cipher()
assert not Asset.objects.exists()
c = Client(HTTP_HOST="localhost")
assert c.get("/healthz", secure=True).json()["ready"]
assert c.get("/projects", secure=True).status_code == 200
assert c.post("/api/projects", {}, secure=True).status_code == 403
assert c.get("/equipment", secure=True).status_code == 200
assert c.post("/api/equipment", {}, secure=True).status_code == 403'
    echo "Application install pass $pass OK"
done
