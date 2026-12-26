# Stage 8 remediation

Baseline 624c4db, independent review dated December 26. Stage 9 remains on hold.
Use synthetic isolated PostgreSQL and browser tests. Preserve provider authority,
existing role policies, historical versions, grants, holds and no-backfill floors.
No live services or installation changes. Restore previous source for rollback
after checking schema compatibility. Never reset data.

1. Reproduce failure boundaries with executable tests and check bookmark persistence.
2. Lock transferred credentials, retain readability, invalidate stale editors and audit within merge.
3. Evaluate due actions fairly for project and service commitments, including pinned revisions.
4. Traverse all relevant alert, reconciliation and expiry records and page the vault.
5. Distinguish unknown and partial totals, verification times and changed business settings.
6. Prioritize daily work and evidence, then simplify configuration and reading.
7. Run isolated regression checks and record any remaining review and recovery gates.

## Development evidence · 0.8.0-dev.15 · 2026-12-26

Local branch `codex/stage8-remediation`, baseline `624c4db1fa8faca6aa9b6f08216507d34dd49e95`.
The independent review used dev.14 files on disk. The runtime revision and installation history were not inferred from those files.

|Audit IDs|Change and scope|
|---|---|
|TEST-01, TEST-02, DOC-01|Seven failing synthetic regressions first. Bookmark test distinguishes a successful removal, accessible feedback and persistent absence on reload. Installed evidence corrected in handoff.|
|DB-02|The reviewed merge includes credential versions. Lock customer before entry, reseal with incremented version and audit the move inside the transaction. A wrong test key rolls the merge back. A second authenticated session with an old edit gets a conflict. This is an interleaved edit test, not a simultaneous lock stress test.|
|WF-01–03|Count completed escalation transitions toward the 25-item allowance. Use the assigned recipe and project or service eligibility. Keep threshold, holds, event deduplication and no-backfill rules. Earlier non-notifying records no longer consume a reminder pass.|
|BUG-01, BUG-02, BUG-04, DB-01|Scan past the old prefixes in stable database fetches. Coverage includes 121 critical tickets, 501 expiry candidates and 501 unresolved notifications. Account visibility is unchanged. The masked vault uses a continuation key, cleared on lock.|
|INT-01, INT-02, BUG-03, BUG-05, UI-05|Oldest contributing invoice check, partial totals and unavailable unchecked balances. Separate report denial from outage. Settings update the business calendar in the active session. Provider details use business time.|
|UX-06, OPS-01|Bind the reviewed handover to customer version, ordered file identities and revision details. Recheck eligibility and bytes at download. Older clients need a new preview. The recovery script checks restored sealed records. Only the disposable recovery test was exercised.|
|UX-01–04, UI-02, A11Y-01|Daily work before shortcuts in the default layout, duplicate preview rows suppressed within the work list. Required alerts remain in the shell. Wider selected opportunity, shorter project header, compact service controls. Mobile customer navigation has More sections. Merge is under Manage customer. Touch checks cover selected controls and emulated widths.|
|UX-05, UI-01, UI-03, UI-04|Timing summary focuses the deadline editor. Report navigation links jump to sections. Read notices retain delivery failures and open critical items sort first. All history remains chronological. System Details groups previous releases.|
|ENG-01, PERF-01|Checked changed lines separately. Completed task counts aggregate in PostgreSQL. Only projects with current work or failed signals need detail objects.|

### Reproduction and limits

From the repository root with the development virtual environment active, each invocation uses a fresh PostgreSQL 18 cluster. No provider writes or real accounts.

- Initial failing tests at `10b7784` used `notifications.test_boundaries`, `credentials.tests.CredentialVaultTests.test_ownership_stale_writes_archive_merge_and_links` and `core.test_reports.Reports.test_unknown_invoice_and_contributing_freshness`. All seven failed before corrections. Intermediate focused runs of 98 and 53 passed. `PGPORT=56816 pg_virtualenv -v 18 bash scripts/test.sh` passed 324. The later 325-case run had one invalid fixture setting read time before insertion. Setting read time after creation preserved the constraint. A focused rerun of notifications, credentials and workflows passed 73.
- `PGPORT=56824 pg_virtualenv -v 18 bash scripts/verify-access.sh "$PWD" "$PWD/.venv/bin/python"`, `PGPORT=56825 pg_virtualenv -v 18 bash scripts/test-service-upgrade.sh` and `PGPORT=56815 pg_virtualenv -v 18 bash scripts/test-vault-recovery.sh` passed. Synthetic dump and restore rejected missing and wrong keys and opened the record after restoring the correct test key. Shell syntax checked separately with `bash -n` on install.sh, scripts/recovery-check.sh and scripts/test-vault-recovery.sh.
- `REFINEMENT_CAPTURE="$PWD/logs/remediation/finalshots" PGPORT=56820 pg_virtualenv -v 18 bash scripts/browser.sh` ran 93 Chromium cases including captures. 91 passed. The 320 and 390 customer dialog tests expected Locations without first opening More sections. Both passed with the updated interaction. Isolated reruns of QA, search and notification center passed 11 and dashboard plus notifications passed 4. Those reruns used a disposable checkout on loopback port 18506. Results overlap. The 390 dark capture showed $75 of $200 received and $125 remaining separately from the $400 quote. The deposit detail opened without page scroll. The standard Edit path still scrolled the page to the third action. The new timing shortcut focused the amount in view.
- `JASPER_TEST_BROWSER=webkit PGPORT=56829 pg_virtualenv -v 18 bash scripts/browser.sh search.spec.ts --repeat-each=3` passed six with the local jasper-webkit launcher explicitly selected in the disposable Playwright config. Search mocks block service workers. Worker-enabled field behavior is checked separately in Chromium. Intermittence elsewhere remains possible.
- Single synthetic samples with Python allocation tracing, not capacity guarantees. With one open task and 10,000 completed tasks, 344 ms and 5,270,496 peak bytes before aggregation became 41 ms and 82,937 bytes. With 1,000 empty projects the subsequent detail-loading change reduced 280 ms to 24 ms. Large open queues still require linear traversal. Fetch size limits memory per batch, not total pass duration. No durable cursor or additional scheduler was introduced.
- `git diff --check 624c4db` passed. Ruff on changed Python files retained 33 historical diagnostics in workflows (28 C408, three I001 and two BLE001). None started on added lines when compared with the baseline. Avoid unrelated rewrites.

### Final source checks at 1d1fc628ef86c73ef41a1ad976216037827b09e4

- All 325 Django tests passed in 132.604 s with system checks and migration drift checks clean. The optional parallel run with Python 3.14's default process start method initially re-entered the management script during database setup. Used the same disposable database guard and initialization as scripts/test.sh on PGPORT 56832, substituting this Linux-only test command for its test line. The normal serial script requires no launcher change.

```bash
PYTHONPATH="$PWD/backend" python -c 'import multiprocessing,runpy; multiprocessing.set_start_method("fork"); runpy.run_path("backend/manage.py",run_name="__main__")' test core customers files equipment foundation projects workflows service configuration notifications credentials --parallel 3 --noinput
```

- `npm --prefix frontend run build` passed with a bundle size warning over 500 kB. `PGPORT=56834 pg_virtualenv -v 18 bash scripts/browser.sh qa.spec.ts dashboard.spec.ts notifications.spec.ts search.spec.ts notification-center.spec.ts` passed 15 of 15 in 56 s and verified 49 audit entries. These include both previously failing widths, notification navigation, duplicate alert rendering and bookmark persistence. The entire 93-case suite was not repeated after these corrections.

### Recovery and owner review

No migration, new dependency, key rotation or service activation. Keep backend and frontend together. For source regression comparison use a separate checkout of 624c4db and rebuild its assets in isolation. Do not reset customer records, keys or history. A previous client cannot safely complete a new manifest-bound download. Preserve verified data and prefer a forward correction for an installed regression.

Owner review remains open for credential entitlement, permitted categories, reminder audience and independent recovery. No changes to those policies. No physical phone or tablet check, real-provider verification, live restore, fresh VM installation or deployment. No publication or Stage 9 work.
