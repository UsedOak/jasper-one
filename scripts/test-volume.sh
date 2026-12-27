#!/bin/bash
# Synthetic workload. Only ever use a new pg_virtualenv cluster.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(psql -At -d postgres -c 'SHOW data_directory') == /tmp/pg_virtualenv.*/data/18/regress ]]
export JASPER_MODE=development JASPER_HOSTS=localhost
JASPER_SECRET=$(openssl rand -hex 40)
export JASPER_SECRET
createdb jasperone
python backend/manage.py migrate --noinput >/dev/null
python backend/manage.py shell < scripts/qualification_volume.py
