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

## Mandatory foundation contracts · 0.4.0-dev.2

Keep one local PostgreSQL database and the modular Django application. Domain records use permanent UUIDs, protected foreign keys, uniqueness and validation constraints. Numbers come from noncycling sequences and cannot be reassigned. Never reset sequences to close gaps. Files retain existing physical keys and foreign keys. The additive identity column gives legacy revisions, objects, links and events stable UUIDs. The digest remains a storage lookup key. Framework users, sessions, throttles and migration bookkeeping retain framework keys.

Use foundation.policy for business access, version checks, customer ownership, new work, active equipment, explicit transfers, merges and recent equipment-bound vault grants. Archive and Do Not Engage preserve history and existing commitments. Neither authorizes new business or asset edits. Restricted relationship transitions need reasons. Moving an asset requires a reason and changing owner also requires confirmation. Preserve original provenance. Deferred composite foreign keys check location ownership and warranty attachment membership at commit, including multi-row merges.

Enclose writes, history and event publication in one transaction. Acquire the established domain write lock, check submitted versions against current state, then append through foundation.ledger.record_history. A stale edit is a 409. Keep file generations, equipment and label versions and signed two-party merge previews. Unlinking a file association preserves the events and revisions. Protect history at the database and runtime role boundaries.

### Accountability

The source tables retain prior evidence. No synthetic events or historical chain are created during migration. New entries include actor when known, source record identity, subject, customer where applicable, UTC creation time and an allowlisted change projection. Authentication failures have no authenticated actor. The protected source retains written reasons, with an HMAC in the audit projection. Sensitive fields never belong in reasons. Use the internal correct operation to reference a later reasoned event for the same record. No update, delete, clear or administrator exception.

A transaction-scoped advisory lock serializes journal positions. The application secret authenticates canonical JSON of each audit row, its predecessor digest and its optional business event with HMAC-SHA256. verifyledger checks continuity and signatures. Independent copies and separately recorded heads are needed to detect privileged rollback or tail removal. A compromised host with the key could forge a new chain. Keep the secret through recovery. Rotation needs an explicit verification plan.

### Business events

Business is a separate immutable projection for replay. Schema 1 includes a UUID, event name, UTC time, actor, source, entity type and UUID, optional customer, position, unique source token and allowlisted metadata. One source record publishes at most once. Distinguish this from repeating an independent user command. Use command versions and upload nonces at entry. Activities mirrored for contextual visibility must not double-publish. Reads and authentication stay audit-only. No credentials, arbitrary text, configuration content or QR payloads enter the business metadata.

Use replay(after=last_committed_position, limit=100) in ascending order, up to 500 per call. Audit-only gaps are expected. Consumers must deduplicate by UUID and advance their own durable checkpoint only after handling each event. Introduce new schema versions for incompatible changes. No scheduler, workflow delivery or integration workers are enabled.

### Discovery and overview

Register typed server-owned providers in foundation.search. Each must enforce visibility before ranking, limiting and returning any description. Both provisioned roles can search business records. Exclude administrative data. POST /api/search uses session, CSRF and a bounded JSON body (8 KiB limit). `q` is bounded; optional `state` (`active`, `archived`, `restricted` for Do Not Engage) and `customer` UUID filters apply per provider, and a merge-source customer filter resolves to the surviving customer. The default returns archived and restricted records with plain state labels; an empty query is allowed only with a category, state or customer filter. Never put queries in URLs or browser storage. Use internal links, eight visible hits per group and one extra row to indicate refinement. Parameterized PostgreSQL LIKE and pg_trgm similarity use lower-case GIN indexes. Reference numbers, serials, normalized MACs and exact QR matches take priority. QR targets resolve to internal records only. Suppress recycled files, trash, retired assignments, vault data, private notes and secrets. Archived and restricted records remain clearly marked. No external index.

`resolve(category, id)` returns the current visible projection for one stored library item, following customer merges to the survivor and excluding merged identities, trash, retired QR labels and other no-longer-visible targets. Personal saved searches (limit 20), recent items (limit 12) and bookmarks (limit 50) live in the additive `Account.search` JSON column (`core.0013_account_search`) and use `GET/POST /api/search/library` with business access and session CSRF. Library changes are personal data and write no business audit events. Stale bookmarks return `available: false`, no URL and a plain reason; stale recent items are dropped. Library limits and storage rules are owner-confirmed (2026-12-25); see [decisions](DECISIONS.md#stage-83-discovery-implementation-choices--2026-12-25).

GET /api/overview reads current counts, warning windows, recent non-vault business events, unique file object bytes, available volume space and database version. Relationship counts exclude merged identities. The current-customer total excludes archives. Active equipment matches the registry default. Expirations include today and use America/New_York. No activity is backfilled. The customer directory batches retired identifiers by merge depth, pages by 24 and retains name and contact lookup.

Reporting endpoints use `BusinessAccess` for both operating roles. `GET /api/reports` returns the owner-confirmed current metrics; `GET /api/reports/history` returns bounded business-date ranges (default 30 days, maximum 366 inclusive days, active business timezone boundaries) with sections for customers, pipeline, projects, Service, warranties, obligations, financial records and integration health. Historical internal sections combine record/task timestamps with safe business events and state that they do not reconstruct point-in-time snapshots where no history is saved. Financial history reads the latest saved provider observation on or before range end for each currently valid active linked invoice or agreement and never calls a provider or adds older snapshots together. Integration history shows observation counts in range separately from current provider status. Returned projections contain no secrets, raw provider payloads, keys, provider titles or IDs. The `/reports` print layout is internal browser printing only. Exports use `GET /api/exports/preview` and `POST /api/exports/download` with `BusinessAccess`, CSRF on download and an 8 KiB request limit. Scopes stay separate: `internal` builds branded searchable internal PDF, CSV files in a ZIP with formula protection, JSON and a full ZIP with SHA-256 manifest from safe report projections; `handover` builds one customer archive of current revisions of active directly linked non-folder Files up to 500 files and 128 MiB, excluding portraits, archived/trashed files, prior revisions, notes, audit, finance and provider data, and fails closed on missing or corrupt blobs; `recovery` is catalogued as unavailable because backups use the separate recovery process. Successful downloads append one metadata-only Audit event (`source: foundation.export`) with actor, optional customer FK, scope, format, range, counts and size; previews are not audited and no Business event is added. Export projections and history contain no vault data, credentials, configuration archives, raw mail, note bodies, provider payloads or customer files. No schema or migration is added by these exports. All report, export and search API responses use `Cache-Control: no-store`, and early request-size rejections keep that header plus the Content-Security-Policy. The PWA service worker caches only the versioned static shell; business responses, credentials, vault data, protected downloads and exports never enter browser caches.

## Search field register · 0.4.0-dev.3

Every future module must document searchable fields, excluded fields and their privacy rationale, authorization, result context, pagination, directory behavior and tests before acceptance. All providers require active business access. More fetches the next eight matches in the selected category using a stable ordering. The shared Suggest control uses POST /api/suggest with a server allowlist, explicit selection, prefix and frequency ranking, case-insensitive grouping and optional manufacturer scope. Exclude archived, merged, retired and restricted sources from suggestions.

| Provider | Included operational fields |
| --- | --- |
| Customers | Display and legal name, industry, tags, acquisition category and detail, referrer name, website, phone, email, CUS number |
| Contacts | Name, role, email, phone, customer name |
| Locations | Name, address, city, region, country, postal code, customer name |
| Opportunities | Name, stage, next step, customer name |
| Equipment | Name, category, manufacturer, model, serial, MAC, firmware, EQ number, customer, placement, site name, address, city, postal code and structured component values |
| Projects | Project name, reference, type, status, customer name, linked website name and domain, service location name, address, city and postal code |
| Websites | Name, domain, platform, customer name |
| Tickets and work orders | Title, stored reference, customer name |
| Documents and forms | Name, category and file type. Revision and linked customer names provide context; metadata only, never file bodies or secrets |
| QR | Active identifier, purpose and associated customer or asset name. Opaque input only, never a destination |

Customer and contact notes, preferences, opportunity commentary, site instructions, equipment notes, legacy specifications, warranty terms and revision notes may contain private information unrelated to finding a record. Exclude them from discovery. No file bodies, configuration data or metadata, credentials, security records, audit payloads, cryptographic material or raw QR targets in returned descriptions. Never suggest serials, MACs or record identifiers. The shared foundation catalog defines acquisition options and hardware validation. No configuration GUI is activated.

## Visual refinement · dev.4

The business overview aggregates decimal opportunity estimates, stage counts and limited follow-up lists. Reuse customer queries for industry and source facets and the equipment list for warranty counts. PostgreSQL groups distinct eligible IDs before pagination. Component keys are additive in foundation.catalog. No new tables, background workers or external data sources.

## Projects and websites

See modules/PROJECTS.md. The projects app shares PostgreSQL and the customer/file advisory transaction lock. Optimistic project versions cover edits and links. A separate website version protects edits across projects. Before a customer merge the signed preview also binds project identities and versions. Transfer projects, sites and existing resource owners atomically. Reject ambiguous duplicate website domains within the survivor. Preserve event customer IDs, deployment snapshots and original encrypted revision context.

Every project write appends a protected Event via record_history. The shared audit projection binds changes and reasons by HMAC. Business events carry the project identity and version without arbitrary free text. Configuration associations, manual tests, exports and preview requests do not publish business events. Milestones have protected UUIDs and logical removal. Deployment, Material and Configuration use typed foreign keys and uniqueness constraints. Future work orders and tickets can reference Project and Deployment without transferring asset ownership. Financial and signing links must respect external identifiers and activation rules.

Search contracts cover project name, reference, type, lifecycle, customer, service location, website name and domain. Websites search by name, domain, platform and customer. The directory also filters infrastructure discipline. Autocomplete allows platform, hosting provider and registrar only from eligible sites. Exclude technical entries, network addresses, notes, internal checklists, protected configuration associations, repository URLs and handover details.

## Stage 5 event processing

Actions create actions. Events create actions and events. The calendar supports the workflow. It does not drive the workflow.

The modular monolith includes a durable inbox, versioned definitions, scheduled actions, protected relationships and append-only workflow logs in the same PostgreSQL transaction as the ledger. A native systemd timer drives bounded internal dispatch and retries. No external broker or scheduling service is required. Business configuration owns the rules. System administration owns service health. See [the workflow contract](modules/WORKFLOWS.md) for registries, time semantics, limits and adapter boundaries.

## Stage 5.5 account boundary

Django auth.User remains the login principal and stable target of existing foreign keys. core.Account binds a permanent UUID to that row. A single active staff superuser is the Administrator. A provisioned nonstaff, nonsuperuser account is a Power User. Other combinations fail closed. The migration requires one valid owner for a populated installation. Bootstrap is limited to an empty installation. PostgreSQL protects the sole administrator, immutable role flags and identity, terminal retirement and a monotonic session generation.

Use foundation.policy BusinessAccess, BusinessConfiguration, PersonalAccess and Administration. DRF defaults to Administration. Explicitly gate HTML routes as well. Security events use core.Event with an optional account UUID and immutable ledger entry. They have no business projection. Workflow timer entries record System, the originating signal and initiating user. Preserve the transactional writer lock, unique outcome slots and optimistic record versions for both roles. Session and account subjects come from server authentication. See [Accounts](modules/ACCOUNTS.md).

## Stage 6 Service records

Service uses protected UUID records and per-kind PostgreSQL sequences. The customer write lock serializes intake, conversion, status changes, follow-up and merge transfers. Requests use actor-scoped creation keys or a synthetic source and request UUID. Content conflicts fail closed. Immutable event snapshots bind the record version, change and reason to the common journal. Business projections contain IDs and versions without message bodies or internal notes. Ticket and order search is bounded. Provisional intake is excluded from global discovery.

Signals and tasks require exactly one project or service subject. A database trigger checks the task against its originating signal. Existing project paths keep their project foreign keys. Manual ticket follow-ups use the existing signal, outcome slot, deadline, priority, system attribution and workflow history infrastructure. Service follow-up completion records its own outcome without running project recipes. No second scheduler exists.

### Service intake and relationships · 0.6.0-dev.2

Migration service.0003_routing preserves existing identities and adds a protected opportunity relationship, delivery deduplication and typed asset, location, project or Files revision references. Delivery and reference rows are append-only. Their source request and Service events provide the searchable and audited parent. Detached references remain in history. Recheck ownership and availability on access. Do not index delivery IDs or protected object identities separately. Held objects use Files storage and acquire customer-visible revisions only after disposition. Review and routing share the advisory lock with customer edits. The durable request fingerprint includes supporting file names and content digests.

Versioned internal Service actions run transactionally through the shared planner and task writer. Configuration changes apply prospectively. No background job or user-supplied evidence can authorize execution. The disconnected authority function returns no proof. Positive paths replace it only inside isolated tests. Coverage is provisional, and agreement terms await O07. Stage 7 must verify the actual providers and eligibility rules before supplying evidence.

### Stage 7 protected integration setup

IntegrationSetting holds a single sealed profile per provider. IntegrationChange is append-only and records the acting Administrator, revision, action and separately encrypted reason. Both changes and the shared journal are committed together. The audit projection excludes configuration, provider names and credentials. These protected administration records are intentionally excluded from business discovery, activity and exports. No credentials are loaded by scheduled jobs. The status API verifies local decryption without returning settings. Profile updates require fresh authentication and server-side session, role and version checks. An unreadable profile fails closed. Offline adapter functions never take credentials or issue approval.

### Protected inbox · 0.7.0-dev.2

Core migration 0006 preserves source accounts, immutable activation timestamps, per-account message identities, thread fingerprints and encrypted originals. A complete incremental batch commits its cursor, dispositions, linked synthetic intake, business records, follow-ups and history together. The deployed Gmail adapter can only submit unverified correspondence. Synthetic routing remains constrained by the disposable PostgreSQL guard. No incoming HTTP route can set source trust.

BusinessAccess covers the bounded review queue, latest ten contextual decisions and customer corrections. The customer merge preview binds correspondence revisions. Administration covers connection state, reauthentication, credential handling and transport actions. Protected originals, identities, message headers and configuration are deliberately excluded from universal search, business events and dashboard summaries. Audit entries authenticate versioned encrypted decision evidence. Production authority remains blocked. See [development connections](modules/INTEGRATION-SETUP.md).

## Stage 8.4 credential vault

The `credentials` app stores customer credentials separately from the Stage 4 equipment configuration vault and the Stage 7 provider setup. `credentials.Entry` keeps protected plain links (customer, optional customer-owned site, project and equipment), optional expiry date, archive state, version, key version and an AES-256-GCM envelope. Title, category, flexible field labels and values are encrypted with the preserved `vault.key`, a fresh 96-bit nonce per write, envelope version `v1` and authenticated context binding entry UUID, version and key version. No key or plaintext value is stored in PostgreSQL outside the envelope.

Both operating roles use `BusinessAccess`; anonymous callers receive 403. Unlock verifies the current password with the shared Attempt counters, grants the actor's session 180 seconds and clears the grant on lock, password change or session end. Every read and write after unlock rechecks the grant on the server. List responses are masked; reveal and copy return one field and append metadata-only audit rows through `foundation.ledger.record_history` with source `credentials.event`, entity `credential`. Lifecycle actions add safe business events with version and field count only. Reject wrong-customer links, stale versions, archived edits, unmasked billing references and restricted-customer creation or restore.

Credential data is deliberately excluded from searchable records, suggestions, activity projections, reports, exports and notifications. No provider is registered in foundation.search for credentials. Entry pointer metadata stays plain for ownership checks, reminders and merges; customer merges move entries and keep the ciphertext valid because customer identity is not part of the authenticated context.

The `/vault` screen is available to both operating roles. It confirms the current password, shows a countdown and auto-locks, renders masked cards, and calls the API for reveal, copy, draft, save, archive and restore. The customer picker uses the shared relationship search; site, project and equipment choices come from `/api/credentials/options` and stay scoped to the selected customer. Edits, archive and restore save only mutable entry columns. Values live in component memory, clear on save, cancel, lock, auto-lock and unmount, and the page is hidden in print media. See [Stage 8.4 plan](STAGE-8.4.md) and [security and recovery](SECURITY_RECOVERY.md#stage-84-credential-vault).
