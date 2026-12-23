#!/bin/bash
# Run against an authenticated, reviewed export on the dedicated VM, with writes paused.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(hostname -s) == jasper-one && $EUID != 0 && $(cat VERSION) == 0.7.0-dev.23 ]]
[[ $1 == --development && $2 =~ ^[0-9.]+$ && $3 =~ ^[0-9a-f]{40}$ ]]
ip=$2
sha=$3
hostname -I | tr ' ' '\n' | grep -Fxq "$ip"
grep -Ex '0\.7\.0-dev\.(17|18|19|20|21|22|23)' /opt/jasper-one/VERSION
python3 backend/core/hosts.py "$ip,jasper-one,localhost" /etc/jasper-one/extra-hosts
grep -Fxq one.jasperitfl.com /etc/jasper-one/extra-hosts
for script in install.sh scripts/install-frontend.sh scripts/manage scripts/deploy-refinement.sh; do bash -n "$script"; done
sudo -v
systemctl is-active jasper-one
objects(){
 sudo -u jasperone bash -ec 'cd /opt/jasper-one; export JASPER_MODE=development JASPER_HOSTS=localhost JASPER_SECRET="$(openssl rand -hex 40)"; venv/bin/python backend/manage.py checkobjects'
}
config(){
 sudo sha256sum /etc/jasper-one/{secret,extra-hosts,tls.crt,tls.key} | sha256sum
 stat -c '%U %G %a' /etc/jasper-one/extra-hosts
}
db_check(){
 sudo -u postgres psql -XAtq -v ON_ERROR_STOP=1 -d jasperone -c "$1"
}
identity(){
 db_check "SELECT id, username, date_joined, password FROM auth_user WHERE is_superuser AND is_active AND is_staff" | sha256sum
}
records(){
 db_check "SELECT (SELECT count(*) FROM customers_customer), (SELECT count(*) FROM projects_project),
  (SELECT count(*) FROM projects_website), (SELECT count(*) FROM equipment_asset),
  (SELECT count(*) FROM equipment_backup), (SELECT count(*) FROM files_revision),
  (SELECT count(*) FROM workflows_recipe)"
}
[[ $(db_check "SELECT count(*) FROM auth_user WHERE is_superuser") == 1 ]]
[[ $(db_check "SELECT count(*) FROM auth_user WHERE is_superuser AND is_active AND is_staff") == 1 ]]
service_counts(){
 if [[ $(db_check "SELECT to_regclass('public.service_record') IS NOT NULL") == t ]]; then
  db_check "SELECT (SELECT count(*) FROM service_record), (SELECT count(*) FROM service_event)"
 else
  echo '0|0'
 fi
}
service_before=$(service_counts)
original=$(identity)
business=$(records)
before=$(config)
sudo test -s /etc/jasper-one/vault.key
key=$(sudo sha256sum /etc/jasper-one/vault.key)
objects
sudo /opt/jasper-one/manage verifyledger
verify_install(){
 echo "Installing Stage 7 integration setup"
 bash install.sh --development "$ip" "$sha"
 systemctl is-active jasper-one
 cmp VERSION /opt/jasper-one/VERSION
 diff -qr frontend/dist /opt/jasper-one/frontend/dist
 systemctl show jasper-one --property=ExecStart --value | grep -Fq -- '--no-control-socket'
 sudo grep -Fxq "JASPER_BUILD=$sha" /etc/jasper-one/development.env
 sudo -u jaspermigrate bash -ec 'cd /opt/jasper-one; export JASPER_MODE=development JASPER_HOSTS=localhost JASPER_SECRET="$(openssl rand -hex 40)"; venv/bin/python backend/manage.py migrate --check'
 objects
 [[ $(config) == "$before" ]] || { echo 'Configuration changed. Stop for review.'; exit 1; }
 [[ $(sudo sha256sum /etc/jasper-one/vault.key) == "$key" ]]
 sudo /opt/jasper-one/manage verifyledger
 [[ $(service_counts) == "$service_before" ]]
 [[ $(identity) == "$original" && $(records) == "$business" ]]
 [[ $(db_check "SELECT count(*) FROM auth_user u JOIN core_account a ON a.user_id=u.id
    WHERE u.is_superuser AND u.is_active AND u.is_staff AND NOT a.retired AND NOT a.required") == 1 ]]
 [[ $(db_check "SELECT count(*) FROM pg_index WHERE indexrelid='jo_single_admin'::regclass AND indisunique AND indisvalid") == 1 ]]
 echo "Protected Administrator identity, password verifier and business record counts preserved"
 systemctl is-enabled jasper-one
 systemctl is-active jasper-workflows.timer
 echo "Verified version, files, keys, migrations, audit chain and hosts"
}
verify_install
pg_virtualenv -v 18 bash scripts/verify-access.sh
echo "COMPLETE $sha"
