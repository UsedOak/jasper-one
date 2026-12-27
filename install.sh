#!/bin/bash
# Development VM only. Invoke as the SSH user with sudo privileges.
set -euo pipefail
cd "$(dirname "$0")"
source /etc/os-release
[[ $ID == ubuntu && $VERSION_ID == 26.04 && $(uname -m) == x86_64 &&
   $(hostname -s) == jasper-one && $EUID != 0 &&
   ( ${1:-} == --development || ${1:-} == --backup-confirmed ) ]] || { echo 'Expected dedicated Jasper One development VM'; exit 1; }
bind=${2:?Supply the assigned development IPv4 address}
[[ $bind =~ ^[0-9.]+$ ]] && hostname -I | tr ' ' '\n' | grep -Fxq "$bind" || exit 1
build=${3:-$(git rev-parse HEAD)}
[[ $build =~ ^[0-9a-f]{40}$ || $build =~ ^candidate-[0-9a-f]{12}$ ]] || exit 1
app=/opt/jasper-one
etc=/etc/jasper-one
sudo -v
# Keep operator-managed additions independent of the regenerated service environment.
hosts="$etc/extra-hosts"
sudo install -d -m 755 "$etc"
if ! sudo test -e "$hosts"; then
    sudo install -o root -g root -m 644 scripts/extra-hosts "$hosts"
fi
python3 backend/core/hosts.py "$bind,jasper-one,localhost" "$hosts"
sudo apt-get update -q
sudo apt-get install -qy --no-install-recommends python3.14-venv postgresql-18 nodejs npm restic libseccomp2 openssl ca-certificates curl
python3 -c 'import sys; assert sys.version_info[:2] == (3,14)'
node -e 'let [a,b]=process.versions.node.split(".").map(Number); if(a!==22||b<12) process.exit(1)'
sudo systemctl enable --now postgresql@18-main
db() { sudo -u postgres psql -X -v ON_ERROR_STOP=1 "$@"; }
[[ $(db -Atc 'show server_version_num') == 18???? ]]
(cd frontend && npm ci --ignore-scripts --no-fund --no-audit && npm run build)
for role in jasperone jaspermigrate; do
    id "$role" &>/dev/null || sudo useradd --system --user-group --no-create-home --shell /usr/sbin/nologin "$role"
    if [[ $(db -Atc "SELECT 1 FROM pg_roles WHERE rolname='$role'") != 1 ]]; then
        sudo -u postgres createuser "$role"
    fi
done
if [[ $(db -Atc "SELECT 1 FROM pg_database WHERE datname='jasperone'") != 1 ]]; then
    sudo -u postgres createdb -O jaspermigrate jasperone
fi
[[ $(db -Atc "SELECT pg_get_userbyid(datdba) FROM pg_database WHERE datname='jasperone'") == jaspermigrate ]]
db -d jasperone -c 'REVOKE ALL ON DATABASE jasperone FROM PUBLIC; GRANT CONNECT ON DATABASE jasperone TO jasperone;'
# Ledger authentication and existing sessions depend on the original application secret.
if [[ $(db -d jasperone -Atc "SELECT to_regclass('public.core_event') IS NOT NULL") == t ]] && ! sudo test -s "$etc/secret"; then
    echo 'Restore the existing application secret before upgrading.' >&2
    exit 1
fi
[[ $(db -d jasperone -Atc "SELECT count(*) FROM pg_available_extensions WHERE name='pg_trgm'") == 1 ]]
# Never silently replace a lost encryption key on a populated system.
if ! sudo test -e "$etc/vault.key"; then
    if [[ $(db -d jasperone -Atc "SELECT to_regclass('public.equipment_backup') IS NOT NULL") == t ]]; then
        echo 'Restore the existing vault key before continuing.' >&2
        exit 1
    fi
    sudo bash -ec 'umask 077; set -C; openssl rand 32 > /etc/jasper-one/vault.key'
fi
[[ $(sudo stat -c '%u:%a:%s' "$etc/vault.key") == 0:600:32 ]]
# Never silently replace a lost push signing key once subscriptions exist.
if ! sudo test -e "$etc/push.key"; then
    if [[ $(db -d jasperone -Atc "SELECT to_regclass('public.notifications_pushsubscription') IS NOT NULL") == t ]] && \
       [[ $(db -d jasperone -Atc "SELECT count(*) FROM notifications_pushsubscription") != 0 ]]; then
        echo 'Restore the existing push signing key before continuing.' >&2
        exit 1
    fi
    sudo bash -ec 'umask 077; set -C; openssl rand 32 > /etc/jasper-one/push.key'
fi
[[ $(sudo stat -c '%u:%a' "$etc/push.key") == 0:600 ]]
sudo test -s "$etc/push.key"
sudo install -d -m 755 "$app" "$app/frontend" "$etc"
sudo install -d -o jasperone -g jasperone -m 700 /var/lib/jasper-one /var/lib/jasper-one/objects
sudo python3.14 -m venv "$app/venv"
sudo "$app/venv/bin/pip" install --only-binary=:all: -r backend/requirements.txt
sudo "$app/venv/bin/pip" check
if ! sudo test -f "$etc/secret"; then
    sudo bash -c 'umask 077; openssl rand -hex 48 > /etc/jasper-one/secret'
fi
sudo bash -c 'umask 077; printf "JASPER_MODE=development\nJASPER_SECRET=%s\nJASPER_HOSTS=%s,jasper-one,localhost\nJASPER_HOSTS_FILE=/etc/jasper-one/extra-hosts\nJASPER_BIND=%s\nJASPER_BUILD=%s\n" "$(cat /etc/jasper-one/secret)" "$1" "$1" "$2" > /etc/jasper-one/development.env' _ "$bind" "$build"
if ! sudo test -f "$etc/tls.key"; then
    sudo openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out "$etc/tls.key"
    sudo chmod 600 "$etc/tls.key"
fi
if ! sudo test -f "$etc/tls.crt"; then
    sudo openssl req -x509 -key "$etc/tls.key" -days 365 -subj /CN=jasper-one -addext "subjectAltName=IP:$bind,DNS:jasper-one" -out "$etc/tls.crt"
fi
openssl x509 -in "$etc/tls.crt" -noout -fingerprint -sha256
if systemctl is-active -q jasper-workflows.timer; then sudo systemctl stop jasper-workflows.timer jasper-workflows.service; fi
if systemctl is-active -q jasper-one.service; then sudo systemctl stop jasper-one.service; fi
sudo cp -R backend VERSION "$app/"
sudo bash scripts/install-frontend.sh "$app/frontend"
sudo install -m 644 frontend/package-lock.json "$app/frontend/"
sudo install -m 750 scripts/manage "$app/manage"
sudo install -m 644 scripts/independent.py scripts/repository.py "$app/"
sudo install -m 644 scripts/jasper-recovery.service /etc/systemd/system/
sudo -u jaspermigrate bash -c 'export JASPER_MODE=development JASPER_HOSTS=localhost JASPER_SECRET="$(openssl rand -hex 40)"; cd /opt/jasper-one; venv/bin/python backend/manage.py migrate --noinput'
db -d jasperone < scripts/runtime.sql
sudo install -m 644 scripts/jasper-workflows.service scripts/jasper-workflows.timer scripts/jasper-one.service /etc/systemd/system/
# Owner-confirmed O08 operational retention (2026-12-25): keep redacted system logs 30 days with a size cap.
sudo install -d -m 755 /etc/systemd/journald.conf.d
sudo install -m 644 scripts/journald-jasper-one.conf /etc/systemd/journald.conf.d/jasper-one.conf
sudo systemctl restart systemd-journald
sudo "$app/manage" verifyledger
sudo systemctl daemon-reload
sudo systemctl enable jasper-one
sudo systemctl restart jasper-one
sudo systemctl enable --now jasper-workflows.timer
curl --retry 6 --retry-connrefused --cacert "$etc/tls.crt" -fsS "https://$bind:8443/healthz"
echo 'Use sudo /opt/jasper-one/manage owner USERNAME for initial setup.'
