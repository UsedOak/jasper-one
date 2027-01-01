#!/bin/bash
# Called from the verified release tree, before the web service is stopped.
set -euo pipefail
packages=(nodejs apparmor fonts-liberation fonts-noto-color-emoji libasound2t64 libatk-bridge2.0-0t64
  libatk1.0-0t64 libatomic1 libatspi2.0-0t64 libdbus-1-3 libdrm2 libexpat1 libgbm1 libglib2.0-0t64
  libnspr4 libnss3 libudev1 libx11-6 libxcb1 libxcomposite1 libxdamage1 libxext6 libxfixes3 libxi6
  libxkbcommon0 libxrandr2 libxrender1 libxres1 libfontconfig1)
if ! dpkg-query -W -f='${db:Status-Status}\n' "${packages[@]}" 2>/dev/null | awk '$0!="installed"{bad=1} END{exit bad}'; then
  sudo -n apt-get update -q
  sudo -n apt-get install -qy --no-install-recommends "${packages[@]}"
fi
root=/opt/jasper-preview
core=preview-runtime
[[ -d "$core" ]] || core=frontend/node_modules/playwright-core
test "$(/usr/bin/node -p "require('./$core/package.json').version")" = 1.66.0
shell=chromium_headless_shell-1259/chrome-headless-shell-linux64/chrome-headless-shell
hash=62404d328d63a83b1c99116d53f3df17e51b9e7a2804edb9d7b99c829b63c06f
verify() { echo "$hash  $1/$shell" | sha256sum -c -; }
sudo -n install -d -m 755 "$root" "$root/browsers"
if ! verify "$root/browsers" >/dev/null 2>&1; then
  stage=$(mktemp -d)
  trap 'rm -rf -- "$stage"' EXIT
  PLAYWRIGHT_BROWSERS_PATH="$stage" /usr/bin/node "$core/cli.js" install chromium --only-shell
  verify "$stage"
  sudo -n cp -R "$stage/chromium_headless_shell-1259" "$root/browsers/"
fi
sudo -n cp -RT "$core" "$root/playwright-core"
sudo -n install -m644 scripts/render.cjs "$root/"
sudo -n chmod -R go-w,a+rX "$root"
sudo -n install -m644 scripts/jasper-preview.apparmor /etc/apparmor.d/jasper-preview
sudo -n apparmor_parser -r /etc/apparmor.d/jasper-preview
sudo -n install -m644 scripts/jasper-preview.socket scripts/jasper-preview@.service /etc/systemd/system/
sudo -n systemctl daemon-reload
sudo -n systemctl enable --now jasper-preview.socket
