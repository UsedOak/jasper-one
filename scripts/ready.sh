#!/bin/bash
set -euo pipefail
url="https://$1:${3:-8443}"
for attempt in {1..30}; do
    if curl --noproxy '*' --cacert "$2" --max-time 3 -fs "$url/healthz" |
        python3 -Ic 'import json,sys; sys.exit(json.load(sys.stdin).get("ready") is not True)' 2>/dev/null; then
        exit 0
    fi
    if [[ $attempt != 30 ]]; then sleep 1; fi
done
echo "Readiness check failed at $url/healthz. Check jasper-one.service and the TLS certificate." >&2
exit 1
