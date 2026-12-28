# Website and profitability release sequence

Baseline 1.0.3 at 31ee783 matched origin/main and installation.json. The configured TLS readiness endpoint returned ready. Work on codex/1.1-websites.

## 1.1 in progress

1. Guard shared Website identity across Project.site redesigns. Test legacy partial metadata edits, stale versions, verification invalidation and domain validation. Deployment tracks equipment placement. Keep it intact.
2. Extend the same writer for standalone registration, status, aliases and historical targets. Route normalized collisions to review. Preserve WordPress workflow and screenshots.
3. Add protected provider terms, individual coverage and immutable revisions. Migrate reliable legacy dates to unconfirmed drafts with restartable counts. Block unresolved ownership changes across customer lifecycle operations.
4. Project cycle decisions into shared workflow processing, notifications and actions. Separate provider deadlines from customer commitments. Test January 8, 2028 against January 15 provider dates and January 31 coverage. Test replay, concurrent processing and delivery revalidation.
5. Extend Projects gallery and stable detail routes, search, customer and project contexts, files and independently authorized credentials. Test operational projections separately from private pricing.
6. Verify migrations, grants, recovery, full regression, visual browser matrix and installation scenarios. Publish and verify main, install, verify readiness and integrity before 1.2.

## 1.2 pending verified 1.1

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
