#!/bin/bash
# Run only inside pg_virtualenv. Never read installed key material.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(psql -At -d postgres -c "SHOW data_directory") == /tmp/pg_virtualenv.*/data/18/regress ]] || exit 1
umask 077
scratch=$(mktemp -d)
trap 'rm -r -- "$scratch"' EXIT
export CREDENTIALS_DIRECTORY="$scratch" JASPER_HOSTS=localhost JASPER_MODE=development
JASPER_SECRET=$(openssl rand -hex 40)
export JASPER_SECRET
openssl rand 32 > "$scratch/vault.key"
createdb jasperone
python backend/manage.py migrate --noinput >/dev/null
python backend/manage.py shell <<'PY'
from credentials import crypto
from credentials.models import Entry
from customers.models import Customer
from django.contrib.auth.models import User
owner=User.objects.create_user("synthetic")
customer=Customer.objects.create(name="Recovery fixture",kind="Business",status="Client")
entry=Entry(customer=customer,actor=owner)
entry.sealed=crypto.seal(entry.pk,entry.version,entry.key_version,{"title":"Recovery fixture"})
entry.save()
PY
pg_dump -Fc -f "$scratch/fixture.dump" jasperone
# Preserve the original DB and exercise the restored database through Django.
psql -v ON_ERROR_STOP=1 postgres -c 'ALTER DATABASE jasperone RENAME TO fixture_source'
createdb jasperone
pg_restore --exit-on-error --no-owner --no-privileges -d jasperone "$scratch/fixture.dump"
python backend/manage.py shell <<'PY'
import os
from pathlib import Path
from credentials import crypto
from credentials.models import Entry
entry=Entry.objects.get()
key=Path(os.environ["CREDENTIALS_DIRECTORY"])/"vault.key"
original=key.read_bytes()
key.unlink()
for error in (crypto.VaultKeyUnavailable, crypto.VaultIntegrityError):
    try:
        crypto.unseal(entry)
    except error:
        pass
    else:
        raise RuntimeError("Invalid restore accepted")
    key.write_bytes(os.urandom(32))
key.write_bytes(original)
assert crypto.unseal(entry)=={"title":"Recovery fixture"}
print("Synthetic restored credential verified")
PY
