#!/bin/bash
# Dedicated Jasper One VM only. Outer transport returns the encrypted archive byte-for-byte.
set -euo pipefail
[[ $(hostname -s) == jasper-one && $EUID == 0 ]]
umask 077
mode=$1
out=$2
operator=${SUDO_USER:?Run via sudo}
home=$(getent passwd "$operator" | cut -d: -f6)
[[ $out == "$home/jo-refine/"* && $(realpath "$out") == "$out" && -d $out ]] || exit 1
safe=$(mktemp -d /var/tmp/jo-recovery.XXXXXXXX)
trap 'rm -rf -- "$safe"' EXIT
cd "$safe"
if [[ $mode == capture ]]; then
 while true; do
  IFS= read -rsp "New independent backup passphrase (16+ characters, save privately): " RESTIC_PASSWORD; echo
  if (( ${#RESTIC_PASSWORD} < 16 )); then echo "Too short. Please use at least 16 characters."; continue; fi
  IFS= read -rsp "Confirm backup passphrase: " again; echo
  [[ $RESTIC_PASSWORD == "$again" ]] && break
  echo "Entries did not match. Please retry."
 done
 unset again
 export RESTIC_PASSWORD RESTIC_REPOSITORY="$safe/repository"
 restic init -q
 mkdir snapshot
 test -s /etc/jasper-one/vault.key
 test -s /etc/jasper-one/push.key
 systemctl is-active jasper-one
 trap 'systemctl start jasper-one; rm -rf -- "$safe"' EXIT
 systemctl stop jasper-one
 runuser -u postgres -- pg_dump -Fc jasperone > snapshot/database.dump
 tar -C / -cf snapshot/runtime.tar etc/jasper-one opt/jasper-one var/lib/jasper-one etc/systemd/system/jasper-one.service
 systemctl start jasper-one
 trap 'rm -rf -- "$safe"' EXIT
 pg_restore -f /dev/null snapshot/database.dump
 (cd snapshot && sha256sum database.dump runtime.tar > checks)
 restic backup -q snapshot
 restic check --read-data -q
 unset RESTIC_PASSWORD
 tar cf - repository | runuser -u "$operator" -- bash -ec 'umask 077; set -C; cat > "$1/bundle.tar"' _ "$out"
 echo 'Encrypted snapshot created and checked'
elif [[ $mode == restore ]]; then
 cmp "$out/bundle.tar" "$out/returned.tar"
 IFS= read -rsp "Enter the same independent backup passphrase to rehearse recovery: " RESTIC_PASSWORD; echo
 export RESTIC_PASSWORD RESTIC_REPOSITORY="$safe/repository"
 tar xf "$out/returned.tar" --no-same-owner
 restic check --read-data -q
 restic restore latest --target "$safe/restored" --verify -q
 unset RESTIC_PASSWORD
 cd restored/snapshot
 sha256sum -c checks
 tar xf runtime.tar
 for f in vault.key push.key secret tls.key tls.crt development.env extra-hosts; do cmp -s "etc/jasper-one/$f" "/etc/jasper-one/$f"; done
 [[ $(stat -c '%a' restored/snapshot/etc/jasper-one/push.key) == 600 ]]
 openssl x509 -in etc/jasper-one/tls.crt -pubkey -noout | cmp - <(openssl pkey -in etc/jasper-one/tls.key -pubout)
 echo "Configuration, hostnames, authentication, vault and TLS material verified."
 mv database.dump "$safe/"
 mv etc/jasper-one/vault.key "$safe/"
 mv etc/jasper-one/push.key "$safe/"
 mv var/lib/jasper-one/objects "$safe/"
 mv opt/jasper-one/backend "$safe/"
 mv opt/jasper-one/VERSION "$safe/"
 cd "$safe"
 JASPER_SECRET="$(cat restored/snapshot/etc/jasper-one/secret)"
 export JASPER_SECRET
 chmod 700 restored
 chown -R jasperone:jasperone database.dump backend objects vault.key push.key VERSION
 chown jasperone:jasperone "$safe"
 runuser -u jasperone -- env HOME="$safe" pg_virtualenv -v 18 bash -se <<'ISOLATED'
set -euo pipefail
[[ $(psql -At -d postgres -c 'SHOW data_directory') == /tmp/pg_virtualenv.*/data/18/regress ]] || exit 1
createdb jasperone
pg_restore --exit-on-error --no-owner --no-privileges -d jasperone database.dump
export JASPER_HOSTS=localhost JASPER_MODE=development JASPER_STORAGE="$PWD/objects" CREDENTIALS_DIRECTORY="$PWD"
py=/opt/jasper-one/venv/bin/python
"$py" backend/manage.py migrate --check
"$py" backend/manage.py checkobjects
"$py" backend/manage.py shell -c '
from equipment.models import Backup, Asset
from equipment.vault import unpack, cipher
from credentials.models import Entry
from credentials.crypto import unseal
from customers.models import Customer
from files.models import Revision
from notifications.models import PushSubscription
from notifications.push import load_vapid, public_key, seal_subscription_fields, unseal_subscription
from django.contrib.auth.models import User
from django.db import connection
from django.utils.timezone import now
from uuid import uuid4
with connection.cursor() as cur:
    cur.execute("SHOW data_directory")
    assert cur.fetchone()[0].startswith("/tmp/pg_virtualenv.")
cipher()
vapid = load_vapid()
assert len(public_key(vapid)) > 40
probe = PushSubscription(id=uuid4(), account_id=uuid4(), version=1, generation=1)
seal_subscription_fields(probe, "https://push.example.test/synthetic", b"\x04" + b"k" * 64, b"a" * 16)
assert unseal_subscription(probe) == ("https://push.example.test/synthetic", b"\x04" + b"k" * 64, b"a" * 16)
unreadable = 0
for subscription in PushSubscription.objects.iterator(chunk_size=1):
    try:
        unseal_subscription(subscription)
    except Exception:
        unreadable += 1
        PushSubscription.objects.filter(pk=subscription.pk, disabled_at__isnull=True).update(disabled_at=now(), failure="expired")
print("Synthetic push key and subscription encryption verified; unreadable restored subscriptions disabled:", unreadable)
for entry in Entry.objects.iterator(chunk_size=1):
    unseal(entry)
print("Restored credential records verified:", Entry.objects.count())
for revision in Backup.objects.iterator(chunk_size=1):
    unpack(revision)
print("Restored users, customers, equipment, file revisions and decrypted configuration revisions:", User.objects.count(), Customer.objects.count(), Asset.objects.count(), Revision.objects.count(), Backup.objects.count())
'
if test -f backend/foundation/ledger.py; then "$py" backend/manage.py verifyledger; fi
ISOLATED
 echo "ISOLATED RESTORE VERIFIED"
else exit 1; fi
