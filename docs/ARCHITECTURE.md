# Architecture and deployment

## Target

Self-contained Linux virtual appliance on Vault; Ubuntu Server 26.04.1 LTS x86-64, native Linux services. Development VM already provisioned: 4 vCPU, 8 GB configured RAM, 220 GiB single virtual disk, UEFI/VirtIO, QEMU guest agent and TRIM; reserved LAN address and SSH working per owner. Its disk resides on the dedicated playground SSD. Keep actual addresses and access material in local configuration rather than source. Baseline backup must be confirmed before changes. Portable to another compatible VM or bare-metal Linux installation. Owner manages WAN routing/reverse proxy and intended authenticated `one.jasperitfl.com` access.

## Approved stack

- Python 3.14, Django 5.2 LTS, Django REST Framework, Gunicorn, systemd; PostgreSQL 18 as the single local relational database; PostgreSQL-backed durable jobs. No Docker deployment, separate queue/search appliance or external live storage requirement.
- React/TypeScript/Vite SPA + PWA; see design specification. Serve via appropriate local web service; authenticated application endpoints; avoid exposing database/worker ports. Confirm dependency support on actual VM and pin compatible versions; report any incompatibility rather than silently replacing stack.
- Native Linux filesystem for files, PostgreSQL for metadata, relationships, checksums, versions and search. Centralize configurable roots to allow future storage relocation without rewriting domains. Suggested FHS paths `/opt/jasper-one`, `/var/lib/jasper-one`, `/etc/jasper-one`, `/var/log/jasper-one`; exact layout may be documented by implementer.
- Restic for encrypted independent backups; version-controlled Bash installer, GitHub releases and migrations. Systemd units with dedicated least-privilege service accounts. No secrets in repo or shell history.

## Domain and authority

Jasper One authoritative: customer identity, contacts/locations, assets, projects, tickets/orders, tasks/workflows, internal file metadata and content, vault, associations, audits, internal derived metrics. Inkvoice: quotes, invoices, payments. DocuSeal: signing and executed agreement status. Gmail: mail/thread state and delivery. Preserve local synchronized references and archival copies with provenance; never rewrite authoritative external facts locally.

Stable immutable internal IDs plus human-readable identifiers where useful. Customer relationships are many-to-many where appropriate (a file can link to customer, project and asset without duplicate bytes); validate ownership consistency; prevent accidental cross-customer association. Keep asset identity distinct from deployments and ownership history, website identity distinct from individual projects. Preserve historical links, snapshots and audit events when statuses change. Separate external ID mappings by service and environment; uniqueness, transactional outbox/inbox/job processing, event deduplication and explicit tombstones/archival. All monetary amounts are USD only. Store exact decimal dollar amounts or integer cents. Never convert currencies. Store timestamps timezone-aware, display operator local time.

## Runtime and delivery

Installer must perform prerequisites/compatibility checks, install pinned dependencies, establish users/paths/permissions, initialize DB and migrations, configure services and bootstrap admin without fixed default passwords. Idempotent re-run must not erase data. Include version/build metadata, health/readiness and diagnostics with redaction. Development fixtures only behind explicit dev mode. No production mode with dev keys or fixtures. Every pushed meaningful revision is reproducible. Updates are deliberate versioned releases with preflight, backup, verified artifact, migration and rollback/recovery plan; never blindly pull main onto production.

Proposed logical source layout: `backend/`, `frontend/`, `scripts/`, `tests/`, `docs/`, root `install.sh`, `VERSION`, `CHANGELOG.md`, `AGENTS.md`. Actual source layout may evolve; document choices. Application storage stays within VM; backups must be independent of SSD/VM. Do not add a host share for live data.
