# Stage 8.3 · Discovery, reporting and portability — technical plan

**Status:** Chunk 1 implemented and source-verified · 2026-12-25 · `0.8.0-dev.7`. Chunk 1 adds the read-only reporting center and the owner-confirmed initial BI metric catalog (O08, 2026-12-25). Chunks 2–5 remain planned. See the [development handoff](DEVELOPMENT.md#current-development-handoff) for checks and carryovers.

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
| Historical reporting views and contextual printing | Planned in chunks 3–4. | Stage 8.3 | Do not claim them in chunk 1. |
| Full search screen, saved searches, recent items and bookmarks | Planned in chunk 2. | Stage 8.3 | Do not claim them in chunk 1. |

## 3. Current behavior and gaps

| Requirement area | Current code | Gap |
|---|---|---|
| Initial metric catalog | `foundation/overview.py` shows dashboard totals; provider data is shown per opportunity or project. | No single reporting projection with confirmed metric definitions, availability, date basis and freshness. |
| Provider financial totals | Provider links store sealed latest observations in `InboxItem` snapshots (`core/provider_sync.py`). | No business-wide exact USD totals from linked Inkvoice invoices net of partial payments and reversals. |
| Executed agreements | DocuSeal submission links store state and signer detail. | No executed agreement count with explicit purpose and availability rules. |
| Integration health | `core/integrations.py` and `core/provider_sync.py` expose per-integration diagnostics. | No business-safe integration health summary with last successful sync and open exceptions. |
| Search discovery | `/api/search` provides grouped PostgreSQL search with paging. | No saved searches, recent items, bookmarks, filters or full search screen. |
| Contextual printing and historical views | Basic internal print stylesheet only. | No reporting historical views, contextual print layouts or branded searchable PDFs. |
| Exports | Business settings portable export and file packaging exist. | No reporting exports, spreadsheet export with formula-injection protection or manifest ZIP packages. |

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

## 5. Planned chunks 2–5

- **Chunk 2 · Discovery and search.** Saved searches, recent items, bookmarks, filters, full search screen and any eligible linked-record search gaps. File metadata only; permission checks before results and counts; stale bookmark handling.
- **Chunk 3 · Contextual printing and historical views.** Reporting date ranges and historical views for customers, pipeline, projects, service, warranties, obligations, financial records and integration health; internal print layouts.
- **Chunk 4 · Exports.** Branded searchable PDFs (no customer-facing service/installation reports), spreadsheet export with formula-injection protection, machine-readable exports and manifest ZIP packages. Scope preview, permission checks at download, export audit and secret exclusion.
- **Chunk 5 · Hardening and closeout.** Full regression, browser and accessibility checks, documentation, closeout and publish. Installation remains separately authorized.

## 6. Requirement checklist

Status values: **Planned** means specified in this plan and not implemented. Do not mark implemented until source checks run; do not claim installed or physical verification.

| ID | Roadmap requirement | Planned implementation | Status |
|---|---|---|---|
| 8.3-01 | Extend PostgreSQL search across eligible linked records. | Review providers and add missing eligible records in chunk 2. | Planned |
| 8.3-02 | Exact references, fuzzy names and filters. | Existing exact/fuzzy search plus filters in chunk 2. | Planned |
| 8.3-03 | Saved searches, recent items, bookmarks, keyboard and touch access. | Personal saved-search and recent-item APIs plus full search screen in chunk 2. | Planned |
| 8.3-04 | Check permissions before results, counts, suggestions and previews. | Shared access checks and restricted source handling in chunks 1–2. | Planned |
| 8.3-05 | Search file metadata only. | Keep file provider metadata-only and test secrets exclusion. | Planned |
| 8.3-06 | Test merges, archival, revoked access and stale bookmarks. | Focused backend and browser tests in chunks 2 and 5. | Planned |
| 8.3-07 | Reporting center with contextual printing and historical views. | Reporting center chunk 1; historical views and printing chunk 3. | In progress · chunk 1 source |
| 8.3-08 | Define each metric's source, unit, date basis, timezone, exclusions, denominator and freshness. | `GET /api/reports` metadata for all initial metrics and `/reports` cards. | Implemented on source · chunk 1 |
| 8.3-09 | Show unavailable data distinctly from zero. | Unavailable status, null value, plain label and reason; tests for missing and unreadable providers. | Implemented on source · chunk 1 |
| 8.3-10 | Reconcile exact USD totals against eligible Inkvoice fixtures including partial payments and reversals. | Exact cents arithmetic over linked invoice snapshots; focused fixture tests. | Implemented on source · chunk 1 |
| 8.3-11 | Prevent double counting across linked projects and orders. | Sum only linked invoice snapshots once; never add project or order records; explicit exclusions note and test that quotes are ignored. | Implemented on source · chunk 1 |
| 8.3-12 | Label provider freshness and integration health. | Last successful check per linked record and per-provider sync status/open exceptions. | Implemented on source · chunk 1 |
| 8.3-13 | Produce branded searchable PDFs. | Internal searchable report PDFs only; no customer-facing service/installation reports. | Planned · chunk 4 |
| 8.3-14 | Produce usable spreadsheets and machine-readable exports. | Safe CSV/XLSX-style exports with formula-injection protection. | Planned · chunk 4 |
| 8.3-15 | Produce organized ZIP packages with manifests. | Package builder with manifest, preview and missing-file handling. | Planned · chunk 4 |
| 8.3-16 | Keep customer handover, internal export and recovery backup separate. | Distinct scope previews, permissions and audit. | Planned · chunk 4 |
| 8.3-17 | Preview scope, enforce permissions again at download and audit exports. | Download-time checks and metadata-only audit events. | Planned · chunk 4 |
| 8.3-18 | Exclude secrets from exports, search and caches. | Secret exclusion tests and provider-safe projections. | Planned · chunks 4–5 |
| 8.3-19 | Test page breaks, long names, mobile sharing, formula injection, missing files and round-trip relationships. | Focused backend and browser tests in chunks 3–5. | Planned |

## 7. Definition of done

- Every checklist row is implemented and covered by recorded checks, or has an explicit unresolved decision with no false claim.
- Existing data, provider links, keys, workflow revisions, settings revisions, audit entries, notifications, Stage 7/7.5/8.1/8.2 evidence and the untracked owner directive are unchanged by tests.
- No report, export, log, audit row, search result or cache contains secrets, vault data, raw mail, note bodies, provider evidence or browser keys.
- Metrics match the owner-confirmed catalog and show unavailable distinctly from zero.
- Focused backend tests cover metric scopes, exclusions, exact USD net of partial payments and reversals, quotes ignored, archive/restriction handling, unavailable/corrupt provider data, provider availability, executed agreement counting and role access.
- Frontend build passes. Browser and accessibility checks run for the final Stage 8.3 increment before closeout.
- Handoff records exact commands and results, the installed and verified state on the VM, and carryovers. Installation, key changes, provider calls and production activation remain separately authorized.
