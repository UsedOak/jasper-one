#!/bin/bash
# Run against an authenticated, reviewed export on the dedicated VM, with writes paused.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(hostname -s) == jasper-one && $EUID != 0 && $(cat VERSION) == 0.4.0-dev.1 ]]
[[ $1 == --backup-confirmed && $2 =~ ^[0-9.]+$ && $3 =~ ^[0-9a-f]{40}$ ]]
ip=$2
sha=$3
hostname -I | tr ' ' '\n' | grep -Fxq "$ip"
grep -Ex '0\.3\.0-dev\.3|0\.4\.0-dev\.1' /opt/jasper-one/VERSION
python3 backend/core/hosts.py "$ip,jasper-one,localhost" /etc/jasper-one/extra-hosts
grep -Fxq one.jasperitfl.com /etc/jasper-one/extra-hosts
sudo -v
systemctl is-active jasper-one
objects(){
 sudo -u jasperone bash -ec 'cd /opt/jasper-one; export JASPER_MODE=development JASPER_HOSTS=localhost JASPER_SECRET="$(openssl rand -hex 40)"; venv/bin/python backend/manage.py checkobjects'
}
fingerprint(){
 sudo -u postgres psql -XqAt -v ON_ERROR_STOP=1 jasperone <<'SQL' | sha256sum
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
SELECT format('SELECT %L, count(*), md5(coalesce(string_agg(h, '''' ORDER BY h),'''')) FROM (SELECT md5(row_to_json(t)::text) h FROM public.%I t) s',tablename,tablename) FROM pg_tables WHERE schemaname='public' AND tablename ~ '^(customers_|files_|core_event|auth_user)' ORDER BY tablename
\gexec
SELECT sequencename,last_value FROM pg_sequences WHERE schemaname='public' AND sequencename NOT LIKE 'equipment_%' ORDER BY 1;
COMMIT;
SQL
}
config(){
 sudo sha256sum /etc/jasper-one/{secret,extra-hosts,tls.crt,tls.key} | sha256sum
 stat -c '%U %G %a' /etc/jasper-one/extra-hosts
}
before=$(config)
key=""
if sudo test -e /etc/jasper-one/vault.key; then key=$(sudo sha256sum /etc/jasper-one/vault.key); fi
backup=$(sudo mktemp -d /var/backups/jasper-one-before-stage4.XXXXXXXX)
echo "Supplemental local backup $backup"
trap 'sudo systemctl start jasper-one' EXIT
sudo systemctl stop jasper-one
objects
initial=$(fingerprint)
sudo bash -euo pipefail -c '
 umask 077
 cd "$1"
 runuser -u postgres -- pg_dump -Fc jasperone > db.dump
 pg_restore -f /dev/null db.dump
 tar -C / -czf app.tgz etc/jasper-one opt/jasper-one var/lib/jasper-one etc/systemd/system/jasper-one.service
 tar tzf app.tgz >/dev/null
 sha256sum db.dump app.tgz > SHA256SUMS
 sha256sum -c SHA256SUMS
' _ "$backup"
sudo systemctl start jasper-one
trap - EXIT
for pass in 1 2; do
 echo "Installer pass $pass"
 bash install.sh --backup-confirmed "$ip" "$sha"
 systemctl is-active jasper-one
 cmp VERSION /opt/jasper-one/VERSION
 sudo grep -Fxq "JASPER_BUILD=$sha" /etc/jasper-one/development.env
 sudo -u jaspermigrate bash -ec 'cd /opt/jasper-one; export JASPER_MODE=development JASPER_HOSTS=localhost JASPER_SECRET="$(openssl rand -hex 40)"; venv/bin/python backend/manage.py migrate --check'
 objects
 [[ $(config) == "$before" && $(fingerprint) == "$initial" ]] || { echo 'Existing data or configuration changed. Stop for review.'; exit 1; }
 if [[ -z $key ]]; then key=$(sudo sha256sum /etc/jasper-one/vault.key); fi
 [[ $(sudo sha256sum /etc/jasper-one/vault.key) == "$key" ]]
 sudo -u postgres psql -XAt -v ON_ERROR_STOP=1 jasperone -c "SELECT count(*) FROM equipment_asset" | grep -Fxq 0
 echo "Pass $pass verified, including records, files, keys, migrations and hosts"
done
echo "COMPLETE $sha"
