#!/bin/bash
# Development VM only. Install OS dependencies for cross-browser tests and
# optional command-line tools that aid development automation.
# Run on the dedicated Jasper One VM:
#   sudo ./scripts/install-development-tools.sh
# Use --dry-run to print the missing packages without changing the system.
set -euo pipefail

repo=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$repo"

dry_run=false
optional=true
for arg in "$@"; do
    case "$arg" in
        --dry-run) dry_run=true ;;
        --required-only) optional=false ;;
        -h|--help)
            echo "Usage: sudo $0 [--dry-run] [--required-only]"
            echo "Installs Playwright system libraries for WebKit and Chromium."
            echo "Also installs optional tools unless --required-only is given: shellcheck xvfb ripgrep."
            exit 0
            ;;
        *)
            echo "Unknown argument: $arg" >&2
            exit 2
            ;;
    esac
done

if [[ $dry_run == false && $EUID != 0 ]]; then
    command -v sudo >/dev/null || { echo 'sudo is required for installation.' >&2; exit 1; }
    exec sudo -- bash "$repo/scripts/install-development-tools.sh" "$@"
fi

# shellcheck source=/dev/null
source /etc/os-release
if [[ ${ID:-} != ubuntu || ${VERSION_ID:-} != 26.04 || $(uname -m) != x86_64 || $(hostname -s) != jasper-one ]]; then
    echo 'Expected the dedicated Jasper One development VM: Ubuntu 26.04 x86_64 host jasper-one.' >&2
    exit 1
fi

playwright="$repo/frontend/node_modules/.bin/playwright"
if [[ ! -x "$playwright" ]]; then
    echo "Playwright is not installed. Run first: (cd frontend && npm ci --ignore-scripts)" >&2
    exit 1
fi

if [[ $dry_run == true ]]; then
    if [[ $optional == true ]]; then
        echo 'Would install optional development tools: shellcheck xvfb ripgrep'
    else
        echo 'Skipping optional development tools.'
    fi
    echo 'Would install Playwright system dependencies for WebKit and Chromium:'
    code=0
    "$playwright" install-deps --dry-run webkit chromium || code=$?
    # Playwright exits 1 when it finds missing dependencies during --dry-run.
    if (( code != 0 && code != 1 )); then exit "$code"; fi
    exit 0
fi

export DEBIAN_FRONTEND=noninteractive
apt-get update -q
# Ubuntu 26.04 WebKit links libbacktrace; Playwright's package list omits it.
apt-get install -qy --no-install-recommends libbacktrace0
if [[ $optional == true ]]; then
    echo 'Installing optional development tools: shellcheck xvfb ripgrep'
    apt-get install -qy --no-install-recommends shellcheck xvfb ripgrep
fi

echo 'Installing Playwright system dependencies for WebKit and Chromium'
(cd "$repo/frontend" && ./node_modules/.bin/playwright install-deps webkit chromium)

missing_tools=()
if [[ $optional == true ]]; then
    for tool in shellcheck xvfb-run rg; do
        command -v "$tool" >/dev/null || missing_tools+=("$tool")
    done
fi
if (( ${#missing_tools[@]} )); then
    echo "Missing tools after install: ${missing_tools[*]}" >&2
    exit 1
fi

user_home=''
if [[ -n "${SUDO_USER:-}" ]]; then
    user_home=$(getent passwd "$SUDO_USER" | cut -d: -f6 || true)
fi
[[ -n "$user_home" ]] || user_home=${HOME:-}
shopt -s nullglob
libs=("$user_home"/.cache/ms-playwright/webkit-*/minibrowser-wpe/lib/libWPEWebKit-*.so*)
if (( ${#libs[@]} == 0 )) && [[ "$user_home" != /home/jarrett ]]; then
    libs=(/home/jarrett/.cache/ms-playwright/webkit-*/minibrowser-wpe/lib/libWPEWebKit-*.so*)
fi
if (( ${#libs[@]} == 0 )); then
    echo "Note: the WebKit browser binary was not found under $user_home/.cache/ms-playwright."
    echo 'As the checkout user (jarrett), run: (cd frontend && npx playwright install webkit)'
else
    missing=$(ldd "${libs[@]}" 2>/dev/null | grep 'not found' | awk '{print $1}' | sort -u || true)
    if [[ -n "$missing" ]]; then
        echo 'Still missing WebKit libraries:' >&2
        echo "$missing" >&2
        exit 1
    fi
    echo 'WebKit system libraries verified.'
fi
echo 'Development tools installed. Retry WebKit checks as jarrett.'
