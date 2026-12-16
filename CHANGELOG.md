# Changelog

## 0.1.0-dev.2 — 2026-12-15

- Owner approved the foundational interface and physically checked mobile formatting for dev.1. Recorded customer identity and opportunity decisions.
- Migration 0002 applies an ICU secondary-strength username collation to the existing unique column. Case-insensitive natural-key authentication, model validation, owner setup/reset and database enforcement preserve account identity, spelling and password hashes. Shared throttling for equivalent spellings. Collision preflight aborts atomically without merging users. One deployed account, no observed case collision.
- On the VM, npm ci --ignore-scripts and npm run build succeeded. pg_virtualenv -v 18 bash scripts/test.sh passed 11 tests including password sensitivity, reset, throttling and direct database insert/update conflicts. pg_virtualenv -v 18 bash scripts/browser.sh passed 5 Chromium viewports using mixed-case login. Deployment and hosted checks pending at commit time.

## 0.1.0-dev.1 — isolated verification and CLI follow-up, 2026-12-15

- Revision 864108d installed from an LF archive with a matching SHA256 after transfer. Health, preserved rejection event, 7 backend tests and 5 restricted-grant browser tests passed on VM.
- Hosted run 49688507172 installed dependencies and built the UI but the disposable cluster guard refused the test environment. Use the server-reported temporary data directory as in the browser suite, independent of the chosen test port. Refuse normal data paths before creating a test database.
- Use canonical Python path to eliminate Python 3.14 prefix warnings in the owner command. Bash syntax and isolated tests checked locally on the VM. No migrations. Hosted execution pending at commit time.

## 0.1.0-dev.1 — reproducibility follow-up, 2026-12-15

- Commit 621c065 deployed from a verified LF export. Pinned HTTPS readiness passed, same rejection audit UUID survived reinstallation and no owner was pre-created. First Windows archive with CRLF failed at Bash option parsing before installation. Enforce LF in Git. No schema changes.
- Hosted workflow run 49688272057 stopped before tests because Ubuntu 24.04 lacked postgresql-18. Add checksum-pinned PostgreSQL repository key, Noble PGDG packages and isolated Python environment to CI only. Update action runtimes. Ubuntu 26.04 VM uses its existing repositories. Local archive syntax checked. Hosted rerun pending at commit time.

## 0.1.0-dev.1 — 2026-12-15

### Implemented
- Development-only native Ubuntu installer, local PostgreSQL 18 peer roles, Django 5.2/DRF, Gunicorn TLS service and static React shell. Core migration 0001 adds throttling and append-only-for-runtime authentication events alongside Django auth/session migrations.
- Interactive owner creation/reset, CSRF, secure cookies, password validation, rate limits, restricted APIs, sign-out. Responsive light/dark sign-in, synthetic task and project overview, filter/expand controls and live version/database details. Basic readiness and CI definition.

### Verified on the development VM
- Owner confirmed completed independent VM backup. Host and resources inspected. Python 3.14.4, Django 5.2.20, DRF 3.18.3, PostgreSQL 18.7, Gunicorn 27.0.1, Node 22.22.1, npm 9.2.0. pip check clean. npm audit --omit=dev reported zero locally. npm ci --ignore-scripts and npm run build passed on VM.
- pg_virtualenv -v 18 bash scripts/test.sh passed seven tests after correcting same-origin test requests and a POST session response bug. pg_virtualenv -v 18 bash scripts/browser.sh passed five Chromium sizes (320×640, 390×844, 768×1024, 1024×768, 1440×900) with restricted runtime grants. Visual review of login and phone/desktop dashboard. Inter font import corrected during build.
- bash install.sh --backup-confirmed with local IP and candidate identifier succeeded twice after dependency preflight. Existing 16 migration rows retained, no migrations pending. systemctl is-active jasper-one and pinned HTTPS /healthz passed. Rejected sign-in recorded on installed database. git diff --cached --check and targeted secret inspection passed.

### Deployment and limitations
- Development candidate installed. First owner password remains owner-controlled. See docs/DEVELOPMENT.md for verification and recovery. No production deployment. Fresh OS replay on a second VM, hosted CI result, physical iOS/Safari, owner acceptance, independent restore, complete audit protection and Development Center history pending. No business modules, live integrations, passkeys, MFA or offline PWA implementation.

## Planning baseline — 2026-12-15 (pre-development)

### Added
- Product scope, engineering agent instructions, approved stack and deployment direction, design charter, domain requirements, integration boundaries, security/recovery and staged acceptance gates.
- Decision register with explicit exclusions and unresolved items.

### Verified / implemented
- Documentation package only. No Jasper One application, installer, tests, deployment, production activation or integration has been implemented or verified by this package.
- Development VM readiness and SSH are owner-reported; clean baseline backup pending confirmation.

### Known issues / incomplete
- See `docs/DECISIONS.md` for unresolved details and conflicts; external contracts not validated.

Future entries: version, date, commit/build, added/improved/fixed, broken/incomplete/known issues, verification commands/results, deployment state and migrations/recovery notes. Do not report untested work as verified.
