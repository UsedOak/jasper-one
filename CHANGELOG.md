# Changelog

## 1.5.3 · Correspondence

- Automatically retry temporary Inkvoice discovery and linked document failures. Admin shows the next discovery retry time.
- Power Users can manage all business modules, including Reports, expenses, receipts, Business settings, Vault and equipment archives. Admin and system controls remain restricted.
- Read message text in the conversation view without loading remote content.
- Open Correspondence directly under Client work. Existing Service inbox bookmarks still work.
- Create a New Inquiry for a selected customer from an unmatched or linked message. The message retains a link to the opportunity.
- Match new incoming conversations from unique active contacts, including billing contacts. Review ambiguous senders manually.
- Receive in-app mail notices and optionally enable Correspondence in push settings.

## 1.5.2 · Automated Website Previews

- Capture eligible live homepages in a sandboxed desktop browser and refresh every 30 days.
- Enlarge or refresh a preview from Websites, see its capture time and prefer an uploaded screenshot in details.
- Share one local WebP across customer, project and website views. Keep the last success on failure and invalidate it on a domain change.

## 1.5.1 · Customer Intelligence

- Follow linked activity across the customer workspace, with local date groups and returnable filters.
- Pin guidance separately from notes, see revision history and distinguish named people from current responsibilities.
- Carry customer context into seven common Search actions. Find Forms and Add Equipment by typing.

## 1.5.0 · Customer Intelligence

- Reach the primary contact, view commitments and browse projects, equipment, service history and websites from a customer.
- Assign multiple responsibilities, record outside providers and connect people and files to one or more locations.
- Record website maintenance independently of hosting. Review current, expired and unverified sites together.
- Inspect linked invoice and quote evidence, cost allocations, labor and mileage as Administrator. Unsupported measures show their evidence gaps.

## 1.4.0 · Visual Identity & Interaction

- Resume a recent project in Work. See saved counts and the next item. Update the checklist in place. Confirmation follows persistence and leaves project, workflow and billing status unchanged.
- Recognize modules by labeled tiles in navigation, Overview and search. Use the floating compact dock, desktop launcher and keyboard command highlight.
- See drop readiness, storage verification and saved transfer counts. Enlarge photos, zoom, swipe and compare with arrow keys.
- Compare current pipeline counts in Reports with an equivalent table.
- Preview and save personal theme, accent and motion. Device motion limits take priority.
- Keep action labels visible during requests. Clear stale project receipts and preserve field photo previews when adding images.

## 1.3.0 · Interface & Experience

- Open Work and Inbox directly on compact screens. Return to the current search and use keyboard section navigation.
- Reorder dashboard sections and workflow outcomes by grip or buttons. Review unsaved layout changes and undo a move.
- See confirmed checklist progress and the next item. Distinguish transfer verification from storage, review abandoned timers in context and copy customer contact details.
- Improve field contrast, press and focus states, reduced motion, business branding and compact sheets.

## 1.2.4 · Installed branding, notification checks and renewal corrections

- Show due follow-ups for waiting renewals and keep reminders through holds.
- Review similar drafts without bypassing a reserved source. Validate project allocations against covered websites and flag historic differences for Administrator review.
- Render current business artwork for Home Screen installation, browser tabs and supported push surfaces.
- Verify the current device, preview account-wide alert choices and confirm one-device or all-device tests. Inspect worker, queue and provider outcomes separately from banner display.
- Keep the existing HTTPS address and keys. Reopen installed apps and follow the device checklist in the user guide. No automatic push opt-in or test. Cash reporting limitations remain unchanged.

## 1.2.3 · Renewals, expense matching and report detail

- Keep follow-ups separate from contract dates and retain urgent work across reminder changes. Page large renewal queues.
- Show the last foreground HTTPS response, observation time and controlled retry on eligible Live websites.
- Reserve drafts, discard with a reason, link a posted cost across a recurring review and a renewal, or replace a reversed charge. Review exact shares and confirm unallocated amounts.
- Inspect contributors, credit limits and separate work, trip and forecast pages. Recheck report evidence before export. Unsupported cash results remain unavailable.

## 1.2.2 · Customer service orders and website details

Open Service on a customer to review all their orders. Website details now link the customer heading, label the primary domain and align the service form. Live sites show a quick HTTPS result on opening. Expense forms show outlined fields and visible customer and website links. Search for a website by name or domain and use Add share to allocate costs.

## 1.2.1 · Website navigation

Websites now sits beside Equipment in the sidebar and on customer records. Register a website from a customer’s Websites tab to preselect that customer. Projects retain links to the websites they work on. Existing bookmarks and renewal links still open. Websites is available in favorites and as a start page.

## 1.2.0 · Expenses and profitability

Use Reports → Profitability to review monthly operating costs, expense categories, shared allocations and upcoming commitments. Administrators can post payments, record credits, correct entries, attach private receipt revisions and link confirmed website renewals. Project summaries show lifetime costs. Team members can track their own time and mileage.

Inkvoice’s saved applications have no verified cash dates or gross breakdown. Review them separately in Evidence. Dated collections, contribution, margin, effective hourly earnings and operating results remain unavailable where unsupported. Existing Reporting Center observation metrics retain their original basis.

Upgrades apply three finance migrations. Use the same package for interrupted installation and preserve the database, object store and keys together.

## 1.1.0 · Website and domain management

Projects → Websites now supports independent registration, reusable sites, domain history and service reviews. Check who pays, who renews and how provider deadlines compare with promised customer coverage. Shared services use one provider decision. Customer commitments remain separate. Administrators can review expected costs and evidence privately.

Review imported coverage before relying on reminders. Domain conflicts need manual resolution. Use the same installation profile and address. See the installation guide for upgrade and recovery steps.

## 1.0.3 · Provider addresses

Fresh installations and Admin → Network access accept separate optional Inkvoice and DocuSeal hostnames. Each integration stays locked until an Administrator approves its destination. Incoming Jasper One domains and Gmail consent remain independent.

Upgrade with the same profile and address. Migration 0019 adds provider settings to the network history. Saved credentials remain encrypted and paused until the original hostname is approved. Reapproval can resume previously enabled work. Clear the old profile before changing hosts. Back up the database and configuration before installing, and use the same verified package for retries.

## 1.0.2 · Custom domains

Fresh installations accept an optional hostname. Administrators can add and remove exact custom domains in Admin → Network access before or after activation. Local health checks run before changes commit. LAN access and existing server-managed hosts are preserved. DNS, HTTPS and tunnel configuration remain operator-managed. Gmail consent now uses the initiating approved HTTPS origin. Register the exact redirect URI shown in Integrations and restart any unfinished consent flow after upgrading.

Use the matching installer profile and address for upgrades. Core migration 0018 adds an append-only domain history. Keep a consistent backup and retry an interrupted install with the same build. Use the LAN address to correct routing mistakes.

## 1.0.1 · Consistent workspace width

Search, profile and theme controls stay aligned when switching modules. All modules share a centered workspace up to 1,800 pixels wide. The layout reserves room for a scrollbar when moving between short and long pages. Focused forms retain their own width limits.

For a fresh installation or an upgrade from 1.0.0, use the 1.0.1 installer archive and its matching checksum. Keep the existing installation profile and address on upgrades. No database migrations were added.

## 1.0.0 · Private stable release

One package supports production setup and development on separate Ubuntu hosts. Production starts empty. Admin offers one-time activation, a permanent eligibility cutoff and an audited choice to proceed without an independent backup. The current business logo supplies the browser icon. Includes operator and maintainer guides, qualification checks and a prebuilt web client.

Install the matching profile only. Preserve keys, database, objects and activation evidence on upgrades. Retry an interrupted upgrade with the same package. Never import development data into production. No new migration since RC.3. Live provider contracts, privileged clean-host installation and independent restoration remain unverified. See the qualification record for scope and checks.

## 1.0.0-rc.3 · Administrator activation · 2026-12-27

Production setup opens with a visible Activate Jasper One action on Admin. Confirmation records one protected UTC cutoff and unlocks local business operations. The action disappears permanently after success. Independent transfer required. Provider setup stays separate. No deployment or activation of the owner's installation. Apply core migration 0017 through the same-profile installer. Preserve activation history and retry the same pin if interrupted.

## 1.0.0-rc.2 · Private installer profiles · 2026-12-27

One package supports development and production setup on separate Ubuntu hosts. The production profile uses prebuilt browser assets, filters backend tests, disables provider and business jobs and restricts routes to setup. No production activation. Browser tabs use a transparent, proportional rendition of the current business logo. New private project overview, screenshots and installation, operator and maintainer guides. See [qualification evidence](docs/STAGE-10.md). Preserve keys, address and profile. Retry the same verified pin on interruption.

## 1.0.0-rc.1 · Qualification candidate · 2026-12-27

Development environment only. Candidate review covers fictional workflows, recovery controls and operating guidance. Production activation remains disabled.

## 0.10.0-dev.4 · Installation qualification · 2026-12-27

Health checks and application traffic require matching activation version and source identity. Extended clean database, upgrade and reinstall coverage.

## 0.10.0-dev.3 · Reliability and volume · 2026-12-27

Overview now uses one set of open tasks and one evaluation time for alerts and the action center. Added repeatable synthetic volume checks.

## 0.10.0-dev.2 · Fictional business day · 2026-12-27

Exercise duplicate inquiry handling, evidence checks, project delivery, service follow-up and archival against isolated records.

## 0.10.0-dev.1 · Qualification baseline · 2026-12-27

Release comparisons check activation identity, worker freshness and prerelease order. Qualification uses fictional records and isolated services.

## 0.9.0-dev.8 · Adaptive workspaces · 2026-12-27

Center each workspace beside navigation and size it to its task. Compact required alerts, pair Search with its library, group workflow controls, and keep project photos while reducing placeholder art. No schema or permission changes.

## 0.9.0-dev.7 · Backup destinations and installer readiness · 2026-12-27

Prepare mounted or SFTP storage, verify repository identity and explicitly enable daily encrypted backups. Destination snapshots and deletion protection remain optional. Print the verified HTTPS address after startup.

## 0.9.0-dev.6 · Admin navigation and integration health · 2026-12-27

Align Admin links and show dated connection health from existing local evidence. No change to provider schedules or backup destinations.

## 0.9.0-dev.5 · Storage verification hotfix · 2026-12-27

Verify the private branding directory and every archived logo hash. Permit a pinned forward repair of the interrupted dev.4 migrated checkpoint. Keep writes paused until verification passes.

## 0.9.0-dev.4 · Development Center and release verification · 2026-12-27

Keep published, installed and running evidence separate. Install only a pinned source with the owner-run installer and preserve interruption checkpoints.

## 0.9.0-dev.3 · Backup and recovery · 2026-12-27

Use the workflow timer for daily requests. An independently configured repository is required. Keep restore isolated, with no automatic live changes.

## 0.9.0-dev.2 · Guided maintenance · 2026-12-27

Only a bounded PostgreSQL retest is authorized. Review dependencies against offline owner-approved evidence. No install, restart or data reset is exposed.

## 0.9.0-dev.1 · System details and global audit · 2026-12-27

Read cached local evidence, queue bounded checks and inspect the private ledger. No provider actions or automatic cleanup.

## 0.8.0-dev.17 · Stage 8 closeout · 2026-12-27

- The Administrator retains credential access. Existing and new Power Users start without it. Grant or remove access per person under Admin. Changes end that person's sessions and revoke push registrations.
- Credential reminders, navigation, saved destinations, direct actions and customer merges involving credential transfers respect the same entitlement. The separate equipment configuration archive is unchanged.
- Additive migration `core.0014_account_vault_access` and runtime grants. No new dependencies or key changes. See [verification and recovery](docs/STAGE-8-FINAL.md).

## 0.8.0-dev.16 · Stage 8 owner revision · 2026-12-26

- Administrator audit reasons now default on the server. Power User justification and workflow controls remain. Business Settings and all Reporting Center views and exports require the protected Administrator.
- Group required alerts with individual, selected and all-current overrides. Recheck each condition and report partial results. Keep session failures separate from recoverable Overview errors.
- Improve phone Service controls, start Search blank, use on-demand report tabs and inline export choices, and enter reminders in elapsed units or at deadline.
- Use a fixed 30-minute vault unlock, shared logo and installed login version. Retire workflow testing and enrollment controls while retaining rule simulation and operational warnings.

## 0.8.0-dev.15 · Stage 8 remediation · 2026-12-26

- Customer merges now check the reviewed credential versions, reseal moved entries and record their new versions in the merge transaction. Vault lists have continuation controls.
- Existing service and project tasks keep their assigned recipe. Earlier ineligible tasks no longer consume the escalation allowance. Notifications traverse later deadlines, expiry dates and reconciliation rows. Open critical notices take priority even after reading.
- Reports flag incomplete invoice totals and show the oldest contributing verification. Business settings refresh the active timezone. Provider details use business time. Handover downloads require the manifest revision from preview.
- Overview groups daily work before shortcuts without repeating matching alert rows. Mobile customers have More sections and Manage customer. Selected opportunities use the available width. Project headers, service filters, report navigation, notification details and release history are more compact. Select an action's schedule to edit its timing.
- Active work aggregates completed history in PostgreSQL. Recovery checks now verify credential readability. No schema change. See [verification and recovery](docs/STAGE-8-REMEDIATION.md).

## 0.8.0-dev.14 · Stage 8.4 chunk 3: credential expiry reminders and closeout · 2026-12-25

- Completed Stage 8.4 on source. Added `vault_expiry` notification kind and `credential` source type with migration `notifications.0004_remove_notification_notification_kind_and_more`, label `Credential expiry`, `/vault` target path and mapping to the existing personal `reminders` category. The shared notification pass emits at most one 30-day and one expired notice per active credential expiry for active operating accounts, Standard priority, dedupe keys per entry/expiry, subjects containing only the customer name and expiry date. Archiving, expiry edits and customer restriction resolve open notices as `source_closed`, `deadline_changed` and `restricted`; state resolution returns safe timing and a `/vault` action. Added backend tests for reminders, dedupe, safe subjects, notification list and log exclusion, archive, expiry change, expired notices, restriction and audit verification.
- Extended `scripts/verify-access.sh` for credential runtime create, masked list, reveal, edit, archive, restore and lock with a synthetic runtime customer. Extended `scripts/browser.sh` immutable-history checks with `credentials_event` and `credentials_entry` column grants. Fixed `configuration.test_numbering.NumberingBackfill` to exclude the new `credentials` app from its pinned historical fixture. Added `Credential expiry` to the notification kind filter.
- Checks: focused `PGPORT=55999` `credentials notifications` passed 48 tests (`OK`, 17.507 s); `PGPORT=56014` numbering and push resolution tests passed 6 tests (`OK`, 3.391 s); `makemigrations --check --dry-run` reported `No changes detected`; `ruff check` and `ruff format --check` passed on `backend/credentials` and the new migration; `npm --prefix frontend run build` passed (existing bundle-size warning only); full backend `PGPORT=56015 pg_virtualenv -v 18 bash scripts/test.sh` passed 316 tests (`OK`, 249.095 s); full Chromium `PGPORT=56011 pg_virtualenv -v 18 bash scripts/browser.sh` passed 86 tests with 6 existing skips (5.9 m) and verified 586 audit entries; runtime `PGPORT=56000 pg_virtualenv -v 18 bash scripts/verify-access.sh "$PWD" "$PWD/.venv/bin/python"` passed including credential grants; upgrade `PGPORT=56016 pg_virtualenv -v 18 bash scripts/test-service-upgrade.sh` passed; `python3 logs/stage7/scan.py`, `git diff --check` and script syntax checks passed.
- Stage 8.4 is complete on source in `0.8.0-dev.14` and ready for Codex audit and owner-run installation. The VM remains on installed `0.8.0-dev.11` from `fb5e8ed`. No installation, migration, key change, provider call, real push or host change was made. Provisional policy choices await owner confirmation.

## 0.8.0-dev.13 · Stage 8.4 chunk 2: credential vault screen · 2026-12-25

- Added `/vault`, the **Vault** navigation entry, favorite and start-page destination. Locked state confirms the current password against the 180-second server grant; unlocked state shows a countdown, explicit lock and automatic lock that clears every value. Shows masked credential cards with customer, site, project and equipment links, category, expiry label and field rows; controlled Reveal and Copy actions (inline reveal hides after 30 seconds), masked billing rows without Reveal, create/edit forms with flexible fields, shared customer picker and customer-scoped site/project/equipment selectors, archive/restore, show-archived toggle, and loading, empty, error and retry states. Values stay in component memory and clear on save, cancel, lock and unmount; print media hides the vault.
- Added `frontend/src/Credentials.tsx`, `frontend/src/credentials.css`, route/navigation/destination wiring, customer picker metadata in the credential response, and `frontend/tests/credentials.spec.ts` covering unlock, create, mask, reveal, copy, masked billing copy, archive/restore, lock, storage/cache/URL exclusion, responsive widths, themes, 44 px targets, keyboard order and print hiding.
- Runtime browser checks found that edits, archive and restore wrote every entry column, including `created`, and the runtime grant lacked `updated`. Edits, archive and restore now save explicit mutable fields and `scripts/runtime.sql` allows `updated` on `credentials_entry`.
- Checks: focused `PGPORT=55993` `credentials core.test_accounts` passed 10 tests (`OK`, 11.632 s); `npm --prefix frontend run build` passed (tsc and Vite, existing bundle-size warning only); Chromium `PGPORT=55997 pg_virtualenv -v 18 bash scripts/browser.sh credentials.spec.ts` passed 2 tests (8.5 s); `ruff check` and `ruff format --check` passed on `backend/credentials`; `git diff --check` passed.
- Source `0.8.0-dev.13` is published on `main`; the VM remains on installed `0.8.0-dev.11` from `fb5e8ed`. No installation, migration, key change, provider call, notification or host change was made. Stage 8.4 chunk 3 (expiry reminders and closeout) remains.

## 0.8.0-dev.12 · Stage 8.4 chunk 1: backend credential vault · 2026-12-25

- Started the authorized Stage 8.4 credential vault after the owner asked to finish Stage 8 for audit. Added the `credentials` app with `Entry` and append-only `Event` models through additive migration `credentials.0001_initial`. Uses AES-256-GCM through the preserved `/etc/jasper-one/vault.key` with envelope version `v1`, key version `1` and authenticated context over entry UUID, version and key version. Title, category, field labels and values are encrypted; customer, optional customer-owned site, project and equipment links, expiry date, archive state, version and key version are protected plain metadata. Missing or unsupported keys fail closed with 503; wrong keys and tampered ciphertext fail closed with 422 and audited failure rows without values.
- Added `POST /api/credentials` actions `unlock`, `lock`, `list`, `draft`, `reveal`, `create`, `edit`, `archive` and `restore`, plus `GET /api/credentials/options?customer=`. Both operating roles use `BusinessAccess`; anonymous access returns 403. Current-password unlock grants 180 seconds with five failures per ten minutes; explicit lock and password changes clear the grant. Lists are masked; reveal and copy return one field and append metadata-only audit rows; billing references stay masked and reject full card or bank numbers; lifecycle business events carry only version and field count. Wrong-customer links, stale versions, archived edits, restricted-customer creation or restore and oversized bodies are rejected. Customer merges move entries and keep ciphertext valid.
- Added safe ledger projection for `credentials.event`, runtime grants for `credentials_entry` and `credentials_event`, 64 KiB request body limit, password-change grant clearing and `credentials` in `scripts/test.sh`. Credential data is not registered in search and is absent from suggestions, reports and exports. Added `docs/STAGE-8.4.md` and provisional choices in `docs/DECISIONS.md`, and updated architecture, security/recovery, roadmap, business-module, handoff, changelog and Development Center card.
- Checks: focused `PGPORT=55991` `credentials` tests passed 5 tests (`OK`, 0.858 s); `PGPORT=55992` focused `credentials customers core.test_accounts foundation` passed 48 tests (`OK`, 18.951 s); `python backend/manage.py check` passed; `makemigrations --check --dry-run` reported `No changes detected`; `ruff check` and `ruff format --check` passed on `backend/credentials`; `bash -n scripts/test.sh` passed.
- Source `0.8.0-dev.12` is published on `main`; the VM remains on installed `0.8.0-dev.11` from `fb5e8ed`. No installation, migration, key change, provider call, notification or host change was made. Stage 8.4 chunks 2–3 (credential vault screen and expiry reminders/closeout) remain.

## Stage 8.3 installed verification · 2026-12-25

- The owner installed `0.8.0-dev.11` from commit `fb5e8ed9c107a7a651277adc8179bf156dc7bf89` with `bash install.sh --development 192.168.0.140 fb5e8ed9c107a7a651277adc8179bf156dc7bf89` and reported completion. Bounded read-only checks on the VM confirmed installed `VERSION` `0.8.0-dev.11`, all 193 tracked backend files and `VERSION` matching the checkout, `/healthz` returning ready, active and enabled `jasper-one` and `jasper-workflows.timer`, the latest workflow run successful (exit 0 at 18:17:36 UTC), the new Stage 8.3 routes present and denied to anonymous callers, unchanged `push.key`, `vault.key` and `tls.crt`, and preserved `STAGE-7.5-OWNER-DIRECTIVE.md`. The installer's migrate and `verifyledger` steps completed, since the dev.11 service restarted healthy. Installer output, database row and audit counts, `migrate --check` and the `JASPER_BUILD` value were not independently read (need root or database access). Updated `docs/DEVELOPMENT.md`, `docs/STAGE-8.3.md`, `docs/DECISIONS.md`, `docs/ROADMAP.md`, `docs/modules/BUSINESS_MODULES.md` and this changelog. No runtime, schema, migration, dependency, grant, provider, notification, key or host change was made.
- Checks: documentation-only change; `python3 logs/stage7/scan.py` (`Verified local file links 0`) and `git diff --check` passed.

## Stage 8.3 owner confirmations · 2026-12-25

- The owner confirmed all provisional Stage 8.3 discovery, reporting-history and export choices in `docs/DECISIONS.md` on 2026-12-25. Updated `docs/DECISIONS.md`, `docs/STAGE-8.3.md`, `docs/ARCHITECTURE.md`, `docs/ROADMAP.md`, `docs/modules/BUSINESS_MODULES.md`, `docs/DEVELOPMENT.md` and this changelog. This is a documentation-only change; no runtime feature, schema, migration, dependency, grant, provider, notification, key or host change was made. Source remains `0.8.0-dev.11` on `main`. Installation of `0.8.0-dev.11` is authorized for the owner to run; the VM remains on installed `0.8.0-dev.5` from `1c58b62` until that install completes. Physical print and PDF output, physical mobile sharing and touch checks, physical iPhone/iPad/desktop checks, live Gmail/Inkvoice/DocuSeal qualification, real OS push and trusted HTTPS remain Stage 10 carryovers.
- Checks: documentation-only change; `python3 logs/stage7/scan.py` printed `Verified local file links 0` and `git diff --check` passed.

## 0.8.0-dev.11 · Stage 8.3 chunk 5: hardening and closeout · 2026-12-25

- Completed Stage 8.3 source hardening and closeout with no new runtime feature, table, migration or dependency. Hardened early body-limit rejections in `backend/core/middleware.py` so JSON 413 responses keep the standard Content-Security-Policy and `Cache-Control: no-store`; normal API responses remain `no-store` and static shell/icon cache rules are unchanged.
- Added `backend/core/test_stage83_closeout.py` with synthetic vault, provider-secret, customer-note, file-body, revision-note and raw-mail markers. It checks both operating roles for reports, history, export preview, internal JSON and ZIP downloads, search and search library; handover preview/download excludes notes, provider secrets and raw mail while including the authorized linked file; `/reports` and `/search` HTML routes, anonymous denial and early 413 security headers; no marker in any internal ZIP entry. Added `frontend/tests/stage83-closeout.spec.ts` for real API `no-store` headers, browser storage and Cache Storage checks, and Reports/Reporting history/Reporting exports/Search accessibility across 320/390/768/1440 widths and both themes. Chromium verifies the static shell cache; Playwright WebKit checks API headers, storage and any cache entries without requiring the shell worker on a self-signed certificate.
- Extended `scripts/verify-access.sh` for both roles on reports, history, export preview, search and search library under runtime grants. Updated `VERSION`, Development Center card, `docs/STAGE-8.3.md` chunk 5 closeout record and verification table, architecture, security and recovery, ROADMAP, business-module note, decisions, changelog and development handoff. Checklist 8.3-01 through 8.3-19 is implemented on source; physical, installation, live and owner items remain carried.
- Checks: focused `PGPORT=55972 pg_virtualenv -v 18` `core.test_stage83_closeout` passed 2 tests (`OK`, 0.612 s); `PGPORT=55970` focused `core.test_stage83_closeout core.test_exports core.test_reports` passed 14 tests before a final synthetic filename expectation correction, then closeout reran 2 of 2. Full `PATH="$PWD/.venv/bin:$PATH" PGPORT=55976 pg_virtualenv -v 18 bash scripts/test.sh` passed 310 tests (`OK`, 340.579 s); `makemigrations --check --dry-run` reported `No changes detected`. `PGPORT=55978 ... bash scripts/test-service-upgrade.sh` passed; `PGPORT=55979 ... bash scripts/verify-access.sh "$PWD" "$PWD/.venv/bin/python"` passed. `npm --prefix frontend run build` passed with existing warnings. Full Chromium `PGPORT=55980 ... bash scripts/browser.sh` passed 84 tests with 6 expected refinement skips (no `REFINEMENT_CAPTURE`) in 7.1 m, verifying 565 audit entries. WebKit `--browser webkit` passed 2 `stage83-closeout` tests (23.5 s, 10 audit entries) and 10 tests in `exports.spec.ts reports.spec.ts search.spec.ts shared.spec.ts` (1.4 m, 26 audit entries). `ruff check` and `ruff format --check` on `backend/core/test_stage83_closeout.py`, `shellcheck -S warning scripts/verify-access.sh`, `bash -n install.sh scripts/*.sh`, `python3 logs/stage7/scan.py` (`Verified local file links 0`) and `git diff --check` passed.
- Source `0.8.0-dev.11` is published on `main`; the VM remains on installed `0.8.0-dev.5` from `1c58b62`. No installation, migration, dependency, runtime grant, provider, notification, key or host change was made. Stage 8.3 is source-complete; Stage 8.4, Stage 9 and Stage 10 are not started. The owner confirmed the provisional Stage 8.3 choices on 2026-12-25; see the confirmation entry above. Physical printing and physical PDF output, physical mobile sharing and touch checks, physical iPhone/iPad/desktop checks, live provider qualification, real OS push and trusted HTTPS remain Stage 10/owner items.

## 0.8.0-dev.10 · Stage 8.3 chunk 4: exports and customer handover archives · 2026-12-25

- Add read-only `GET /api/exports/preview` and CSRF-protected `POST /api/exports/download`, both with `BusinessAccess` for both operating roles and an 8 KiB request limit for downloads. Scopes stay separate: `internal` reporting exports, `handover` customer archives and `recovery`, which is catalogued as unavailable because backups use the separate backup and recovery process.
- Internal reporting exports support `fileFormat` `pdf`, `csv`, `json` and `zip` with an optional bounded history range. PDF is branded with the current business display name and accent and uses searchable Helvetica text, page numbers, internal-use headers/footers and keep-together metric blocks; it is not a customer-facing service or installation report. CSV files (metrics, events, providers) are delivered in a ZIP with formula-injection protection for leading `=`, `+`, `-`, `@`, whitespace and control characters. JSON provides machine-readable data. Full ZIP adds the PDF, JSON, README notice and SHA-256 manifest. All formats use safe report projections only and contain no vault data, credentials, integration setup, raw mail, notes, provider payloads or customer files.
- Customer handover archives use ZIP only for an active customer. They include current revisions of active, non-folder, non-portrait Files linked directly to that customer, limited to 500 files and 128 MiB, with a README notice and manifest with filename, revision, size and SHA-256. Archived/recycled files, prior revisions, unlinked files, file notes, audit data, internal metrics and provider data are excluded. Preview reports counts, file rows, missing files and warnings; missing or corrupt file blobs fail closed before download and write no success audit.
- Successful downloads append one metadata-only foundation Audit event (`source: foundation.export`, action `internal_report.exported` or `customer_handover.exported`) with actor, optional customer FK, scope, format, range, counts and size only. Previews are not audited. No customer names, file names, labels, secrets or Business events are added. `foundation/ledger.py` adds the append-only helper. No schema or migration is added.
- Add the `/reports` Reporting exports panel with scope, internal format, include-history option, customer relationship picker for handover, Preview export, scope preview with includes/excludes/counts/file rows/warnings, Download export with CSRF and download error/retry, disabled download when unavailable, separate recovery notice and print hiding. Add exports CSS and the `0.8.0-dev.10` Development Center card. Update `VERSION`, `docs/STAGE-8.3.md` chunk 4 record/checklist, architecture, ROADMAP, business-module note, decisions and development handoff. Provisional choices in [decisions](docs/DECISIONS.md#stage-83-export-implementation-choices--2026-12-25): CSV in ZIP instead of binary XLSX, handover scope limited to directly linked Files, previews not audited and exports not encrypted.
- Checks: `PGPORT=55964 pg_virtualenv -v 18` focused `core.test_exports core.test_reports` passed 12 tests (`OK`, 3.247 s); `makemigrations --check --dry-run` reported `No changes detected`. `ruff check` and `ruff format --check` passed on `backend/foundation/exporting.py`, `backend/foundation/pdf.py` and `backend/core/test_exports.py`. `npm --prefix frontend run build` passed with existing warnings. Chromium `CAPTURE=1 PGPORT=55965 pg_virtualenv -v 18` with `PATH="$PWD/.venv/bin:$PATH" bash scripts/browser.sh exports.spec.ts reports.spec.ts` passed 5 tests with 11 verified audit entries. Captured and reviewed export views at 1440 and 390 px plus 320/390/768/1440 width checks; reviewed rendered internal PDF pages and verified the page-break fix by test. `bash -n install.sh scripts/*.sh`, `python3 logs/stage7/scan.py` (`Verified local file links 0`) and `git diff --check` passed.
- Source `0.8.0-dev.10` is published on `main`; the VM remains on installed `0.8.0-dev.5` from `1c58b62`. No installation, migration, dependency, runtime grant, provider, notification, key or host change was made. Stage 8.3 chunk 5 closeout, Stage 8.4, Stage 9 and Stage 10 remain open. Physical printing, physical mobile sharing, physical-device checks, real OS push, trusted HTTPS and owner acceptance remain Stage 10/owner items.

## 0.8.0-dev.9 · Stage 8.3 chunk 3: reporting history and internal printing · 2026-12-25

- Add read-only `GET /api/reports/history` with `BusinessAccess` for both operating roles. Optional `from` and `to` dates use strict `YYYY-MM-DD`; the default is the 30 days ending on the current business date. Reversed ranges and ranges longer than 366 inclusive days return 400 JSON detail. Ranges use the active business timezone. Responses contain eight ordered sections: customers, pipeline, projects, Service, warranties, obligations, financial records and integration health, each with source, date basis, exclusions, a plain note, status, metric cards, bounded recorded events and provider rows where applicable.
- Internal history counts records created in range by timestamp and displays recorded safe business events from the foundation ledger with internal links. Obligations also use task creation, completion and escalation timestamps; warranties count end dates in range. The response states plainly that these views do not reconstruct point-in-time snapshots where no history is saved. Archived, merged and Do Not Engage exclusions follow the current report rules.
- Financial history reads saved provider observations only, with no live provider call. For each currently valid active Inkvoice invoice or DocuSeal agreement link created before the range end, it uses the latest saved observation on or before the range end and applies the current draft/voided, partial-payment, reversal, purpose and scope exclusions. Later observations are ignored for earlier ranges. Unreadable or missing provider data shows unavailable, never zero; project and order records are never added. Integration history reports saved provider observation counts in range and current provider status separately, without reconstructing past configuration or exposing raw provider fields.
- Add the `/reports` historical view with a From/To date form, local order validation, Apply range, separate loading/error/retry, section cards with metrics, notes, exclusions, provider rows and event links, plus a Print button. Add print-only measurement notes per metric and print CSS that hides navigation, controls and range inputs, avoids card breaks and keeps the report readable in print media. Search of provider history returns no raw payloads, keys, titles, IDs or secrets. Update `docs/STAGE-8.3.md`, architecture, ROADMAP, business-module note, decisions, development handoff and the `0.8.0-dev.9` Development Center card. No schema, migration, runtime grant, dependency, provider, notification or host change was made.
- Checks: `PGPORT=55945 pg_virtualenv -v 18` focused `core.test_reports` passed 8 tests (`OK`, 1.872 s), including access and range validation, internal domain range filtering, provider as-of-end values with later observations excluded, archived-target exclusion, unreadable provider unavailable states, integration observation counts and no secret leakage. `ruff check` and `ruff format --check` passed on `backend/foundation/reporting.py` and `backend/core/test_reports.py`. `npm --prefix frontend run build` passed with existing `use client` and chunk-size warnings. Chromium `CAPTURE=1 PGPORT=55947 pg_virtualenv -v 18` with `PATH="$PWD/.venv/bin:$PATH" bash scripts/browser.sh reports.spec.ts` passed 3 tests with 9 verified audit entries; captured `reports-history-320/390/768/1440.png` and `reports-history-print.png` and reviewed the 1440, 390 and print views. `bash -n install.sh scripts/*.sh`, `python3 logs/stage7/scan.py` (`Verified local file links 0`) and `git diff --check` passed.
- Source `0.8.0-dev.9` is published on `main`; the VM remains on installed `0.8.0-dev.5` from `1c58b62`. No installation, migration, key change, provider call or push was made. Stage 8.3 chunks 4–5, Stage 8.4, Stage 9 and Stage 10 remain open. Physical-device, real OS push, trusted HTTPS, physical print/PDF output, owner acceptance and remaining Stage 8.3/8.4/9/10 work stay open as before.

## 0.8.0-dev.8 · Stage 8.3 chunk 2: discovery and search · 2026-12-25

- Extend `POST /api/search` with optional `state` (`active`, `archived`, `restricted` for Do Not Engage) and `customer` UUID filters. Merge-source customer filters resolve to the surviving customer; the default still includes archived and restricted records with plain state labels. Allow an empty query when category, state or customer filters are set; an empty query without filters returns `[]`. Project search now also matches linked service location name, address, city and postal code; file and form providers match metadata only and filter by linked customer and archive/restricted state. Add per-hit `resolve(category, id)` that follows customer merges to the survivor and excludes merged identities, trash, retired QR labels and other no-longer-visible targets.
- Add personal saved searches, recent items and bookmarks stored in the additive `Account.search` JSON column (`core.0013_account_search`). `GET/POST /api/search/library` requires business access and session CSRF and supports `save`, `delete`, `bookmark`, `unbookmark`, `recent` and `clear_recent` with limits of 20 saved searches, 12 recent items and 50 bookmarks. Validation, duplicate/limit 409 responses, stale bookmark handling (`available: false`, no URL), merged customer resolution and dropped stale recent items are covered by focused tests. Library changes write no business audit events. The existing 8 KiB POST limit now also covers `/api/search` and `/api/search/library`.
- Add the full `/search` Search screen and **Search** navigation destination: debounced server search, Record type/state/customer filters through the shared relationship picker, Save search dialog, saved-search apply/delete, recent items with clear, bookmarks with stale removal, per-result bookmark toggle, loading/error/retry and empty states, and responsive layout. Search text and filters stay in screen state and never enter the URL or browser storage. The command palette records opened results as recent and shows an "Open full search…" link in its empty state only. Add the `0.8.0-dev.8` Development Center card.
- Update `docs/STAGE-8.3.md` (chunk 2 implementation record and checklist), architecture search field register, ROADMAP, business-module note, decisions (provisional library limits and storage) and development handoff.
- Checks: focused `foundation core.test_accounts configuration.test_numbering` passed 31 tests (`OK`, 15.291 s); after formatting, `foundation core.test_accounts` passed 26 tests (`OK`, 12.778 s). `makemigrations --check --dry-run` reported `No changes detected`. `ruff check` and `ruff format --check` passed on `backend/foundation/search.py`, `backend/foundation/search_library.py`, `backend/foundation/test_search_library.py` and `backend/core/migrations/0013_account_search.py`. `npm --prefix frontend run build` passed with existing `use client` and chunk-size warnings. Chromium `CAPTURE=1 PGPORT=55938 pg_virtualenv -v 18 bash scripts/browser.sh search.spec.ts foundation.spec.ts accounts.spec.ts` passed `accounts.spec.ts` (1) and `foundation.spec.ts` (5) on the final build; `search.spec.ts` failed on a test assumption about initial recent items because the shared test database already had recent items from the command palette flow. Removed that assumption and reran `search.spec.ts` (`PGPORT=55939`): 2 tests passed with 9 verified audit entries. Captured Search screen screenshots at 320/390/768/1440 px and reviewed the 1440 and 390 px views. `bash -n install.sh scripts/*.sh`, `python3 logs/stage7/scan.py` (`Verified local file links 0`) and `git diff --check` passed.
- Source `0.8.0-dev.8` is published on `main`; the VM remains on installed `0.8.0-dev.5` from `1c58b62`. No installation, migration, key change, provider call or push was made. Stage 8.3 chunks 3–5, Stage 8.4, Stage 9 and Stage 10 remain open. Physical-device, real OS push, trusted HTTPS, owner acceptance and remaining Stage 8.3/8.4/9/10 work stay open as before.

## 0.8.0-dev.7 · Reporting center and BI metric catalog · 2026-12-25

- Add read-only `GET /api/reports` for the owner-confirmed initial BI metric catalog (O08, 2026-12-25): open pipeline count and estimated USD value, accepted and converted opportunities, active projects, open overdue project actions, open workflow actions, Service open tickets, overdue Service follow-ups, orders waiting for billing review, warranties expiring within 30 days, executed DocuSeal agreements, Inkvoice invoiced/paid/outstanding USD and integration health. Each metric reports source, unit, date basis, business timezone, exclusions and freshness. Missing or unreadable provider data shows unavailable, never zero. Exact USD totals come only from linked Inkvoice invoice snapshots, exclude draft and voided invoices, net partial payments and removed or reversed payments, and never add project or order records.
- Add the `/reports` Reporting center screen with a **Reports** navigation entry, grouped metric cards, unavailable states and reasons, provider health details, expandable measurement notes, loading/error/retry states and a responsive two-theme layout. Add Reports to the personal favorite and start-page destination allowlist.
- Add `docs/STAGE-8.3.md` technical plan and chunk 1 checklist; update the development handoff, roadmap link, business-module note and Development Center card.
- Checks: focused `core.test_reports` and `core.test_accounts` passed 10 tests (`OK`, 11.571 s); `makemigrations --check --dry-run` reported no changes; `ruff check` and `ruff format --check` passed on the new Python files; `npm --prefix frontend run build` passed with existing `use client` and chunk-size warnings; Chromium `CAPTURE=1 ... bash scripts/browser.sh reports.spec.ts` passed 2 tests with 8 verified audit entries; `bash -n install.sh scripts/*.sh`, `python3 logs/stage7/scan.py` (`Verified local file links 0`) and `git diff --check` passed. No schema or migration change was made.
- Source `0.8.0-dev.7` is published on `main`; the VM remains on installed `0.8.0-dev.5` from `1c58b62`. No installation, migration, key change, provider call or push was made. Chunks 2–5 of Stage 8.3, Stage 8.4, Stage 9 and Stage 10 remain open. Physical-device, real OS push, trusted HTTPS, owner acceptance and remaining Stage 8.3/8.4/9/10 work stay open as before.

## 0.8.0-dev.6 · O08 confirmation and Service deadline calendar · 2026-12-25

- Owner confirmed the remaining O08 values: workflow deadline rules, escalation business rules, the initial BI metric catalog and storage/backup/log retention. Recorded them in DECISIONS, Stage 8.1/8.2, ROADMAP, security/recovery, Service, Workflows and business-module notes. O08 is fully confirmed.
- Service request routing now computes the one-business-day follow-up from the current business calendar (timezone, open hours and holidays) instead of fixed Eastern time. Opportunity follow-up dates use the business timezone. Manual Service follow-up validation and its error text use the current business calendar. Workflow escalation no longer backfills a threshold that was already past when a revision is applied to an existing task; there is still no global default deadline or default escalation.
- Installer adds a systemd journal default of 30-day retention and a 512 MiB cap (`scripts/journald-jasper-one.conf`); it applies on the next authorized installation. Backup schedule and retention values are confirmed policy for the Stage 9 backup implementation; no backup job was added.
- Checks: focused `service workflows notifications` tests passed 87 tests (`OK`, 23.495 s), including new business-calendar follow-up and no-retroactive-escalation tests; `npm --prefix frontend run build` passed; `bash -n install.sh scripts/*.sh`, `shellcheck -S warning install.sh`, `python3 logs/stage7/scan.py` (`Verified local file links 0`) and `git diff --check` passed. `ruff check` on modified legacy Python files reports only pre-existing findings; no new findings remain in changed lines. `ruff format --check` reports pre-existing formatting differences in six legacy files.
- Source `0.8.0-dev.6` is published on `main`; the VM remains on installed `0.8.0-dev.5` from `1c58b62`. No installation, migration, key change, provider call or push was made. Physical-device, real OS push, trusted HTTPS, owner acceptance and remaining Stage 8.3/8.4/9/10 work stay open as before.

## 0.8.0-dev.5 · Stage 8.2 hardening and closeout · 2026-12-25

- Complete Stage 8.2 source hardening and closeout without a runtime feature change. Format `backend/notifications/center.py`; extend `scripts/test-service-upgrade.sh` to assert additive upgrades create no backfilled notification, delivery, subscription or override rows and keep existing Service event request keys null; update Service field-work/mobile, design-system, workflow options, recovery boundary and Stage 8.2 status/carryover/decision documentation; add the System page closeout card.
- Checks on the closeout source: `pg_virtualenv -v 18 bash scripts/test.sh` passed 289 tests (`OK`, 244.048 s), including `makemigrations --check --dry-run` (`No changes detected`); focused `notifications` rerun after whitespace formatting passed 42 tests (`OK`, 17.527 s); `PGPORT=55871 pg_virtualenv -v 18 bash scripts/verify-access.sh` passed; `PGPORT=55872 pg_virtualenv -v 18 bash scripts/test-service-upgrade.sh` passed with the new no-backfill assertions. `npm --prefix frontend run build` passed with existing `use client` and chunk-size warnings. Full Chromium (`CAPTURE=1 PGPORT=55881 pg_virtualenv -v 18 bash scripts/browser.sh`) passed 75 tests with 6 refinement tests skipped (5.7 min); full WebKit (`CAPTURE=1 PGPORT=55882 pg_virtualenv -v 18 bash scripts/browser.sh --browser=webkit`) passed 75 with 6 skipped (7.5 min, 689 audit entries verified). `ruff check` and `ruff format --check` passed on all new Stage 8.2 Python files and the formatting fix; modified legacy Python files keep pre-existing lint findings. `shellcheck -S warning` for the installer and selected scripts, `bash -n install.sh scripts/*.sh`, `git diff --check` and `python logs/stage7/scan.py` (`Verified local file links 0`) passed. Default `shellcheck` reports two pre-existing info notes (`SC1091` in `install.sh`, `SC2016` in `scripts/recovery-check.sh`).
- Installed and verified on the development VM from commit `1c58b620d156215fab7711f95358742713ca85d1` with `bash install.sh --development 192.168.0.140 1c58b620d156215fab7711f95358742713ca85d1`. Only additive `service.0005_event_request_key` applied; `VERSION` is `0.8.0-dev.5`, `JASPER_BUILD` matches the commit, `/healthz` returned `{"ready": true}`, `jasper-one` and `jasper-workflows.timer` were active and enabled, and `migrate --check` passed. The existing `push.key` stayed `root:root` mode `600` and 32 bytes with its original timestamp; vault key, application secret, 8 customers, 2 projects, 1 website, 5 file revisions, 2 workflows, 1 protected Administrator and 342 verified audit entries were preserved. Notification, alert-override, push-subscription and push-delivery tables stayed empty; no push key was generated, no live provider was called and no real push was sent. `scripts/deploy-refinement.sh` remains the old Stage 7 wrapper and was not used.
- Owner confirmed U1–U13 and the Stage 8.2 parts of O08 on 2026-12-25. Updated the Stage 8.2 plan, DECISIONS, Stage 8.2 security/recovery, Service/workflow notes, development handoff and default comments/tests. Runtime defaults already matched the confirmed values; no notification, field-work, storage, schema, key or provider behavior changed. Focused checks passed: `notifications` tests 42 passed (`OK`, 15.900 s); `ruff check` and `ruff format --check` passed on `backend/notifications/preferences.py`, `backend/notifications/push.py` and `backend/notifications/test_preferences.py`; `python3 logs/stage7/scan.py` (`Verified local file links 0`) and `git diff --check` passed. The VM remains on installed `0.8.0-dev.5`; no new installation, migration, key change, provider call or push was made.
- Recorded carryovers: physical iPhone/iPad/desktop install, navigation, camera/share/print checks, real OS Web Push, trusted HTTPS, real push-service egress and owner acceptance remain Stage 10/owner items. U1–U13 and the Stage 8.2 parts of O08 are confirmed (2026-12-25); broader O08 items remain open.

## 0.8.0-dev.4 · Stage 8.2 PWA shell and field work · 2026-12-24

- Add an installable PWA shell: local manifest, PNG icons (192, 512, maskable and Apple touch), theme metadata, a versioned root service worker with update notice and safe reload, app Badging API updates, iOS/browser install guidance and CSP `worker-src 'self'`. The service worker precaches only the static shell and icons and never caches APIs, credentials, vault data, downloads, previews or brand/logo responses; explicit cache/content headers cover the worker, manifest and static assets.
- Add account- and device-scoped IndexedDB field drafts with a maximum of three photos and 10 MiB per photo, explicit pending/syncing/saved/conflict/discarded/needs-retry states, retry/discard/clear actions, storage-full guidance and logout/account-switch cleanup after confirmation for pending drafts.
- Add the Service quick-note sheet with append-only `note_added` request-key idempotency (`service.0005_event_request_key` unique key constraint), conflict review options to keep, discard or add to the latest version, archived/restricted fail-closed handling, and camera or file-chooser photo drafts uploaded through the existing Files nonce flow then linked to Service records. Active work orders accept field revision links without resetting their scope.
- Add the field QR deep link/shortcut and permission-denied camera fallback, internal Share controls on Service and project records, a print stylesheet that hides navigation/actions/vaults/field drafts, notification focus deep links (`/notifications?focus=`) with signed-out target preservation, and service worker push/notificationclick/pushsubscriptionchange handlers.
- WebKit compatibility after the development tools installation: field photo bytes are stored as `ArrayBuffer` in IndexedDB because this WebKit rejects `Blob` and `File` values; sign-out only looks up the service worker registration when a saved push subscription exists; the record draft panel stays hidden until local drafts load; and the service worker keeps install-time precache entries only. Add browser-aware Playwright launch settings and block service workers in mocked-route tests, while `field.spec.ts` allows them.
- Add focused backend and browser tests for keyed notes, upload link metadata, active-order revision links, notification focus ownership, CSP headers, manifest/icons/cache contents and headers, offline shell reload and reconnect sync, conflict choices, QR/share/print, pending-draft sign-out cleanup and signed-out notification focus. WebKit and Chromium browser checks ran on the development VM; final full reruns on `ada0fef` passed 75 tests each with 6 refinement tests skipped (WebKit 7.5 min, Chromium 5.8 min). Physical install, real OS push and trusted HTTPS remain unverified carryovers to Stage 10.

## 0.8.0-dev.3 · Stage 8.1 settings effects, workflow actions and Service proof · 2026-12-24

- Business settings now drive the signed-out brand and safe logo: PNG, JPEG and WebP uploads up to 2 MiB are metadata-stripped, downscaled and retained by version under `JASPER_STORAGE/branding`; light and dark accents and the business display name follow the saved revision. The public brand endpoint keeps only display name, accent and logo; the immutable logo response keeps its cache headers.
- A shared business calendar supplies the configured timezone, weekly hours and holidays to screen labels, workflow deadlines, equipment/service date checks and the scheduler. New and revised recipes, manual actions and simulations pin a calendar snapshot through `configuration.calendar`; legacy recipes keep their old timezone behavior.
- Service defaults prefill new ticket drafts (priority, category, follow-up days), deposit percentage prefills new kickoff templates, and pricing and quote-validity values are stored as draft suggestions only. No provider write, rate invention or legal wording was added.
- Optional managed categories, tags and six typed field types now attach to allowlisted customer, opportunity, equipment, project and Service ticket/order records through `/api/business/records/<scope>/<record_id>`, with required-on-creation checks, archive preservation, row-lock concurrency checks, version history and UI sections in each record.
- The workflow builder and engine add optional escalation (Hours or Business days, 1–3660, from deadline or activation), configured calendar labels, server-issued Manual/Automatic labels, source, next action, original/current deadlines, waiting parties, dependents and hold state. Escalation fires once per task under lock and hold checks, survives retries, edits and revision apply without duplicating history; `notify` stays a stored, undelivered preference for Stage 8.2. The action editor priority chooser now uses a two-column grid, explicit 18 px radio sizing and a single column below 420 px to prevent overflow.
- Override reasons remain documentation only. Service approval, completion, close and billing review keep provider authority checks; a manual reason or settings change never clears billing. The new Service scenario covers two orders, mixed billable/covered/non-billable/unresolved lines, one billing review, ticket closure with an outstanding balance, blocked archive/final done, verified provider payment clearing the obligation, and unchanged records and history after a settings change.
- Add focused tests for branding/logo, record classifications and typed fields, pinned calendars, escalation, task projection, preview targets and the Service scenario; update runtime grants for `workflows_task.escalated` and the branding directory runbook. Provider writes, live provider closeout, notification delivery, physical-device checks and install remain carried to later stages or separate owner authorization.

## 0.8.0-dev.2 · Stored numbering references · 2026-12-24

- Persist immutable display references and numbering revision markers for customers, assets, projects and service records. Additive migrations backfill existing rows with their current codes and keep serials, sequences, numbers and versions unchanged.
- Format each new record once from the active numbering settings. Later settings revisions never rewrite existing references. API `number` and `code` values return the stored reference.
- Match stored references and configured prefixes in the customer directory, equipment and project lists, Service list, universal search and customer merge lookup. Old and new references both remain usable.
- Add focused tests for seed references, prefix changes, search and merge lookup, unwritable references and migration backfill.

## 0.8.0-dev.1 · Business settings foundation · 2026-12-23

- Add the `configuration` app with immutable `SettingsRevision` rows, append-only settings history, definition identity tables and a seeded compatibility revision (`Jasper IT Solutions`, `America/New_York`, always-open hours, current prefixes at width 6, empty defaults and no definitions).
- Add server schema validation for every settings section, canonical digests, structured preview diffs, signed 15-minute preview tokens, stale-write 409 conflicts, confirmed saves, restore-as-new and portable JSON export/import with allowlisted portable sections only.
- Enforce `BusinessAccess` / `BusinessConfiguration`, session CSRF, account status checks, a 256 KiB request limit, immutable revision/log/definition triggers and metadata-only audit replay entries for settings changes.
- Add the **Business settings** screen at `/business/settings` with navigation entry next to **Workflows**, section tabs for identity, branding accent, hours and holidays, USD/service defaults, numbering, categories and tags, typed fields, portable files and history, plus preview review, reason, confirmation and restore flows.
- Add focused schema and API tests for validation, permissions, CSRF, preview tokens, stale conflicts, restore, archives, typed-field values, import rejection and unchanged records/sequences. Logo upload, branding effects, record references and workflow actions remain for the next slices.

## 0.7.0-dev.23 · Manage Cancel focus return · 2026-12-23

- Return focus to the project action's `Manage` button after `Cancel` closes the edit form, including at tablet width.
- Add regression checks for focus return and confirm the refinement suite passes in WebKit.
- Extend the isolated project execution scenario to verify reviewed recovery after changed closeout evidence restores completion without another closeout record.

## 0.7.0-dev.22 · Stage 7.5 closeout · 2026-12-23

- Run the full backend, build, Chromium and WebKit regression checks against the staged Stage 7.5 source and review the outgoing history for unintended files, secrets and paused work.
- Record the owner walkthrough, relocated controls, remaining limitations and publication status. No runtime, schema or provider behavior changes.

## 0.7.0-dev.21 · Shared accessibility and responsive checks · 2026-12-23

- Add a shared accessibility layer imported after module styles: visible 3 px focus rings, 44 px touch targets, skip link, reduced-motion and forced-colors rules, dialog viewport limits, safe-area offline padding and long-content wrapping.
- Use readable shared status names, showing Waiting for signature for sent or pending scope agreements while project acceptance keeps Pending, across readiness, provider progress and history.
- Add Escape close with focus return for the mobile menu, an Admin return link on System details beside Integrations, and replace the undefined workflow kickoff border token.
- Add cross-module Chromium and WebKit checks for widths 320–1440, both themes, 200% zoom, long names, large amounts, ten-action workflows, focus containment, focus return and target sizes.

## 0.7.0-dev.20 · Workflow workspace and project next steps · 2026-12-23

- Separate Workflows into Workflows, Active work and Testing with local navigation, deep links, filters and revision history. Keep urgent test failures visible with a test label and show failed event diagnostics in Testing.
- Make workflow cards read naturally and distinguish kickoff templates from configured workflows. Active work leads with overdue, ready, waiting, manual or automatic hold, upcoming and failed groups with project, opportunity and evidence links.
- Rework the project workspace with customer, stage, health and test status in the header, one primary action, grouped actionable and blocked work, collapsed closed outcomes and project plan, and separate final payment and signed project acceptance closeout requirements.
- Add one read-only active work summary action and project board annotations. Preserve restricted and archived guards, manual actions and never-enrolled projects; do not enable automatic progression.

## 0.7.0-dev.19 · Workflow builder and deadline editor · 2026-12-23

- Split the workflow builder into Basics, Trigger, Actions and Review over one draft with an unsaved indicator, guarded discards and guarded module, trigger and project-type changes. Lock the module on revisions and offer blank or editable example starts.
- Show outcomes as compact cards with timing sentences, conditions, dependencies and priorities. Add side-panel or full-screen action editing, Apply changes, duplicate, remove with dependent resolution, move controls that block prerequisite-order violations and a searchable prerequisite picker with warnings for blocked deadlines.
- Replace timing inputs with sentence-based deadline choices: immediately, after a period (hours, calendar days, business days or weeks from the workflow trigger, activation or a named prerequisite), a specific Eastern date or no deadline. Show business holidays only for business-day timing and explain completion criteria and notifications.
- Review the draft summary and revision changes before saving, keep simulation in a separate testing area, validate fields with jump links, and handle stale revision conflicts without discarding the draft. No backend, schema or provider changes.

## 0.7.0-dev.18 · Opportunity project readiness · 2026-12-23

- Show a Project readiness section under the selected opportunity with missing links, review warnings, verification overdue or paused checks, deposit remaining and an Open project action.
- Open Billing, Agreements or one requirement in a one-tap details dialog with loading, retry and empty states. Keep provider management under Manage links.
- Preserve existing access, provider and workflow behavior. No database migration or external calls.

## 0.7.0-dev.17 · Automated synthetic project execution · 2026-12-21

- Enable automatic stages per eligible planning project. Track prerequisite tasks, milestones, checklist items, change requests and approvals. Show overdue work, waits and upcoming deadlines in Workflows.
- Require verified final payment and signed project acceptance for automatic completion. Preserve separate scope and acceptance archives and flag subsequent changes for review.
- Keep existing projects unchanged on installation. No database migration or new outbound provider actions.

## 0.7.0-dev.16 · Reusable synthetic project workflows · 2026-12-21

- Configure versioned static website, WordPress and infrastructure templates in Workflows. Choose a deposit percentage and independent or dependent operator deadlines.
- Enroll a synthetic opportunity once. The shared scheduler advances stages and creates a planning project with its tasks when all evidence qualifies. Earlier enrollments keep their revision.
- Show outstanding requirements and held projects in Workflows. Require restored evidence, a current review and a reason to resume automatically held tasks. Preserve manual holds, completed actions and deadlines.

## 0.7.0-dev.15 · Automated synthetic website kickoff · 2026-12-21

- Add one-time operator confirmation on JO7-02. Reuse the passed provider evidence and advance opportunity stages on the shared scheduler.
- Create one planning project and domain, hosting and first-preview actions together. Protect against replay, stale reads and duplicate conversion. Hold outstanding actions on changed evidence.
- Recognize explicit deposit and balance suffixes on single-line invoices and flag changed or ambiguous matches. Show the designated invoice and link to the generated project.

## 0.7.0-dev.14 · Synthetic provider evidence · 2026-12-21

- Track JO7-02 drafts, operator acceptance, two distinct payments and completion of the existing Scope of Work through scheduled reads. Show the next checkpoint in the opportunity.
- Archive the signed and audit PDFs under encryption and rehearse kickoff without issuing authority. Keep relationship changes paused.

## 0.7.0-dev.13 · Website workflow verification · 2026-12-21

- Show linked quote, agreement and designated deposit progress in the opportunity. Distinguish tracking from verified kickoff.
- Reconcile scoped evidence after scheduled reads, audit opportunity stage changes, release the configured website tasks once and hold unfinished tasks after evidence changes. Only synthetic tests issue qualifications.
- Add [repeatable workflow scenarios](docs/STAGE-7-WORKFLOWS.md) covering both event orders, reversals, paused connections and Gmail correspondence replay.

## 0.7.0-dev.12 · DocuSeal title matching · 2026-12-21

- Ignore capitalization in DocuSeal opportunity names and complete job codes. Preserve the submitted title and keep competing matches in review. Inkvoice matching remains unchanged.

## 0.7.0-dev.11 · Onboarding and provider matching · 2026-12-20

- Add opt-in [Inkvoice customer sync](docs/STAGE-7-LINKS.md#customer-sync) for new onboarding and clients. The workflow timer checks durable assignments, reconciles uncertain responses, preserves provider changes and records protected history. Add core.0011 with runtime grants and no backfill.
- Prefer verified billing IDs over unclaimed name differences. Show a warning on linked documents. Resolve unique named signers and job references with matching Jasper contacts. Prepare DocuSeal recipients locally, with no submission or delivery.

## 0.7.0-dev.10 · Automatic document matching · 2026-12-20

- [Reuse checked Inkvoice customer identities](docs/STAGE-7-LINKS.md#automatic-matching) for exact jobs. Retire unresolved legacy quote pointers only after repeated absence and independent verification of a discovered quote for the same job. Preserve evidence and audit history.
- Configure DocuSeal customer signer roles, recognize full job titles paired with document types and show file names and type selection during exception review. Keep ambiguous matches in review. No migration or provider writes.

## 0.7.0-dev.9 · Inkvoice recovery and customer agreements · 2026-12-20

- [Recover exact linked IDs](docs/STAGE-7-LINKS.md#recovering-discovery-checks) through discovery and verify UTC for Inkvoice 0.7.1 API level 1. Preserve unknown timestamps and missing identities for review.
- Sync DocuSeal submission and file names and group customer agreements by type. Allow an audited per-link override without changing source documents. No migration.

## 0.7.0-dev.8 · Separate billing and agreement review · 2026-12-20

- Separate [Inkvoice billing and DocuSeal agreements](docs/STAGE-7-LINKS.md#provider-ownership) in every workspace. Verify provider, document and purpose before review and monitoring. Show applied payment amounts under the Inkvoice invoice. No schema change.

## 0.7.0-dev.7 · Integration review · 2026-12-20

- [Confirm verified Inkvoice UTC](docs/STAGE-7-LINKS.md) without resetting the original window. Distinguish missing provider records from Gmail failures.
- Expand open opportunity panels, display full document labels and reasons, and reconsider unchanged unmatched records after local corrections. No migration.

## 0.7.0-dev.6 · Discover billing and signature records · 2026-12-20

- Add account-scoped scheduled discovery, exact opportunity matching and protected review by document title. Remove provider ID entry from Billing & agreements. Retain existing monitoring and unlink history.
- Add core.0010, restricted database grants, scan health and retry controls. [Activation, limits and recovery](docs/STAGE-7-LINKS.md). Discovery needs separate opt-in because listing Inkvoice quotes can expire overdue records.

## 0.7.0-dev.5 · Direct provider record monitoring · 2026-12-20

- Add [Billing & agreements](docs/STAGE-7-LINKS.md) to opportunities, projects, tickets and work orders. Link fictional quotes, invoices and signing submissions with an explicit purpose and reason.
- Enable each provider independently through Administration. Check eligible linked records with the existing timer, retain encrypted history and surface stale or conflicting observations. Monitoring grants no authority.
- Add core.0009 and runtime grants. Label the expected synthetic Service conflict and verify an isolated scheduled DocuSeal read in the installer.

## 0.7.0-dev.4 · Protected correspondence and website release qualification · 2026-12-20

- Add opt-in scheduled Gmail additions, per-mailbox checkpoints, protected exception review, conservative thread matching and customer correspondence. Restrict unassigned mail to the Administrator.
- Add isolated direct-read tests for an accepted quote, designated deposit, completed agreement and audit evidence. Verify a single website workflow release, independent deadlines, holds and concurrency. External verification and delivery remain off.
- Add core migrations 0007 and 0008 and runtime grants. See [release evidence and open gates](docs/STAGE-7-DIRECT.md).

## 0.7.0-dev.3 · Customer correspondence and Gmail renewal · 2026-12-20

- Show existing and new email links in customer activity without copying headers, message bodies or review notes into customer history. Corrected links follow the current association and transferred links follow merges.
- Add Gmail consent renewal and same-mailbox OAuth client switching with checkpoint preservation. Google controls the authorization lifetime.
- Restore white text on primary header buttons, including Add contact, and check light and dark contrast at five widths.

## 0.7.0-dev.2 · Development connections and correspondence · 2026-12-20

- Add explicit Administrator connection checks for Inkvoice and DocuSeal and read-only Google OAuth with encrypted offline access. Save, connect, check, import and disconnect are separate operations.
- Add a durable encrypted inbox, manual incremental Gmail test import, operator review, correction and customer merge history. Keep real website routing off and use synthetic forms in isolation.
- Add normalized invoice, quote and signature evidence review with an immutable creation cutoff, exact customer and revision checks. External record ingestion, signatures, billing actions and work authorization stay blocked. See [setup instructions](docs/modules/INTEGRATION-SETUP.md).

## Offline qualification · 2026-12-20

- Compare three routing policies, two follow-up rules and extra Friday coverage in isolated synthetic workloads. Add operator replay and simulated provider decision tests. See [results and limits](docs/STAGE-7-RESULTS.md). Installed behavior is unchanged.

## 0.7.0-dev.1 — Administrator integration setup · 2026-12-19

- Record the Stage 6 review waiver, publication and fast-forward merge. Defer integrated usability testing to Stage 7.
- Add **Admin → Integrations** for Gmail, Inkvoice and DocuSeal. Support encrypted local save, replace and clear with Administrator reauthentication, protected history, stale-write rejection and no credential readback. Connections stay disabled.
- Prepare offline Gmail history and bounded message decoding, submission-level DocuSeal reference handling and activation eligibility checks for normalized billing and signature evidence. No live mailbox, API calls, webhook routes or provider writes.
- Add runtime permissions, additive migrations, populated upgrade tests, provider fixtures and responsive administrator setup tests. See [setup and limitations](docs/modules/INTEGRATION-SETUP.md).

## 0.6.0-dev.2 — Service routing and work review · 2026-12-19

- Verified VM files, HTTPS assets, readiness and the installed runtime against a disposable database. See the [handoff](docs/DEVELOPMENT.md#current-development-handoff) for limits and open reviews.
- Add isolated synthetic website project, service and general contact routing. Qualifying inquiries can create Prospects. Client reassignment stays manual. Keep ambiguous identities and restricted profiles under review.
- Deduplicate source requests and delivery IDs under the customer write lock. Preserve validated attachments in protected storage until customer association. Pin released file revisions and retain immutable relationship history.
- Add customer-scoped locations, equipment, projects and files, with filtered Service history from related workspaces. Review proposed billing per scope item. Preserve prior revisions and prevent unverified authorization or execution.
- Extend versioned global workflow definitions with Service triggers, Eastern deadlines and prerequisite actions. Prevent archive from hiding outstanding commitments. Isolated tests exercise approval, revocation, completion, billing review after closure and non-billable follow-up.
- Add migration service.0003_routing, runtime grants, upgrade coverage, synthetic routing checks and [Stage 7 planning](docs/STAGE-7.md). No real mailbox, external writes, client promotion, invoice creation or signature processing.

## Stage 6 installation verification · 2026-12-19

- Confirm the installed dev.1 files and served assets match the pinned export. Record the checks and remaining limits in the [development handoff](docs/DEVELOPMENT.md#current-development-handoff).
- Extend the disposable runtime check with two-operator intake review, retries after ticket changes, blocked approvals for both roles and independent follow-up completion.

## 0.6.0-dev.1 — Stage 6 Service workspace · 2026-12-19

- Add manual tickets with optional customer matching, priority, assignment, internal notes, review queues, Eastern time follow-ups and search. Preserve service history during customer merges.
- Require an eligible customer and originating ticket for every draft order. Support multiple orders, versioned scope revisions, cancellation and reasoned reopening. Order creation sets Work Order Created on the ticket. External authorization, scheduling and performance remain blocked.
- Add a provisional synthetic request parser and review, link, convert and dismiss operations. No live intake adapter, sample data or simulated approvals are enabled on installation.
- Extend existing workflow signals and tasks with protected service subjects. Verify migration from populated project workflow tables. Restrict runtime grants, protect immutable evidence and keep private notes out of event projections.
- Isolated verification passed 102 backend tests, 44 full-suite Chromium tests, the populated upgrade, restricted runtime checks and both clean install passes. After the final queue and display refinements, all five focused Service tests passed in Chromium and WebKit.
- See the [Service walkthrough and boundaries](docs/modules/SERVICE.md). Coverage, verified execution and billing review remain outstanding.

## 0.5.5-dev.2 — Stage 5.5 operational closeout

- Disable Gunicorn's unused control socket in the development service and isolated browser harness. Preserve the service sandbox.
- Replace the active frontend directory on installation. Keep the previous files outside the served root and compare the installed contents to the build.
- Retain exact host restrictions and emit one redacted warning for each rejected Host header. Preserve unrelated diagnostics.
- Stop shell checks when temporary credential generation, recovery secret reads or isolated storage setup fails.
- Isolated verification passed 92 backend, 39 Chromium and 6 supplemental WebKit tests, the runtime role checks and two clean application installs. Development VM installation passed on 2026-12-19 UTC at `448afbd`. [Post-install checks](docs/DEVELOPMENT.md#last-verified-deployment) passed. Owner review remains open.

## Development verification — 2026-12-19

- Documented the direct VM checkout and [isolated baseline](docs/DEVELOPMENT.md#isolated-regression-on-2026-12-19-utc). All 91 backend, 39 Chromium and 6 supplemental WebKit tests passed. Both clean application install passes and the hosted release retry succeeded. The deployed version remains unchanged.

## 0.5.5-dev.1 — 2026-12-18

- Preserve the sole Administrator and authorize Power Users for business operations and global workflow configuration.
- Add Admin user management, password changes, revocation, disablement, reactivation and permanent identity retirement.
- Add profile photos, account-specific appearance, initial destination and recent activity controls.
- Restrict system details and storage diagnostics. Attribute account events and scheduled work in the shared ledger.
- Add migration, runtime-role, lifecycle, concurrent editing and responsive browser checks. Physical device acceptance remains open.

## 0.5.0-dev.2 — 2026-12-18

- Configure and simulate versioned project workflows with independent deadlines, conditional outcomes, prerequisites and audited changes.
- Manage work from project summaries and open urgent or waiting items from Overview. Preserve exceptional milestones, legacy data and JO-29 storage totals.
- Select one website platform, document networks and physical connections separately, and keep desktop navigation accessible during long edits.
- Install a native timer for internal events and retries. No verified external adapters, purchase execution, publishing or notification delivery are enabled.

## 0.5.0-dev.1 — 2026-12-18

- Stage 5 introduces Projects, a persistent website gallery, infrastructure workspaces and manual opportunity associations. Project creation leaves sales, customer relationships and authorizations unchanged.
- Track milestone dates, checklists and handoff evidence. See upcoming and late milestones on Overview. Project archive and restore preserve related records.
- Reuse equipment, protected configuration revisions and customer files. Build website handovers only from explicitly selected deliverable revisions.
- Non-WordPress preview requests are recorded locally. Hosting and routing are disconnected. WordPress projects track intended-host development. A confirmed manual public HTTPS test uses one pinned IPv4 connection.
- JO-29 totals mixed decimal drive capacities immediately, including saved records. Incomplete inventories are marked. No RAID estimate.
- Pending owner review of workflow terminology, project references and preview provisioning. Physical-device acceptance remains open.

## 0.4.0-dev.4 — 2026-12-18

- JO-23 and JO-25 prioritize dated follow-ups, open pipeline estimates and stage links in content-sized widgets. Opportunities opens the existing workflow. Warranty filters and storage details move to Equipment and System.
- JO-24 simplifies intake and adds source and searchable industry counts across directory and pipeline.
- JO-26 and JO-27 unify equipment editing, group repeated hardware rows by category and calculate known installed memory. Preserve legacy values.
- JO-28 standardizes field grouping, visual hierarchy and adaptive rows across desktop, tablet and phone. Physical acceptance remains open.

## 0.4.0-dev.3 — 2026-12-18

- JO-15 expands eight search categories with match explanations, normalized phone and MAC lookup and additional result pages. Protected data and private notes stay excluded.
- JO-16 and JO-17 add searchable acquisition choices, optional customer referrals, combined industry and tag filters and live counts for customers or opportunities. Legacy details remain intact.
- JO-18 through JO-21 add adaptive equipment forms, shared suggestions, placement history and optional structured inventories. Original specifications, encryption keys and configuration history remain intact.
- JO-22 scopes login styles, aligns workspaces, and adds continuous resize coverage and paired light/dark screenshots. Stage 5 remains gated.
- Routine disposable development deployments follow the revised owner policy in AGENTS.md.

## 0.4.0-dev.2 — 2026-12-17

- Stage 4 functionally accepted. Add shared authorization and write policies, permanent file identities, deferred ownership constraints and concurrency checks. Preserve legacy histories.
- Add chained audit verification, append-only corrections and separate schema-versioned business replay. Protect application secret continuity during installation.
- Replace example dashboard metrics with current relationships, equipment, warranties, activity and storage. Add keyboard and touch search across six categories, internal links and five workflow shortcuts. Reuse the relationship picker for merges and shared record headers and navigation.
- Confirm permanent equipment numbering and 30-day individually configurable warning defaults. Preserve the existing lifecycle and all configuration versions.
- Add synthetic performance, upgrade, recovery and browser checks. Physical Stage 3 and camera acceptance remain open. No Stage 5 or production activation.

## 0.4.0-dev.1 deployment verification correction — 2026-12-17

The first upgrade correctly registered six equipment types, 24 permissions and one migration. The original comparison incorrectly required unchanged framework sequences. Compare the pre-install dump with a live snapshot, verify the exact additions and require unchanged business rows and sequences. A reinstall permits no metadata additions. Session and throttle rows are transient. No application or migration changes.

## 0.4.0-dev.1 — 2026-12-16

- Authorized Stage 4 equipment registry, compact view, contextual customer access, mobile navigation, revision-pinned photos and documents, service notes, transfers, location changes and retirement. Additive equipment/0001 schema with stable IDs, merge support, write restrictions and append-only runtime history.
- Separate manufacturer and workmanship coverage with explicit warning windows and inclusive calendar calculations. External QR import, local camera decoding, manual lookup, customer and equipment assignment, conflict review, retirement and reasoned reassignment. No payload navigation.
- Encrypted vendor-native backup revisions with separate systemd key, scoped reauthentication, integrity checks, aggregate comparison and audited downloads. No device connections or automatic deployment.
- Verified on disposable PostgreSQL 18 with scripts/test.sh (54 passed) and scripts/browser.sh (29 passed including four equipment layouts with external image and simulated camera). Clean application rehearsal passed both runs. Physical devices, isolated backup recovery, full fresh OS provisioning and owner acceptance remain open. See docs/modules/EQUIPMENT.md and the deployment log for host-specific results. No Stage 5 authorization.

## 0.3.0-dev.3 — 2026-12-16

- JO-07–09. Searchable explicit UUID-based customer selection, themed native selection controls and responsive file dates.
- JO-10–12. Scoped duplicate resolution, revision confirmation and notes, compact transfer status and separate logical and physical storage breakdowns.
- JO-13–14. Sortable list columns, compact grid, expandable folder tree and protected-file relationship review.
- Refined mobile storage spacing and themed capacity bars after a local Chromium review at 320, 390 and 1440 px. Verified keyboard picker interaction with Space, End and Enter.
- Added isolated PostgreSQL and Playwright regressions. Verification evidence belongs to the commit's Application core run. No schema or dependency changes. Installer compatibility checks do not establish VM deployment, physical-device acceptance or recovery readiness.

## 0.3.0-dev.2 — 2026-12-16

- Authorize the exact development hostname one.jasperitfl.com alongside LAN hosts. Validate Host before static responses and reject wildcard or malformed configuration. Seed a persistent, root-managed extra-hosts file only when absent. See docs/DEVELOPMENT.md for edits, recovery and the future administration boundary.
- Preserve HTTPS, same-origin CSRF, secure host-only cookies, local binding and forwarded header restrictions. No routing, DNS, tunnel, production mode or database changes.
- Verified clean frontend build, pg_virtualenv -v 18 bash scripts/test.sh (43 passed, 30.679 s) and pg_virtualenv -v 18 bash scripts/browser.sh (23 passed, 1.5 min) on the development VM. Includes explicit host boundaries, external-host login/session/logout and CSRF tests in isolation. Live tunnel and installation verification tracked separately. Stage 3 acceptance still pending.

## 0.3.0-dev.1 — 2026-12-16

- Stage 3 native Files and Forms, customer-linked collections and profile imagery. Responsive card/list navigation, folder uploads, progress, cancellation, retries, batch operations, archive, recycle bin and protected restore. Forms reuse PDF history, favorites and multipage print preparation.
- Added five PostgreSQL tables with runtime grants and private checksum-addressed objects. Owner-only media, immutable-for-runtime revision and action ledgers, isolated raster rendering, duplicate content reuse, physical/logical accounting, verification command and scoped ZIP packages. Customer merges carry file links. No permanent deletion.
- Selective MIT upload collector adaptation only. See docs/modules/FILES.md for provenance, engineering limits, future adapters and deferred work. Installer creates the private directory, enables restricted service writes and installs pinned binary dependencies.
- Verified on jasper-one with clean npm ci --ignore-scripts --no-fund --no-audit and npm run build, pip check, pg_virtualenv -v 18 bash scripts/test.sh (40 passed, 29.144 seconds) and CAPTURE=1 pg_virtualenv -v 18 bash scripts/browser.sh (23 passed, 1.5 minutes). Synthetic 12 MiB text upload 0.400 s, 2,001-entry metadata response 0.188 s on that run. Includes regression coverage from Stages 1–2. Browser tests run with restricted SQL grants. New flows at 320, 390, 768 and 1440 pixels in Chromium, light and dark across the matrix, including queue abort/retry, thumbnail decode, linked imagery, PDF revision and a two-page print invocation with the print dialog stubbed.
- No physical printer, iPhone/iPad, production-scale load, bare-OS reinstall or independent backup restore claim. Deployment, GitHub checks and owner acceptance are separate gates. No Stage 4 work.

## 0.2.0-dev.3 — 2026-12-16

- Stage 2 corrections only. Reusable client and server website normalization before validation, offline scheme and address checks, explicit HTTP(S) and URL component preservation. Documented USD as exclusive across Jasper One, with no currency controls or conversion.
- Owner-only merge preview and confirmation, explicit field and shared-contact choices, stale preview protection, reason and dual activity events. Permanent retired aliases resolve through successive merges. Keep both profiles, prior shared-link values, record IDs and combined historical timelines. No installed records merged by development tests.
- Manual relationships. Require written reasons for restriction changes, keep Do Not Engage through merges and block new opportunities in the UI and API. Existing commitments remain visible. Automated outreach and new authorization gates are documented for future modules. Hide archived customers by default and support direct access, search, explicit filtering and manual restoration.
- customers/0002_merge adds an append-only-for-runtime merge ledger. No existing customer backfill or record rewrite. See docs/DEVELOPMENT.md for permissions and recovery. No automatic undo or destructive rollback.
- VM verification on clean source exports: npm ci --ignore-scripts and npm run build passed. pg_virtualenv -v 18 bash scripts/test.sh passed 28 backend tests. pg_virtualenv -v 18 bash scripts/browser.sh passed 18 Chromium tests on isolated records after correcting a test locator. Phone and desktop review prompted an additional confirmation visibility check. Rebuilt UI and reran both policy scenarios with this assertion. git diff --cached --check and targeted secret inspection passed.
- Hosted checks, deployed build verification and owner acceptance pending at commit time. No physical mobile sign-off for this revision. No production integrations or Stage 3 work.

## 0.2.0-dev.2 — customer QA handoff of 2026-12-15

- JO-01 / JO-03. Independent scrolling editor body, focused server feedback with a visible recovery link, and labeled invalid fields with accessible error descriptions. Draft values remain in the form.
- JO-02. New child records start blank with a visible parent reference. Contact email and phone can be copied explicitly into empty fields. Edits still load the selected record.
- JO-04. Browser and API validate optional customer and contact numbers. Legacy invalid phone text is displayed without a dial link. No automatic database cleanup.
- JO-05 / JO-06. Stack narrow filters and preserve search text in private history state. Browser searches send text via a protected POST body. Corrected a race when typing immediately after switching views. Updated the pipeline search label and hint.
- Normalize comma-separated tags, preserve first spelling, display USD and US English dates, and keep date-only follow-ups independent of time zone.
- Tested on the development VM using isolated PostgreSQL 18 clusters. npm ci --ignore-scripts and npm run build passed. pg_virtualenv -v 18 bash scripts/test.sh passed 21 tests. CAPTURE=1 pg_virtualenv -v 18 bash scripts/browser.sh passed 16 Chromium scenarios including pointer and keyboard duplicate rejections at 1280×800, 768×1024, 390×844 and 320×700, label and alert geometry, rapid view changes, related-record prefill, history after edits, empty-result filters, and UTC−08 / UTC+14 date checks. Reviewed desktop and phone screenshots. No schema migration. The retained fixture was checked read-only. Hosted CI and deployment pending at commit time. Mobile software keyboards, physical iOS devices and screen readers require separate review.

## 0.2.0-dev.1 — 2026-12-15

- Stage 2 customer directory, search and filters, customer workspaces, seven relationship statuses, shared contacts and billing roles, locations, pipeline, manual opportunities, follow-up dates and contextual timeline. Collapsible mobile menu, desktop cards and both themes. Separate from the demonstration dashboard.
- New customers/0001 migration, permanent UUID and CUS- sequence, duplicate review, version conflicts, parent-scoped edits, role grants and append-only activity for the web role. No destructive migration, external writes or seeded live records. See docs/modules/CUSTOMERS.md for scope and limitations.
- Verified previous revision 96c405f deployed with one retained owner, ICU collation and healthy HTTPS. Hosted run 49691790363 passed.
- Verified on development VM with clean source export. npm ci --ignore-scripts and npm run build passed. pg_virtualenv -v 18 bash scripts/test.sh passed 18 tests including validation, shared changes, authorization, stable identities and independent stages. Fixed two protected-field validation errors found in the initial run. pg_virtualenv -v 18 bash scripts/browser.sh passed 10 Chromium scenarios with restricted database permissions, including directory, pipeline, profile, archive/restore and timeline at five sizes. Reviewed phone and desktop screenshots. git diff --cached --check and targeted secret scan passed.
- Stage 2 deployment and hosted CI pending at commit time. No physical Stage 2 iOS sign-off, independent restore or production activation. Controlled merge, final business policies and later module links remain open.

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
