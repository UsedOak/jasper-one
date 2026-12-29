# Website and profitability release sequence

Baseline 1.0.3 at 31ee783 matched origin/main and installation.json. The configured TLS readiness endpoint returned ready. Work on codex/1.1-websites.

## 1.1 implementation history

1. Guard shared Website identity across Project.site redesigns. Test legacy partial metadata edits, stale versions, verification invalidation and domain validation. Deployment tracks equipment placement. Keep it intact.
2. Extend the same writer for standalone registration, status, aliases and historical targets. Route normalized collisions to review. Preserve WordPress workflow and screenshots.
3. Add protected provider terms, individual coverage and immutable revisions. Migrate reliable legacy dates to unconfirmed drafts with restartable counts. Block unresolved ownership changes across customer lifecycle operations.
4. Project cycle decisions into shared workflow processing, notifications and actions. Separate provider deadlines from customer commitments. Test January 8, 2028 against January 15 provider dates and January 31 coverage. Test replay, concurrent processing and delivery revalidation.
5. Extend Projects gallery and stable detail routes, search, customer and project contexts, files and independently authorized credentials. Test operational projections separately from private pricing.
6. Verify migrations, grants, recovery, full regression, visual browser matrix and installation scenarios. Publish and verify main, install, verify readiness and integrity before 1.2.

## 1.2 original plan

Map eligible provider evidence before calculating revenue. Test identity, effective dates, refunds, allocation and missing evidence. Keep observation reporting intact. Add protected receipts, posted expenses, splits and recurrence reviews tied to renewal cycles. Add labor and mileage. Share exact calculations between administrator reports, exports and project summaries. Test reference totals, DST, permissions and direct baseline upgrade. Repeat release gates independently.

Recovery for source-only changes uses a Git revert. Before schema deployment document compatible retry and restoration boundaries. Never roll back data independently of stored evidence and keys.

### First regression increment

Partial project website edits now preserve omitted metadata. Domain validation checks ASCII and total length before lowercasing. Exact text matches outrank numeric suffix matches across universal search providers. The initial projects run failed on metadata loss, invalid domain acceptance and search ordering. After fixes, with pinned installed Python dependencies and a disposable PostgreSQL 18 cluster (pg_virtualenv, port 55679, development settings, fresh random test secret and empty jasperone database), python backend/manage.py check and makemigrations --check --dry-run passed. python backend/manage.py test projects foundation.test_search_library --noinput passed 13 tests. No schema or installed application changes. Next implement step 2. All release gates remain open.

### Website registry increment

Migration projects.0005 preserves primary domains and creates active claims. Existing collisions remain unclaimed and flagged on every affected website. Blank lifecycle means unknown. SiteDomain closes replaced claims and SiteEvent records versions under the audit ledger. Runtime grants allow inserts only on history and only closing dates to change on claims. The project and standalone writers serialize on the existing transaction lock. The standalone form supplies a request UUID. Registration does not provision anything. Existing project-list links remain available from the new destination.

Reproduce using pinned backend dependencies on PATH and npm ci in frontend.

- In an isolated PostgreSQL 18 cluster as above, python backend/manage.py makemigrations --check --dry-run found no changes and python backend/manage.py test projects foundation.test_search_library workflows --noinput passed 32 tests.
- PGPORT=55678 pg_virtualenv -v 18 bash scripts/test-site-upgrade.sh exercised a populated upgrade, transactional interruption and repeat. Two collisions and one valid primary claim. WordPress and renewal metadata survived.
- npm run build in frontend passed with bundle size warnings. PGPORT=55677 pg_virtualenv -v 18 bash scripts/browser.sh website-registry.spec.ts --browser=chromium and the same command with --browser=webkit passed one scenario each using runtime grants. Each ledger verified eight entries. Chromium 390 and 1440 screenshots prompted a narrower heading and consolidated details.

Retry interrupted upgrades with the same revision. After registry writes, older application versions cannot maintain claims. Keep the schema and roll forward with a compatible writer or restore a consistent pre-upgrade set. No installed migration yet.

Still open are service and coverage records, provider evidence restrictions, decision scheduling and resolution, expanded site fields, customer lifecycle handling, complete navigation state, remaining UX and release gates. Existing project deployment rows remain equipment records.

After layout changes the Chromium run including projects.spec.ts and website-registry.spec.ts passed all three scenarios and verified 72 audit entries.

### Service and decision increment

projects.0006 stores provider terms, coverage links, immutable runtime revisions, provider and per-site decisions, and unique reminder bands. notifications.0006 admits renewal sources. The workflow notification pass evaluates business-local dates, locks a bounded batch with skip locked, and backs off on failed rows. Delivery rechecks the live decision, band and destination. Actions remain independent of projects and push consent. Shared provider costs stay on the provider and out of operational responses. Provider and customer dispositions are independent. Existing dates seed unconfirmed drafts only. The gallery shows next dates with responsibility and setup filters.

- With the isolated PostgreSQL 18 setup above, python backend/manage.py makemigrations --check --dry-run passed and python backend/manage.py test projects foundation.test_search_library workflows customers notifications --noinput passed 107 tests. Includes permission projections, catch-up, late delivery, shared transfer and promise disposition. npm run build passed with bundle warnings.
- scripts/test-site-upgrade.sh passed again including three unconfirmed drafts and zero decisions. The registration browser test with renewal review passed on Chromium and WebKit with 10 ledger entries each before the final disposition edits. The 390px screenshot showed the provider date, promise and gap separately.
- Retry with the same source and runtime grants. Do not run older application workers against active renewal data. Roll forward or restore a consistent pre-upgrade set. Neither migration has run on the installation.

Open work includes protected document and credential relationships, role and lifecycle edge cases, shared decision routing and diagnostics, migration and concurrency stress, full visual and regression suites, and installer qualification. No release publication yet.

### Documents and vault increment

projects.0007 pins existing authorized customer revisions independently of project materials. Gallery screenshots use the latest active link. credentials.0002 adds an optional protected website relation. Credential selection, scoped lists and masked reads remain inside VaultAccess and existing session unlock. No credential content or link counts are projected by website APIs. Ordinary documents are unsuitable for price-bearing evidence.

python backend/manage.py test projects foundation.test_search_library workflows credentials files --noinput passed 68 tests in the isolated setup. No pending model changes. The frontend production build passed. Chromium website-registry.spec.ts and credentials.spec.ts passed three scenarios and verified 30 audit entries under runtime permissions. New columns are additive. Preserve pinned revisions and vault associations on retry. Do not use a previous writer after creating new relationships.

### Renewal contention and diagnostics

System details → scheduler now records the last successful item processing time, next retry and open failure count. No provider or customer details are included. The isolated PostgreSQL run of python backend/manage.py test projects.test_renewals --noinput passed 12 tests including competing registration, concurrent scheduler workers, daylight saving, malformed first row and recovery over multiple limited batches. No schema change. Reverting this diagnostic increment leaves decision records intact.

### Workflow shortcuts and gallery return

Project actions with Needs domain or Needs hosting conditions link to service review with a suggested category, provider and legacy renewal date. The user must confirm the service separately. Returning from a gallery card restores the in-memory query, filters, page, scroll position and focus. The Chromium registry test passed its return assertions and verified 10 ledger entries. python backend/manage.py test core.test_platform projects workflows --noinput passed 56 tests and npm run build passed. No schema change.

### Upgrade hardening and reminder preview

The first full run had one error in 378 tests. The numbering backfill fixture could not reverse the new empty tables. Reverse guards now reject populated website, service, document and credential-link removal. Empty reversal passed in configuration.test_numbering.NumberingBackfill alongside projects.test_renewals (13 tests). The interrupted migration script now verifies refusal of populated reversal. pg_virtualenv -v 18 bash scripts/test-stage9-upgrade.sh baseline and fresh each passed two migration and verification passes with the runtime role. The baseline is 31ee783. pg_virtualenv -v 18 bash scripts/test-setup.sh passed on the stripped runtime. These tests use isolated Postgres and local object directories, without changing host services.

Preview uses server business date and checkpoint bands. Operational requests defer price fields and exclude private history. Chromium accounts, projects, search, notification-center and website-registry ran eight passes and one 9-second timeout waiting for an account grant response. The unchanged accounts.spec.ts passed on its own with 22 ledger entries verified.

Chromium and WebKit each passed the expanded standalone website browser scenario including form and detail widths from 320 to 2560, landscape, long names, a dark detail view at 200% root font size, preview and an early renewal. Each verified 11 ledger entries. Inspected rendered Chromium desktop and mobile, plus WebKit mobile dark with enlarged text. These are emulated browsers, not physical device checks.

### Regression rerun

PGPORT=55674 pg_virtualenv -v 18 bash scripts/test.sh passed 381 tests in 284.681 seconds, including the numbering fixture. Model consistency and Django checks passed. Subsequent targeted projects customers notifications.test_center run passed 46 tests. Renewal notification destinations now match the allowed internal route, restrictions clear outstanding notices and merge previews bind site versions before any transfer. The lifecycle fixture covers the USD 400 scope, separate January provider obligations and customer promise, unknown SSL, project completion, archive and same-site redesign. No schema changes in this increment.

### Candidate integrity and upgrade checks

Projects 0008 protects immutable events, resolved decisions, domain history, term revisions and checkpoints. A composite foreign key prevents a renewal from referencing another service’s coverage. A reviewed cycle retains its original identity and due date alongside the resulting open decisions. Legacy renewal dates are historical. Change dates through service review. Service lists page in groups of 25 and prioritize a linked decision.

In PostgreSQL 18 the isolated configuration.test_numbering.NumberingBackfill, projects and credentials run passed 35 tests. With 0008 applied, pg_virtualenv -v 18 bash scripts/test-service-upgrade.sh, scripts/test-site-upgrade.sh and scripts/test-stage9-upgrade.sh in baseline and fresh modes all returned zero. python scripts/test_release.py passed ten tests. npm run build passed with bundler warnings. See INSTALLATION.md for retry and restoration boundaries.

Before this candidate, the full Chromium suite passed 106 tests and skipped six optional captures. Running refinement.spec.ts with REFINEMENT_CAPTURE separately passed all six. Verified 649 and 15 ledger entries respectively.

Owner authorized public source and release publication to UsedOak/jasper-one on December 28, superseding D04. Checked the outgoing history and patch for sensitive material before resuming publication.

### 1.1.0 release checks

The combined rerun exited 143 before summary. Split the same backend suite into three independent PostgreSQL 18 databases. python backend/manage.py test with --noinput passed 386 tests across customers files equipment foundation projects workflows service configuration notifications credentials (233), core.test_accounts through core.test_mail_sync (68), core.test_network through core.tests (85). No model drift. scripts/test-stage9-upgrade.sh baseline and fresh passed again with 1.1.0. bash -n install.sh and frontend npm run build passed.

Rebuilding during one WebKit run invalidated the test server asset manifest. Restarted with a stable build. WebKit passed both projects.spec.ts cases and website-registry.spec.ts with 74 ledger entries. Chromium passed both project cases. Tracing a Chromium navigation timeout showed the draft confirmation still active during persistence. The registry test now checks draft preservation on declined navigation and waits for the saved service card before returning. The final website-registry.spec.ts passed in Chromium and WebKit, 11 verified ledger entries each. Reviewed 390px mobile and 1440px desktop renderings. Physical device acceptance remains with the owner.

### 1.1.0 closeout

Development and main both verified at [d4ade8f46f78337f9413703a1c272a3d9fc278c9](https://github.com/UsedOak/jasper-one/commit/d4ade8f46f78337f9413703a1c272a3d9fc278c9). Combined check passed 16 renewal and 10 installer tests with no model drift. [Published package](https://github.com/UsedOak/jasper-one/releases/tag/v1.1.0) SHA-256 9268154b2e80775083480542d4a462ec7f2aafe982a3b9f38908fc425e03e794. The initial installer credential validation stopped before changes. Retried the identical package with noninteractive privilege validation. Installed version, publication and verified activation match the tag. Local TLS ready, web service and workflow timer active. migrate --check passed. Verified projects 0008, credentials 0002, notifications 0006, 12 audit entries, revision insert allowed and update and checkpoint deletion denied. Owner acceptance pending. See the website walkthrough in USER-GUIDE.md.

## 1.2 implementation history

Started from verified main. See [evidence and calculation contract](modules/FINANCE.md). Use private receipt records referencing storage blobs outside the Files node tree. Keep contribution unavailable until revenue evidence permits it. Test split, correction and timer concurrency before exposing reporting.

python backend/manage.py test finance core.test_provider_sync.Monitoring.test_finance_reads_only_current_undated_observations core.test_reports --noinput passed 14 tests in isolated PostgreSQL. Repeated encrypted observations preserve one applied amount. Rendering makes no provider requests. Covered synthetic calculation totals, negative and missing inputs, leap recurrence, DST ambiguity and month splitting. No schema changes in this increment. Roll back by reverting the source increment. Financial controls remain absent until persistence and authorization tests pass.

### Register and labor persistence

Finance 0001 and 0002 add posted expense revisions, splits, positive credit limits, renewal and recurrence uniqueness, private receipt revisions, time and mileage. HTTP actions use the shared storage lock, role checks, payload-bound replay and ledger writer. The workflow pass generates bounded occurrence reviews. Reports revalidate stored evidence and the CSV preview.

The first 50-test run had one migration fixture mismatch. The historical numbering test now excludes the dependent finance leaf when reconstructing the earlier project schema. Rerunning python backend/manage.py test finance projects core.test_reports configuration.test_numbering.NumberingBackfill --noinput passed all 50 including concurrent posts and timers. pg_virtualenv -v 18 bash scripts/test-stage9-upgrade.sh with baseline, websites and fresh passed two passes each, schema checks, role and storage verification. No production deployment. UI, financial evidence limitations, additional recovery and browser checks remain open.

### Reviewed observations and financial workspace

Finance 0003 protects reviewed provider payment shares and their source snapshots. Linked the administrator register and renewal review, reporting tab, CSV, project summaries, work and mileage. Verified splits in core.test_provider_sync using the existing isolated Inkvoice responses. The project, provider, finance, Files, reporting and numbering tests were run in focused groups, with 41 passes in the latest group. Reconciliation still lacks effective dates and cash basis. No synthetic cash data is used in reports.

scripts/test-finance-upgrade.sh passed transactional interruption and restart at each migration, runtime receipt upload and retrieval, object validation, grant restrictions, repeat and populated reversal refusal. scripts/test-service-upgrade.sh passed. The direct 1.0.3 and 1.1.0 upgrade logs show successful role and schema checks. A combined harness exited 143 after the websites run, fresh passed independently. npm run build passed. Chromium finance, accounts, projects, reporting and website tests passed nine cases, 105 audit entries. The WebKit run before payment split controls passed eight cases and 88 ledger entries. Visually inspected desktop project summary and narrow registration and reporting forms including enlarged text. All runs used local emulation. No 1.2 installation or acceptance.

### Cash basis and release decision

Owner deferred unsupported cash-based results only on December 29. A normalized reconciliation function is tested with synthetic gross events, split shares, independent refunds and chargebacks, tax, net-only evidence, repeated and conflicting identities, and calendar periods. There is no production ingestion route for those synthetic events. Production reads eligible stored observations and shows unavailable amounts explicitly.

The isolated finance, saved evidence and core.test_reports run passed 25 tests. The subsequent finance run passed 15 including private and ordinary records sharing bytes, abandoned timer disposition and failed switch rollback. npm run build passed. scripts/browser.sh accounts.spec.ts finance.spec.ts passed both scenarios on each of Chromium and WebKit with 35 ledger entries each. Verified Power User labor and exclusion of expenses, sign-out and Back. GitHub main rerun, tag and 1.1 development branch succeeded on d4ade8f. GitHub checks through a6dedd4 passed. This increment needs no new schema.

### 1.2.0 candidate verification

Reviewed the combined change against d4ade8f. Batched scope validation keeps provider identity, target and customer checks. Project and business figures use the same read path. Website renewal history now shows the linked expense reference. Unsupported cash metrics follow the explicit December 29 deferral. No change to Inkvoice or DocuSeal access.

With PGPORT assigned separately and pg_virtualenv -v 18, python backend/manage.py test with --noinput passed 402 tests. The groups were customers files equipment foundation projects workflows service configuration notifications credentials finance (248), core.test_accounts through core.test_mail_sync (68), core.test_network through core.tests (86). Two overlapping test harnesses exited 143 without summaries. Isolated reruns passed. scripts/test-setup.sh passed with the stripped production profile. scripts/test-finance-upgrade.sh verified interruption at each migration, repeated application, runtime receipt writes, object integrity and restricted grants. No model changes pending. python scripts/test_release.py passed 10 cases. bash -n install.sh and npm run build passed with bundler warnings.

The final scripts/browser.sh runs passed Chromium accounts, finance, projects, reports and website-registry (9 scenarios, 109 verified entries) and WebKit finance, reports and website-registry (6 scenarios, 26 verified entries). Earlier WebKit accounts and sign-out passed. Reviewed updated project screenshots on mobile and desktop. The tests cover explicit renewal payment confirmation and display of the saved reference. Physical device and owner acceptance remain separate. Use the release tag, matching installer checksum and recovery instructions in INSTALLATION.md.
