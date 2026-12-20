#!/bin/bash
# Offline only. One fresh PostgreSQL cluster per policy.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(psql -XAt -d postgres -c 'SHOW data_directory') == /tmp/pg_virtualenv.*/data/18/regress ]]
createdb jasperone
JASPER_SECRET="$(openssl rand -hex 40)"
JASPER_STORAGE="$(mktemp -d /tmp/jo-fixture-XXXXXXXX)"
trap 'rm -rf -- "$JASPER_STORAGE"' EXIT
export JASPER_SECRET JASPER_STORAGE JASPER_HOSTS=localhost JASPER_MODE=development
export ROUTING="${1:-current}" COHORTS="${2:-100}"
git rev-parse HEAD
python backend/manage.py migrate --noinput >/dev/null
python backend/manage.py shell -c 'import runpy; runpy.run_path("scripts/integration_deliveries.py",run_name="__main__")'
