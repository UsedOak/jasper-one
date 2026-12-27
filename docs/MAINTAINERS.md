# Technical guide

## Request and data flow

The entry point in [the browser application](../frontend/src/main.tsx) loads the minimal sign-in brand and session. React Router selects a workspace. TanStack Query manages remote state. [The URL registry](../backend/core/urls.py) directs same-origin requests to Django and Django REST Framework. [Middleware](../backend/core/middleware.py) checks installation readiness, session generation and setup restrictions. [Permissions](../backend/foundation/policy.py) are enforced again at the service boundary.

Use authenticated browser sessions for the internal API. GET /api/session returns the current identity and CSRF value. Send the latter in X-CSRFToken for writes. Do not store or log either. Use the relevant endpoint's schema for JSON and multipart payloads. For stale versions reload current values and reconcile rather than silently retrying. Handle validation, access loss and network failure separately. See [worked API guidance](CANDIDATE-GUIDE.md#api-reference-for-maintainers).

| Area | Starting point | Invariant |
|---|---|---|
| Authentication and authority | [Accounts](modules/ACCOUNTS.md) | Exactly one protected Administrator |
| Customers and related records | [Customer model](modules/CUSTOMERS.md) | Internal identity survives reference and display changes |
| Work and deadlines | [Workflow engine](modules/WORKFLOWS.md) | Versioned definitions, idempotent scheduling, explicit release evidence |
| Field work | [Service](modules/SERVICE.md) and [equipment](modules/EQUIPMENT.md) | Verify customer and site ownership |
| Attachments | [Files](modules/FILES.md) | Database metadata and protected objects must agree |
| External state | [Integrations](INTEGRATIONS.md) | Keep external authority and local decisions separate |

PostgreSQL is authoritative. Keep updates transactional, use a version check on edits and write immutable audit evidence in the same transaction. The restricted runtime role uses [explicit grants](../scripts/runtime.sql). Migrations run separately. The workflow timer invokes [a bounded management command](../backend/workflows/management/commands/process_workflows.py). Production setup skips business and provider work while retaining health, maintenance and recovery.

### Production activation

The [activation endpoint](../backend/core/activation.py) is separate from the installer's file-based deployment checkpoint. The one-time event lives in the append-only core event table. A partial unique constraint and owner account lock serialize competing requests. The server writes history in the same transaction. Sessions and workers check persisted state independently of process lifetime. Recovery requires a database containing that event. Never recreate it from a client clock.

## Local verification

Use a disposable Ubuntu environment with Python 3.14, PostgreSQL 18 and its client and common utilities, Node 22.12+ within major 22, npm, OpenSSL, curl, Git, tar and Bash. Start at the repository root. Isolate browser processes from real providers. The browser harness uses local port 18443. Run database harnesses sequentially to avoid temporary cluster port conflicts.

```bash
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install --only-binary=:all: -r backend/requirements.txt
python -m pip check
npm --prefix frontend ci --ignore-scripts --no-fund --no-audit
npm --prefix frontend run build
(cd frontend && npx playwright install --with-deps chromium webkit)
python scripts/test_release.py
pg_virtualenv -v 18 bash scripts/test.sh
pg_virtualenv -v 18 bash scripts/test-setup.sh
pg_virtualenv -v 18 bash scripts/test-stage9-upgrade.sh fresh
pg_virtualenv -v 18 bash scripts/browser.sh --browser=chromium
pg_virtualenv -v 18 bash scripts/browser.sh --browser=webkit owner16.spec.ts
```

[Python requirements](../backend/requirements.txt) pin server libraries. [Frontend package metadata](../frontend/package.json) separates application and build dependencies. Commit [the npm lock](../frontend/package-lock.json) with changes. Test a fresh schema and upgrades from supported revisions before publishing.

## Packaging and release

From a clean, published branch with authenticated Git access, run `mkdir -p logs/packages && bash scripts/package.sh logs/packages`. The builder verifies the remote SHA, archives tracked source, compiles browser assets and generates a matching SHA-256 file. Verify the digest, extract to a new directory and test both profiles on separate disposable hosts. Never use a real installation for destructive tests. The checksum verifies bytes against a trusted digest. It does not identify the publisher independently.

Review the [architecture](ARCHITECTURE.md), [engineering handoff](DEVELOPMENT.md), [decisions](DECISIONS.md) and [qualification record](STAGE-10.md) before changing scope. Preserve compatibility of runtime files, recovery units and installer checkpoints. Keep candidate publication, installation, production activation and stable tagging separate.
