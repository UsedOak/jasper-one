#!/bin/bash
# Run against an authenticated, reviewed export on the dedicated VM, with writes paused.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(hostname -s) == jasper-one && $EUID != 0 && $(cat VERSION) == 0.4.0-dev.2 ]]
[[ $1 == --backup-confirmed && $2 =~ ^[0-9.]+$ && $3 =~ ^[0-9a-f]{40}$ ]]
ip=$2
sha=$3
hostname -I | tr ' ' '\n' | grep -Fxq "$ip"
grep -Ex '0\.4\.0-dev\.[12]' /opt/jasper-one/VERSION
python3 backend/core/hosts.py "$ip,jasper-one,localhost" /etc/jasper-one/extra-hosts
grep -Fxq one.jasperitfl.com /etc/jasper-one/extra-hosts
for script in install.sh scripts/manage scripts/deploy-refinement.sh; do bash -n "$script"; done
sudo -v
systemctl is-active jasper-one
objects(){
 sudo -u jasperone bash -ec 'cd /opt/jasper-one; export JASPER_MODE=development JASPER_HOSTS=localhost JASPER_SECRET="$(openssl rand -hex 40)"; venv/bin/python backend/manage.py checkobjects'
}
config(){
 sudo sha256sum /etc/jasper-one/{secret,extra-hosts,tls.crt,tls.key} | sha256sum
 stat -c '%U %G %a' /etc/jasper-one/extra-hosts
}
before=$(config)
sudo test -s /etc/jasper-one/vault.key
key=""
if sudo test -e /etc/jasper-one/vault.key; then key=$(sudo sha256sum /etc/jasper-one/vault.key); fi
backup=$(sudo mktemp -d /var/backups/jasper-one-before-refinement.XXXXXXXX)
echo "Supplemental local backup $backup"
trap 'sudo systemctl start jasper-one' EXIT
sudo systemctl stop jasper-one
objects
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
baseline="$backup/db.dump"
for pass in 1 2; do
 echo "Installer pass $pass"
 bash install.sh --backup-confirmed "$ip" "$sha"
 systemctl is-active jasper-one
 cmp VERSION /opt/jasper-one/VERSION
 sudo grep -Fxq "JASPER_BUILD=$sha" /etc/jasper-one/development.env
 sudo -u jaspermigrate bash -ec 'cd /opt/jasper-one; export JASPER_MODE=development JASPER_HOSTS=localhost JASPER_SECRET="$(openssl rand -hex 40)"; venv/bin/python backend/manage.py migrate --check'
 objects
 [[ $(config) == "$before" ]] || { echo 'Configuration changed. Stop for review.'; exit 1; }
 python3 scripts/verify_stage4.py "$baseline"
 if [[ $pass == 1 ]]; then
    baseline="$backup/installed.dump"
    sudo bash -ec 'umask 077; runuser -u postgres -- pg_dump -Fc jasperone > "$1"' _ "$baseline"
 fi
 if [[ -z $key ]]; then key=$(sudo sha256sum /etc/jasper-one/vault.key); fi
 [[ $(sudo sha256sum /etc/jasper-one/vault.key) == "$key" ]]
 sudo /opt/jasper-one/manage verifyledger
 echo "Pass $pass verified, including records, files, keys, migrations and hosts"
done
echo "COMPLETE $sha"
