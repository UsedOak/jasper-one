# Stage 8.3 · Discovery, reporting and portability — technical plan

**Status:** Chunks 1–4 implemented and source-verified · 2026-12-25 · `0.8.0-dev.10`. Chunk 1 adds the read-only reporting center and the owner-confirmed initial BI metric catalog (O08, 2026-12-25). Chunk 2 adds discovery and search: filters, saved searches, recent items, bookmarks and the full Search screen. Chunk 3 adds reporting date ranges, historical views and internal print layouts. Chunk 4 adds scoped internal exports, customer handover archives and metadata-only export audit. Chunk 5 remains planned. See the [development handoff](DEVELOPMENT.md#current-development-handoff) for checks and carryovers.

**Read with:** [Roadmap](ROADMAP.md), [architecture](ARCHITECTURE.md), [decisions](DECISIONS.md), [security and recovery](SECURITY_RECOVERY.md), [business modules](modules/BUSINESS_MODULES.md), [files](modules/FILES.md) and the [development handoff](DEVELOPMENT.md#current-development-handoff).

## 1. Scope and boundaries

Stage 8.3 has three connected parts:

1. **Discovery and search.** Extend native PostgreSQL search across eligible linked records, save searches and bookmarks, add recent items, filters and a full search screen. Check permissions before results, counts, suggestions and previews. Search file metadata only.
2. **Reporting center.** Show current and contextual historical measures from Jasper One and verified provider snapshots. Define every metric's source, unit, date basis, business timezone, exclusions and freshness. Show unavailable data distinctly from zero. Reconcile exact USD totals against eligible Inkvoice fixtures without double counting linked projects or orders.
3. **Portable exports.** Produce branded searchable PDFs, usable spreadsheets, machine-readable exports and organized ZIP packages with manifests. Keep customer handover, authorized internal export and recovery backup separate. Preview scope, enforce permissions at download and audit exports.

The initial BI metric catalog and measurement rules are owner-confirmed (O08, 2026-12-25). See [decisions](DECISIONS.md#o08-remaining-confirmations--2026-12-25).

Out of scope for Stage 8.3, with no implied authority:

- Customer-facing authenticated portal or customer-facing service and installation PDF reports. These remain excluded by scope.
- Live provider calls, provider writes, real push, key changes or production activation.
- Stage 8.4 credential vault.
- Stage 9 administration, backup orchestration, guided recovery and platform diagnostics.
- General ledger, payment processing, e-signing or native accounting.

Preserve all existing data, provider links, keys, workflow revisions, audit history, Stage 7/7.5/8.1/8.2 evidence and the untracked owner directive.

## 2. Carryovers to Stage 10

Keep these as unverified. Do not treat a mock, browser emulation or unit test as installed or live evidence.

| Carryover | Current status | Destination | Rule |
|---|---|---|---|
| Physical iPhone, iPad and desktop checks | Unverified. Browser viewport checks validate layout only. | Stage 10 qualification | Record physical checks separately. |
| Real OS Web Push, trusted HTTPS and push-service egress | Unverified. Stage 8.2 used synthetic push transport. | Stage 10 qualification | No live push or certificate change in Stage 8.3. |
| Live Gmail, Inkvoice and DocuSeal qualification | Unverified. Provider snapshots and metrics use synthetic fixtures and recorded observations. | Stage 10 qualification | No live provider calls or writes. |
| Owner acceptance of reporting metrics and exports | Pending. | Owner review / Stage 10 | Report source/date/freshness honestly; no false claim of live data. |
| Physical print and PDF output | Chunk 4 provides branded searchable internal PDFs with text-extraction and page-break checks. Physical printer checks and owner acceptance of PDF layout remain unverified. | Stage 10 / owner review | Do not claim physical print or owner acceptance from automated checks. |
| Physical touch checks for the full Search screen | Chunk 2 is implemented on source with browser viewport checks. Physical touch-device checks remain unverified. | Stage 10 qualification | Record physical checks separately. |

## 3. Current behavior and gaps

| Requirement area | Current code | Gap |
|---|---|---|
| Initial metric catalog | `foundation/overview.py` shows dashboard totals; provider data is shown per opportunity or project. | No single reporting projection with confirmed metric definitions, availability, date basis and freshness. |
| Provider financial totals | Provider links store sealed latest observations in `InboxItem` snapshots (`core/provider_sync.py`). | No business-wide exact USD totals from linked Inkvoice invoices net of partial payments and reversals. |
| Executed agreements | DocuSeal submission links store state and signer detail. | No executed agreement count with explicit purpose and availability rules. |
| Integration health | `core/integrations.py` and `core/provider_sync.py` expose per-integration diagnostics. | No business-safe integration health summary with last successful sync and open exceptions. |
| Search discovery | `/api/search` provides grouped PostgreSQL search with exact and fuzzy matching, category, state and customer filters, per-hit resolution and metadata-only file/form matching; `/api/search/library` stores personal saved searches, recent items and bookmarks in `Account.search`; `/search` is the full Search screen. | No planned chunk 2 gap. Physical touch checks remain Stage 10. |
| Contextual printing and historical views | `/api/reports/history` returns bounded business-date sections for customers, pipeline, projects, Service, warranties, obligations, financial records and integration health; `/reports` shows the range form, historical sections and an internal Print button with print-only measurement notes. | No planned chunk 3 gap. Branded searchable PDFs and exports remain chunk 4. Physical print checks remain Stage 10. |
| Exports | `/api/exports/preview` and `/api/exports/download` provide internal PDF/CSV/JSON/ZIP exports, a separate bounded customer handover archive and metadata-only audit events; `/reports` has the Reporting exports panel with preview, download, error/retry and separate recovery notice. | No planned chunk 4 gap. Chunk 5 closeout, owner acceptance and physical print/device checks remain. |

## 4. Chunk 1 · Reporting center and metric catalog

### 4.1 Endpoint and response contract

Add read-only `GET /api/reports` with `BusinessAccess` for both operating roles. The response contains:

- `generatedAt`: UTC report generation time.
- `businessDate`: current date in the active business timezone.
- `timezone` and `timezoneLabel`: active business timezone from the current settings revision.
- `groups`: ordered reporting groups. Each metric carries `key`, `label`, `source`, `unit`, `dateBasis`, `timezone`, `exclusions`, `freshness`, `status`, `value`, `display`, `detail` and `unavailableReason`.

A metric with missing provider data has `status: "unavailable"`, `value: null` and `display: "Unavailable"`. It is never silently shown as zero.

### 4.2 Initial metrics

| Metric | Source | Unit | Date basis | Exclusions and rules |
|---|---|---|---|---|
| Open opportunities | Jasper One opportunities | Count | Current stage at load | Exclude `Deferred`, `Lost` and `Converted`; include `Accepted` until converted; exclude archived opportunities and archived, merged or Do Not Engage customers. |
| Open opportunity value | Jasper One opportunity values | USD | Current stage at load | Same scope; sum recorded values only; empty values are reported as missing, not zero; this is estimated opportunity value, not a provider financial total. |
| Accepted opportunities | Jasper One opportunities | Count | Current stage at load | `Accepted` stage only; same customer and archive exclusions. |
| Converted opportunities | Jasper One opportunities | Count | Current stage at load | `Converted` stage only; same customer and archive exclusions. |
| Active projects | Jasper One projects | Count | Current status at load | Exclude archived, `Completed` and `Cancelled` projects and archived, merged or Do Not Engage customers. |
| Open overdue project actions | Jasper One workflow actions | Count | Current deadlines in the business timezone | Open project actions with a deadline before report time; closed, skipped and cancelled actions excluded; same project and customer exclusions. |
| Open workflow actions | Jasper One workflow actions | Count | Current state at load | Open action tasks on active projects and unarchived, unresolved Service records; closed, skipped and cancelled actions excluded; archived, merged or Do Not Engage customers excluded. |
| Open Service tickets | Jasper One Service records | Count | Current status at load | Unarchived tickets excluding `Resolved`, `Closed` and `Cancelled`; archived, merged or Do Not Engage customers excluded. |
| Overdue Service follow-ups | Jasper One Service follow-up tasks | Count | Current deadlines in the business timezone | Unfinished Service follow-up tasks past deadline; archived, resolved, closed and cancelled records excluded; archived, merged or Do Not Engage customers excluded. |
| Orders waiting for billing review | Jasper One Service orders | Count | Current order billing state at load | Unarchived orders with billing state `Pending invoice`, including completed orders awaiting verified payment; archived, merged or Do Not Engage customers excluded. |
| Warranties expiring within 30 days | Jasper One equipment warranties | Count | Business date through 30 calendar days after it | Exclude retired assets, archived, merged or Do Not Engage customers, already expired warranties and warranties not yet started. |
| Executed agreements | Linked DocuSeal agreement observations | Count | Latest successful provider check per linked agreement | Active links with purpose Agreement and state `completed`; service coverage submissions excluded; links failing current customer or scope checks excluded; each active link counted once. Unavailable when DocuSeal sync is not verified and enabled. |
| Invoiced USD | Linked Inkvoice invoice observations | USD | Latest successful provider check per linked invoice | Active invoice, deposit and balance links; exclude draft and voided invoices; links failing current customer or scope checks excluded; exact cents from provider snapshots; projects and orders are never added. |
| Paid USD | Linked Inkvoice invoice observations | USD | Latest successful provider check per linked invoice | Sum of currently applied payments per included invoice; removed or reversed payments net out; payment totals above invoice total show metrics as unavailable for review. |
| Outstanding balance | Linked Inkvoice invoice observations | USD | Latest successful provider check per linked invoice | Invoiced USD minus paid USD for included invoices. |
| Integration health | Configured provider sync state | Status | Last successful sync per configured integration | Per-provider status for Gmail, Inkvoice and DocuSeal; last successful sync, open provider/discovery exceptions and reason; unconfigured integrations show unavailable, not healthy or zero. |

Unreadable provider snapshots, missing mandatory invoice fields and payment totals above the invoice total make affected provider metrics unavailable. Provider metrics use the last successful check time as freshness; internal metrics use report generation time.

### 4.3 Screen

Add `/reports` and the **Reports** navigation destination. Show groups of metric cards with plain value, unavailable state, detail and expandable measurement notes. Show report generation time, business date and timezone. Handle loading, error/retry and empty states. Make the page responsive and usable in both themes. Add Reports to the favorite and landing destination allowlist for personal profile settings.

No schema, migration, provider, notification, key or host change is needed.

## 5. Chunks 2–5

### 5.1 Chunk 2 · Discovery and search (implemented on source · `0.8.0-dev.8`)

- `POST /api/search` keeps exact reference, serial, normalized MAC, QR and fuzzy name search and adds optional `state` (`active`, `archived`, `restricted` for Do Not Engage) and `customer` UUID filters. A merge-source customer UUID resolves to the surviving customer. The default still returns archived and restricted records with plain state labels. An empty query is allowed when a category, state or customer filter is set; an empty query without filters returns `[]`.
- Providers were reviewed across eligible linked records. Projects now also match linked service location name, address, city and postal code. Files and forms match metadata only and filter by active/archived/restricted state and linked customer. Trash, retired QR labels, merged customers, vault data, secrets, note bodies, file bodies and raw QR destinations stay excluded. Every provider applies visibility before ranking, counting or returning any hit.
- A shared `resolve(category, id)` returns the current visible projection for one stored library item. It follows the customer merge chain to the surviving customer and excludes merged identities, trash, retired QR labels and other hidden targets.
- `GET /api/search/library` and `POST /api/search/library` require business access and session CSRF and store personal saved searches, recent items and bookmarks in the additive `Account.search` JSON column (`core.0013_account_search`). Limits are 20 saved searches, 12 recent items and 50 bookmarks per account. Actions are `save`, `delete`, `bookmark`, `unbookmark`, `recent`, `clear_recent`; unknown fields, malformed filters, bad IDs, duplicates and limit overflows return explicit 400/404/409 responses. Personal library changes are not shared business data and write no business audit events. The existing 8 KiB POST limit covers both search endpoints.
- Stored items are re-resolved on every read. A stale bookmark for a deleted or no longer visible record returns `available: false`, an empty URL and a plain reason; merged customer bookmarks resolve to the surviving customer. Recent items that no longer resolve are dropped, and recent items are capped at 12. Archived records stay visible with clear state labels.
- The `/search` screen and **Search** navigation destination are implemented: debounced server search, Record type/state/customer filters through the shared relationship picker, Save search dialog, saved-search apply/delete, recent items with clear, bookmarks with stale removal, per-result bookmark toggle, loading/error/retry and empty states, and responsive layout. The command palette records opened results as recent and offers an "Open full search…" link in its empty state only. Search text and filters live in screen state; queries never go in the URL or browser storage. Keyboard and touch access uses the shared focus, 44 px target and palette controls.
- Provisional implementation choices, not owner-confirmed policy: the 20/12/50 limits, per-account JSON storage without business audit events, and filter defaults are recorded in [decisions](DECISIONS.md#stage-83-discovery-implementation-choices--2026-12-25). Owner confirmation remains open. Browser viewport checks do not replace physical touch-device checks.
- Focused tests: `backend/foundation/test_search_library.py` covers filters and provider fields, merge and file/form visibility, saved searches/recent items/bookmarks and limits, stale/archived/merged library items, and access, search, suggestion and library permission failures before results. `frontend/tests/search.spec.ts` covers the real flow at 320/390/768/1024/1440 px and the error/retry path.

### 5.2 Chunk 3 · Contextual printing and historical views (implemented on source · `0.8.0-dev.9`)

- Add read-only `GET /api/reports/history` with `BusinessAccess` for both operating roles. Optional `from` and `to` dates use strict `YYYY-MM-DD`; defaults are the 30 days ending on the current business date. Ranges must be in order and cover at most 366 inclusive days in the active business timezone. Bad dates, reversed ranges and longer ranges return 400 JSON detail. Responses report `from`, `to`, `days`, `maxDays`, `generatedAt`, `businessDate`, `timezone` and `timezoneLabel`.
- Responses contain eight ordered sections: `customers`, `pipeline`, `projects`, `service`, `warranties`, `obligations`, `financial` and `integrations`. Each section states source, date basis, exclusions, a plain note, status/unavailable reason, metric cards with the same metadata shape as the current report, recorded events with a total count and a 12-event display limit, and provider rows where applicable. Links point only to internal records.
- Internal historical views state their sources honestly. They count records created in range by timestamp and recorded safe business events from the foundation ledger; obligations also use task creation, completion and escalation timestamps; warranties count end dates in range. They state that they do not reconstruct point-in-time snapshots where no history is saved. Archived, merged and Do Not Engage exclusions follow the current report rules; customer counts exclude merged identifiers and keep archived and restricted records visible.
- Financial history uses saved provider observations only; it never calls a provider. For each currently valid active Inkvoice invoice or DocuSeal agreement link created before the range end, it reads the latest saved observation on or before the range end. It applies the same draft/voided, partial-payment, reversal, purpose and scope exclusions as the current report and writes no new provider data. Missing or unreadable provider observations show unavailable, never zero. Project and order records are never added.
- Integration history shows current provider status separately from historical counts: saved mail items for Gmail or saved provider change/document-type records for Inkvoice and DocuSeal in range, plus the latest saved observation on or before range end per configured readable provider. Past configuration state is not reconstructed. No raw provider payloads, keys, titles, IDs or secrets are returned.
- The `/reports` screen adds a From/To date form with local order validation, Apply range, separate history loading/error/retry, section cards with metrics, notes, exclusions, provider rows and event links, and a Print button using the browser print layout. Print CSS hides navigation, controls and range inputs; cards avoid page breaks; a print-only measurement block includes source, unit, date basis, timezone, exclusions and freshness for each metric so printed pages carry their definitions without opening screen disclosures. The Development Center card and `VERSION` are `0.8.0-dev.9`.
- Focused tests: `core/test_reports.py` adds history access and range validation, internal domain range counts and event filtering, provider as-of-end snapshots with later observations excluded, permission exclusion after archival, unreadable provider unavailable states, integration observation counts and no secret leakage. `frontend/tests/reports.spec.ts` adds range validation, query parameters, event/provider rendering, print-media hide/show checks and responsive 320/390/768/1440 checks. Browser print-media checks do not replace physical print or PDF output verification; page-break and PDF checks remain for chunks 4–5 and Stage 10.

### 5.3 Chunk 4 · Exports (implemented on source · `0.8.0-dev.10`)

- Add read-only `GET /api/exports/preview` and CSRF-protected `POST /api/exports/download`, both with `BusinessAccess` for both operating roles. Preview and download re-check access before data. Download requests are limited to 8 KiB. Scopes are `internal`, `handover` and `recovery`; recovery is catalogued as unavailable and is never generated or downloaded through reporting exports.
- Internal reporting exports accept preview option `fileFormat` (`pdf`, `csv`, `json` or `zip`; named `fileFormat` in query parameters to avoid DRF format suffix negotiation) and optional `includeHistory` with the same bounded business-date range as reporting history (default 30 days, maximum 366). PDF is branded with the current business display name and accent and uses searchable Helvetica text, page numbers, internal-use headers/footers and keep-together metric blocks. It is not a customer-facing service or installation report. CSV output is a ZIP with `Report/metrics.csv`, `Report/events.csv`, `Report/providers.csv` and a manifest; all cells protect formula prefixes (`=`, `+`, `-`, `@`, leading whitespace and tab/CR) with an apostrophe. JSON is machine-readable internal reporting data. Full ZIP adds the PDF, JSON, README notice and SHA-256 manifest. All formats contain only safe report projections and no vault data, credentials, integration setup, raw mail, note bodies, provider payloads or customer files.
- Customer handover exports use the separate `handover` scope with ZIP only and a required active customer. They include current revisions of active non-folder Files linked directly to that customer, excluding profile portraits, archived or recycled files, prior revisions, unlinked files, file notes, audit history, internal metrics and provider data. Packages contain `README.txt`, `Handover/NNN-name` entries and `manifest.json` with customer reference, filename, revision, size and SHA-256. Packages are limited to 500 files and 128 MiB. Preview lists files, counts, missing files and warnings; missing or corrupt file blobs fail closed before download (503 or 409) and write no success audit.
- Previews return the scope catalog, includes/excludes, counts, filename, date range and warnings without writing audit events. Successful downloads append one metadata-only foundation Audit event (`source: foundation.export`, `internal_report.exported` or `customer_handover.exported`) with actor, optional customer FK, scope, format, date range, counts and size only; no customer names, file names, labels, secrets or Business event are added. `foundation/ledger.py` adds the append-only helper. No schema or migration is added.
- The `/reports` screen adds a Reporting exports panel with scope, internal format, include-history option, customer relationship picker for handover, Preview export, loading/error/retry, scope preview (includes, excludes, counts, file rows, warnings), Download export with CSRF and download error/retry, and disabled download when unavailable. Recovery backup stays visibly separate. Print CSS hides the exports panel. The Development Center card and `VERSION` are `0.8.0-dev.10`.
- Provisional implementation choices are recorded in [decisions](DECISIONS.md#stage-83-export-implementation-choices--2026-12-25): CSV files in a ZIP stand in for binary XLSX, the handover scope is active directly linked Files only and not a full customer export, previews are not audited, and exports are not encrypted. Owner acceptance of reporting metrics and export layouts remains open.
- Focused tests: `backend/core/test_exports.py` covers access and roles, scope and option validation, recovery separation, formula protection, PDF text extraction, page breaks and long names, JSON/CSV/ZIP round trips and manifests, provider secret exclusion, handover exclusions and manifest hashes, missing-file fail-closed behavior, empty customer handling, metadata-only audit events, audit chain verification and no new Business events. `frontend/tests/exports.spec.ts` covers internal preview/download, handover customer picker and manifest preview, recovery separation, preview/download error retry, print hiding and 320/390/768/1440 px layouts with a 390 px download flow. Physical printing, physical mobile sharing and full closeout regression remain chunk 5/Stage 10.

- **Chunk 5 · Hardening and closeout.** Full regression, browser and accessibility checks, documentation, closeout and publish. Installation remains separately authorized.

## 6. Requirement checklist

Status values: **Planned** means specified in this plan and not implemented. Do not mark implemented until source checks run; do not claim installed or physical verification.

| ID | Roadmap requirement | Planned implementation | Status |
|---|---|---|---|
| 8.3-01 | Extend PostgreSQL search across eligible linked records. | Added project service-location fields, per-provider state/customer filters and per-hit resolution; files/forms stay metadata-only. Focused tests cover eligible providers. | Implemented on source · chunk 2 |
| 8.3-02 | Exact references, fuzzy names and filters. | Exact references, serials, normalized MACs and QR plus fuzzy names, with category, state and customer filters; empty query allowed with a filter. | Implemented on source · chunk 2 |
| 8.3-03 | Saved searches, recent items, bookmarks, keyboard and touch access. | Personal saved searches, recent items and bookmarks through `/api/search/library` and `Account.search`; full `/search` screen and command-palette recent items. Keyboard/touch controls shared; physical touch checks remain Stage 10. | Implemented on source · chunk 2 |
| 8.3-04 | Check permissions before results, counts, suggestions and previews. | Business access and CSRF checked before search, library reads/writes, suggestions and resolution; tests cover revoked access and foreign IDs. | Implemented on source · chunk 2 |
| 8.3-05 | Search file metadata only. | File and form providers match metadata fields only, exclude trash and secrets, and filter by linked customer and archive/restricted state; focused tests. | Implemented on source · chunk 2 |
| 8.3-06 | Test merges, archival, revoked access and stale bookmarks. | Focused backend tests cover customer merges, archived state, revoked access and stale bookmarks; browser tests cover stale bookmark display and removal. | Implemented on source · chunk 2 |
| 8.3-07 | Reporting center with contextual printing and historical views. | Current reporting center chunk 1; date-range historical views and internal print layout chunk 3. | Implemented on source · chunks 1, 3 |
| 8.3-08 | Define each metric's source, unit, date basis, timezone, exclusions, denominator and freshness. | `GET /api/reports` metadata for all initial metrics and `/reports` cards. | Implemented on source · chunk 1 |
| 8.3-09 | Show unavailable data distinctly from zero. | Unavailable status, null value, plain label and reason; tests for missing and unreadable providers. | Implemented on source · chunk 1 |
| 8.3-10 | Reconcile exact USD totals against eligible Inkvoice fixtures including partial payments and reversals. | Exact cents arithmetic over linked invoice snapshots; focused fixture tests. | Implemented on source · chunk 1 |
| 8.3-11 | Prevent double counting across linked projects and orders. | Sum only linked invoice snapshots once; never add project or order records; explicit exclusions note and test that quotes are ignored. | Implemented on source · chunk 1 |
| 8.3-12 | Label provider freshness and integration health. | Last successful check per linked record and per-provider sync status/open exceptions. | Implemented on source · chunk 1 |
| 8.3-13 | Produce branded searchable PDFs. | Internal searchable report PDFs only; branded header, page numbers, text-extraction/page-break/long-name tests; no customer-facing service or installation reports. | Implemented on source · chunk 4 |
| 8.3-14 | Produce usable spreadsheets and machine-readable exports. | CSV spreadsheet files in ZIP with formula-injection protection and machine-readable JSON; binary XLSX is not produced (provisional). | Implemented on source · chunk 4 |
| 8.3-15 | Produce organized ZIP packages with manifests. | Internal package and handover archive with SHA-256 manifests, README notice, preview and missing-file fail-closed handling. | Implemented on source · chunk 4 |
| 8.3-16 | Keep customer handover, internal export and recovery backup separate. | Distinct internal, handover and recovery scopes and previews; recovery exports disabled with separate-process notice; handover excludes notes, prior revisions, archived/trash, portraits, finance and provider data. | Implemented on source · chunk 4 |
| 8.3-17 | Preview scope, enforce permissions again at download and audit exports. | Scope preview endpoint; BusinessAccess on preview and download; successful downloads append metadata-only Audit events without Business events. | Implemented on source · chunk 4 |
| 8.3-18 | Exclude secrets from exports, search and caches. | Export projections and handover files exclude secrets, setup data, notes and provider payloads; configured-provider secret leakage tests added in chunk 4; cache coverage remains chunk 5. | In progress · chunk 4 |
| 8.3-19 | Test page breaks, long names, mobile sharing, formula injection, missing files and round-trip relationships. | Chunk 4 adds PDF page-break/text-extraction, long-name, CSV formula, missing-file, manifest round-trip and mobile-width/download checks; physical mobile sharing and final closeout regression remain chunk 5. | In progress · chunk 4 |

## 7. Definition of done

- Every checklist row is implemented and covered by recorded checks, or has an explicit unresolved decision with no false claim.
- Existing data, provider links, keys, workflow revisions, settings revisions, audit entries, notifications, Stage 7/7.5/8.1/8.2 evidence and the untracked owner directive are unchanged by tests.
- No report, export, log, audit row, search result or cache contains secrets, vault data, raw mail, note bodies, provider evidence or browser keys.
- Metrics match the owner-confirmed catalog and show unavailable distinctly from zero.
- Focused backend tests cover metric scopes, exclusions, exact USD net of partial payments and reversals, quotes ignored, archive/restriction handling, unavailable/corrupt provider data, provider availability, executed agreement counting and role access.
- Frontend build passes. Browser and accessibility checks run for the final Stage 8.3 increment before closeout.
- Handoff records exact commands and results, the installed and verified state on the VM, and carryovers. Installation, key changes, provider calls and production activation remain separately authorized.
