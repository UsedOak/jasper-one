#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
JASPER_SECRET="$(openssl rand -hex 40)"
export JASPER_SECRET JASPER_HOSTS=localhost JASPER_MODE=development
[[ $(psql -At -d postgres -c "SHOW data_directory") == /tmp/pg_virtualenv.*/data/18/regress ]] || { echo 'Run inside pg_virtualenv'; exit 1; }
createdb jasperone
python backend/manage.py check
python backend/manage.py makemigrations --check --dry-run
python backend/manage.py test core customers files equipment foundation projects workflows service configuration notifications credentials finance --noinput
bash -n install.sh
