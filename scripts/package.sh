#!/bin/bash
# Build both installer profiles from a single published source revision.
set -euo pipefail
cd "$(dirname "$0")/.."
pin=$(git rev-parse HEAD)
out=$(realpath -e "${1:?Supply an output directory}")
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
mkdir "$stage/jasper-one"
python3 -I scripts/release.py check "$pin" > "$stage/jasper-one/publication.json"
git archive "$pin" VERSION backend frontend scripts install.sh docs/licenses docs/INSTALLATION.md docs/SECURITY_RECOVERY.md docs/USER-GUIDE.md docs/OPERATIONS.md docs/modules/WORKFLOWS.md | tar xf - -C "$stage/jasper-one"
cd "$stage/jasper-one"
(cd frontend && npm ci --ignore-scripts --no-fund --no-audit && npm run build)
cp -R frontend/node_modules/playwright-core preview-runtime
file="jasper-one-$(cat VERSION)-$pin.tar.gz"
tar --exclude=frontend/node_modules --exclude="deploy-*.sh" --exclude=extra-hosts --exclude=recovery-check.sh --exclude=.git --owner=0 --group=0 -czf "$out/$file" .
cd "$out"
sha256sum "$file" > "$file.sha256"
cat "$file.sha256"
