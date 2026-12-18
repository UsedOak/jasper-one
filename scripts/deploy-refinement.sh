#!/bin/bash
# Run against an authenticated, reviewed export on the dedicated VM, with writes paused.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(hostname -s) == jasper-one && $EUID != 0 && $(cat VERSION) == 0.5.0-dev.2 ]]
[[ $1 == --development && $2 =~ ^[0-9.]+$ && $3 =~ ^[0-9a-f]{40}$ ]]
ip=$2
sha=$3
hostname -I | tr ' ' '\n' | grep -Fxq "$ip"
grep -Ex '0\.5\.0-dev\.[12]' /opt/jasper-one/VERSION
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
key=$(sudo sha256sum /etc/jasper-one/vault.key)
objects
sudo /opt/jasper-one/manage verifyledger
verify_install(){
 echo "Installing Stage 5 projects"
 bash install.sh --development "$ip" "$sha"
 systemctl is-active jasper-one
 cmp VERSION /opt/jasper-one/VERSION
 sudo grep -Fxq "JASPER_BUILD=$sha" /etc/jasper-one/development.env
 sudo -u jaspermigrate bash -ec 'cd /opt/jasper-one; export JASPER_MODE=development JASPER_HOSTS=localhost JASPER_SECRET="$(openssl rand -hex 40)"; venv/bin/python backend/manage.py migrate --check'
 objects
 [[ $(config) == "$before" ]] || { echo 'Configuration changed. Stop for review.'; exit 1; }
 [[ $(sudo sha256sum /etc/jasper-one/vault.key) == "$key" ]]
 sudo /opt/jasper-one/manage verifyledger
 systemctl is-enabled jasper-one
 systemctl is-active jasper-workflows.timer
 echo "Verified version, files, keys, migrations, audit chain and hosts"
}
verify_install
echo "COMPLETE $sha"
