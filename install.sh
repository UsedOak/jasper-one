#!/bin/bash
# Dedicated Ubuntu server. Invoke as the SSH user with sudo privileges.
set -euo pipefail
cd "$(dirname "$0")"
source /etc/os-release
case ${1:-} in
    --development|--backup-confirmed) mode=development ;;
    --production) mode=production ;;
    *) echo 'Choose --production or --development, then IPv4 and source SHA.' >&2; exit 1 ;;
esac
[[ $ID == ubuntu && $VERSION_ID == 26.04 && $(uname -m) == x86_64 && $EUID != 0 ]] ||
    { echo 'Expected Ubuntu 26.04 x86-64 and a non-root operator with sudo.' >&2; exit 1; }
[[ $# -le 3 ]] || exit 1
bind=${2:-}
build=${3:-}
if [[ -f publication.json && ! -e .git ]]; then
    if [[ -z $bind ]]; then
        mapfile -t ips < <(hostname -I | tr ' ' '\n' | grep -E '^[0-9.]+$')
        [[ ${#ips[@]} == 1 ]] || { echo "Specify one assigned IPv4 address after the mode." >&2; exit 1; }
        bind=${ips[0]}
    fi
    if [[ -z $build ]]; then build=$(python3 -I -c 'import json; print(json.load(open("publication.json"))["build"])'); fi
fi
[[ $bind =~ ^[0-9.]+$ ]] && hostname -I | tr ' ' '\n' | grep -Fxq "$bind" || exit 1
: "${build:?Supply the verified full commit SHA}"
app=/opt/jasper-one
etc=/etc/jasper-one
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
if [[ -f publication.json && ! -e .git ]]; then
    python3 -I scripts/release.py package "$build" > "$work/publication.json"
else
    [[ $mode == development ]] || { echo 'Production requires the verified release package.' >&2; exit 1; }
    python3 -I scripts/release.py check "$build" > "$work/publication.json"
    mkdir "$work/source"
    git archive "$build" | tar xf - -C "$work/source"
    cd "$work/source"
fi
initial_domain=""
inkvoice=""
docuseal=""
if [[ ! -e $app/VERSION ]]; then
    initial_domain=${JASPER_INITIAL_DOMAIN:-}
    inkvoice=${JASPER_INKVOICE_HOST:-}
    docuseal=${JASPER_DOCUSEAL_HOST:-}
    if [[ -t 0 ]]; then
        if [[ ! -v JASPER_INITIAL_DOMAIN ]]; then
            read -r -p 'Jasper One domain (Enter for LAN only): ' initial_domain
        fi
        if [[ ! -v JASPER_INKVOICE_HOST ]]; then
            read -r -p 'Inkvoice hostname (Enter to configure later): ' inkvoice
        fi
        if [[ ! -v JASPER_DOCUSEAL_HOST ]]; then
            read -r -p 'DocuSeal hostname (Enter to configure later): ' docuseal
        fi
    fi
    python3 -I - "$initial_domain" "$inkvoice" "$docuseal" <<'PYDOMAIN'
import runpy, sys
rules = runpy.run_path("backend/core/hosts.py")
try:
    names = [rules["domain_name"](sys.argv[1])] if sys.argv[1] else []
    sites = {k: rules["provider_domain"](v) for k,v in zip(rules["PROVIDERS"], sys.argv[2:]) if v}
    rules["validate_sites"](names, sites)
except ValueError:
    sys.exit("Use separate exact hostnames without ports, paths or wildcards. Provider connections use HTTPS.")
PYDOMAIN
fi
sudo -v
sudo touch /run/jasper-maintenance.lock
sudo chmod 644 /run/jasper-maintenance.lock
exec 9</run/jasper-maintenance.lock
flock -n 9 || { echo 'Maintenance is already active.' >&2; exit 1; }
if [[ ! -e $app/VERSION ]] && { sudo test -e "$etc" || sudo test -e /var/lib/jasper-one || sudo test -e "$app"; }; then
    echo "Existing installation material found. Recover it before installing." >&2
    exit 1
fi
if [[ -e $app/VERSION ]]; then
    sudo grep -Fxq "JASPER_MODE=$mode" "$etc/$mode.env" ||
        { echo 'Mode mismatch. Use a clean host for a different mode.' >&2; exit 1; }
    for name in secret push.key vault.key tls.key tls.crt $mode.env; do
        sudo test -s "$etc/$name" || { echo "Recover missing $name before upgrade." >&2; exit 1; }
    done
    if sudo test -f "$etc/independent.enabled"; then
        sudo test -x /usr/bin/restic
        sudo test -s /etc/jasper-recovery/password
        sudo test -s "$etc/repository.id"
    fi
    sudo test -f "$etc/extra-hosts"
    sudo test -d /var/lib/jasper-one/objects
    sudo test -x "$app/venv/bin/python"
    sudo test ! -L "$app/backend"
    sudo test ! -L "$app/venv"
    sudo grep -Fxq "JASPER_BIND=$bind" "$etc/$mode.env"
    sudo bash -ec 'cmp <(openssl pkey -in /etc/jasper-one/tls.key -pubout) <(openssl x509 -in /etc/jasper-one/tls.crt -pubkey -noout)'
    if ! sudo -u postgres psql -XAt -v ON_ERROR_STOP=1 jasperone -c "SELECT count(*) FROM django_migrations WHERE app='core' AND name='0014_account_vault_access'" | grep -qx 1; then
        sudo python3 -I scripts/release.py resume "$build"
    fi
    if [[ $(sudo -u postgres psql -XAt jasperone -c "SELECT to_regclass('public.core_operation') IS NOT NULL") == t ]]; then
        sudo -u postgres psql -XAt -v ON_ERROR_STOP=1 jasperone -c "SELECT count(*) FROM core_operation WHERE state IN ('running','uncertain') OR (target='backup' AND state='queued')" | grep -qx 0
    fi
fi
phase() { sudo python3 -I scripts/release.py "$1" "$build"; }
# Keep operator-managed additions independent of the regenerated service environment.
hosts="$etc/extra-hosts"
sudo install -d -m 755 "$etc"
if ! sudo test -e "$hosts"; then
    sudo install -o root -g root -m 644 /dev/null "$hosts"
fi
python3 backend/core/hosts.py "$bind,jasper-one,localhost" "$hosts"
if [[ ! -e $app/VERSION ]]; then
    packages=()
    if [[ $mode == development ]]; then packages=(nodejs npm); fi
    sudo apt-get update -q
    sudo apt-get install -qy --no-install-recommends python3.14-venv postgresql-18 "${packages[@]}" restic openssh-client libseccomp2 openssl ca-certificates curl
fi
if ! test -x /usr/bin/ssh-keyscan || ! test -x /usr/bin/sftp; then
    sudo apt-get install -qy --no-install-recommends openssh-client
fi
python3 -c 'import sys; assert sys.version_info[:2] == (3,14)'
if [[ $mode == development ]]; then
    node -e 'let [a,b]=process.versions.node.split(".").map(Number); if(a!==22||b<12) process.exit(1)'
    (cd frontend && npm ci --ignore-scripts --no-fund --no-audit && npm run build)
fi
sudo systemctl enable --now postgresql@18-main
db() { sudo -u postgres psql -X -v ON_ERROR_STOP=1 "$@"; }
[[ $(db -Atc 'show server_version_num') == 18???? ]]
if [[ ! -e $app/VERSION ]]; then
    [[ $(db -Atc "SELECT count(*) FROM pg_database WHERE datname='jasperone'") == 0 ]]
    [[ $(db -Atc "SELECT count(*) FROM pg_roles WHERE rolname IN ('jasperone','jaspermigrate')") == 0 ]]
fi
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
bash scripts/install-preview.sh
phase prepared
if [[ -f /etc/systemd/system/jasper-workflows.timer ]]; then
    sudo systemctl stop jasper-workflows.timer
fi
if [[ -f /etc/systemd/system/jasper-workflows.service ]]; then
    # An active oneshot normally reports "activating" until its command exits.
    # shellcheck disable=SC2016 # Evaluate service state inside the bounded child.
    timeout 120 bash -ec 'until [[ $(systemctl show -p ActiveState --value jasper-workflows.service) == inactive ]]; do sleep 1; done' || {
        echo 'Check workflow service state before retrying the same build.' >&2
        exit 1
    }
fi
if [[ -f /etc/systemd/system/jasper-one.service ]]; then sudo systemctl stop jasper-one.service; fi
phase paused
sudo python3.14 -m venv "$app/venv"
sudo "$app/venv/bin/pip" install --only-binary=:all: -r backend/requirements.txt
sudo "$app/venv/bin/pip" check
sudo -u jasperone "$app/venv/bin/python" -I - < scripts/test-preview.py
if ! sudo test -f "$etc/secret"; then
    sudo bash -c 'umask 077; openssl rand -hex 48 > /etc/jasper-one/secret'
fi
sudo bash -c 'umask 077; printf "JASPER_MODE=%s\nJASPER_SECRET=%s\nJASPER_HOSTS=%s,jasper-one,localhost\nJASPER_HOSTS_FILE=/etc/jasper-one/extra-hosts\nJASPER_BIND=%s\nJASPER_BUILD=%s\n" "$3" "$(cat /etc/jasper-one/secret)" "$1" "$1" "$2" > "/etc/jasper-one/$3.env"' _ "$bind" "$build" "$mode"
if ! sudo test -f "$etc/tls.key"; then
    sudo openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:P-256 -out "$etc/tls.key"
    sudo chmod 600 "$etc/tls.key"
fi
if ! sudo test -f "$etc/tls.crt"; then
    sudo openssl req -x509 -key "$etc/tls.key" -days 365 -subj /CN=jasper-one -addext "subjectAltName=IP:$bind,DNS:jasper-one" -out "$etc/tls.crt"
fi
openssl x509 -in "$etc/tls.crt" -noout -fingerprint -sha256
previous=$(sudo mktemp -d "$app/.previous.XXXXXXXX")
if [[ $mode == production ]]; then
    mkdir "$work/runtime"
    tar --exclude='test*.py' --exclude='tests' --exclude='__pycache__' -cf - backend | tar xf - -C "$work/runtime"
    sudo cp -R "$work/runtime/backend" "$previous/backend"
    for unit in scripts/jasper-{one,workflows,recovery}.service scripts/manage; do
        sed -e 's/development.env/production.env/g' -e 's/development console/console/' "$unit" > "$work/${unit##*/}"
    done
else
    sudo cp -R backend "$previous/backend"
fi
units=scripts
if [[ $mode == production ]]; then units=$work; fi
sudo chmod -R u=rwX,go=rX "$previous/backend"
if sudo test -d "$app/backend"; then
    sudo mv -T --exchange "$previous/backend" "$app/backend"
else
    sudo mv "$previous/backend" "$app/backend"
fi
sudo install -m 644 VERSION "$app/"
sudo install -m 644 "$work/publication.json" "$app/publication.json"
sudo install -m 644 "$work/publication.json" "$app/installation.json"
sudo bash scripts/install-frontend.sh "$app/frontend"
sudo install -m 644 frontend/package-lock.json "$app/frontend/"
sudo install -m 750 "$units/manage" "$app/manage"
id jasperbackup &>/dev/null || sudo useradd --system --user-group --no-create-home --shell /usr/sbin/nologin jasperbackup
sudo install -d -m 711 -o jasperbackup -g jasperbackup /var/lib/jasper-destination
sudo install -d -m 700 -o jasperbackup -g jasperbackup /var/lib/jasper-destination/scratch
sudo install -m 644 scripts/jasper-destination.socket scripts/jasper-destination@.service scripts/jasper-transfer.socket scripts/jasper-transfer@.service /etc/systemd/system/
sudo install -m 644 scripts/destination.py scripts/independent.py scripts/repository.py "$app/"
sudo install -m 644 "$units/jasper-recovery.service" /etc/systemd/system/
phase migrating
sudo -u jaspermigrate env JASPER_MODE="$mode" bash -c 'export JASPER_HOSTS=localhost JASPER_SECRET="$(openssl rand -hex 40)"; cd /opt/jasper-one; venv/bin/python backend/manage.py migrate --noinput'
db -d jasperone < scripts/runtime.sql
if [[ -n $initial_domain || -n $inkvoice || -n $docuseal ]]; then
    sudo -u jaspermigrate env JASPER_MODE="$mode" JASPER_HOSTS=localhost JASPER_SECRET="$(openssl rand -hex 40)" \
        "$app/venv/bin/python" "$app/backend/manage.py" initial_domain "$initial_domain" --inkvoice="$inkvoice" --docuseal="$docuseal"
fi
phase migrated
sudo install -m 644 "$units/jasper-workflows.service" scripts/jasper-workflows.timer "$units/jasper-one.service" /etc/systemd/system/
# Owner-confirmed O08 operational retention (2026-12-25): keep redacted system logs 30 days with a size cap.
sudo install -d -m 755 /etc/systemd/journald.conf.d
sudo install -m 644 scripts/journald-jasper-one.conf /etc/systemd/journald.conf.d/jasper-one.conf
sudo systemctl restart systemd-journald
# Only the measurement and observation time are readable by the service.
if bytes=$(sudo du -s -B1 /var/log/journal | cut -f1) && [[ $bytes =~ ^[0-9]+$ ]]; then
    printf '{"bytes":%s,"epoch":%s}\n' "$bytes" "$(date +%s)" > "$work/journal-size.json"
    sudo install -m 644 "$work/journal-size.json" "$app/"
fi
sudo "$app/manage" verifyledger
sudo systemctl daemon-reload
sudo systemctl enable --now jasper-destination.socket jasper-transfer.socket
sudo systemctl enable jasper-one
sudo systemd-run --quiet --wait --pipe --collect --uid=jasperone --working-directory="$app" \
    -p "EnvironmentFile=$etc/$mode.env" -p "LoadCredential=vault.key:$etc/vault.key" \
    -p "LoadCredential=push.key:$etc/push.key" "$app/venv/bin/python" backend/manage.py verify_installation
phase activating
sudo systemctl restart jasper-one
bash scripts/ready.sh "$bind" "$etc/tls.crt"
sudo systemd-run --quiet --wait --pipe --collect --uid=jasperone --working-directory="$app/backend" \
    -p "EnvironmentFile=$etc/$mode.env" "$app/venv/bin/python" manage.py process_workflows --verify-build "$build"
sudo systemctl enable --now jasper-workflows.timer
systemctl is-active --quiet jasper-workflows.timer
phase verified
printf '\nJasper One is ready. Open https://%s:8443/\n' "$bind"
echo 'Manage custom domains and provider addresses in Admin > Network access. Configure DNS and HTTPS separately.'
if [[ $(db -d jasperone -Atc 'SELECT count(*) FROM auth_user WHERE is_superuser') == 0 ]]; then
    echo 'For initial setup, run sudo /opt/jasper-one/manage owner USERNAME'
fi
