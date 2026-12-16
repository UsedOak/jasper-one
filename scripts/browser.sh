#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(psql -At -d postgres -c "SHOW data_directory") == /tmp/pg_virtualenv.*/data/18/regress ]] || exit 1
export JASPER_SECRET="$(openssl rand -hex 40)" JASPER_HOSTS=localhost JASPER_MODE=development
export TEST_PASSWORD="$(openssl rand -hex 32)"
createdb jasperone
python backend/manage.py migrate --noinput >/dev/null
python backend/manage.py shell -c 'import os; from django.contrib.auth.models import User; User.objects.create_superuser("operator",password=os.environ["TEST_PASSWORD"])'
psql -X -v ON_ERROR_STOP=1 -d jasperone -c "CREATE ROLE jasperone" -f scripts/runtime.sql
export PGOPTIONS="-c role=jasperone"
temp=$(mktemp -d)
openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -subj /CN=localhost -keyout "$temp/key" -out "$temp/crt"
gunicorn --chdir backend --bind 127.0.0.1:18443 --certfile "$temp/crt" --keyfile "$temp/key" core.wsgi:application &
pid=$!
trap 'kill "$pid" || true; rm -f "$temp/key" "$temp/crt"; rmdir "$temp"' EXIT
curl -kfsS --retry 5 --retry-connrefused https://localhost:18443/healthz
kill -0 "$pid"
cd frontend
npm test -- --workers=1
