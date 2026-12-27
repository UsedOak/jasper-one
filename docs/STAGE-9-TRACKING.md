# Stage 9 verification register

The owner closed Stage 8 and authorized 9.1–9.4 together. [Original plan](STAGE-9.md) carried unchanged from 73087c1. The feedback IDs below follow roadmap order because no separate ticket descriptions were found. Every platform operation requires Administration. The source baseline and observed VM VERSION were 0.8.0-dev.17. No deployment was performed.

|ID|Existing → change|Paths and job|Verification and status|
|---|---|---|---|
|JO-F001 / 9.1-A|User management and both return links retained. Group forward links and add audit.|Accounts, Integrations, Platform, main|Existing shared navigation test and integrated browser pass below|
|JO-F002 / 9.1-B,C|Replace constant service labels with stored probes. Extend shared audit and file verification.|core.platform, core.0015, process_workflows, files.storage, foundation.ledger|Platform tests cover access, cold reads, failed evidence, equal-time cursor, broken objects and redaction|
|JO-F003 / 9.2|Replace ambiguous database reset with scoped guidance and verification.|Maintenance|See next increment|

## Diagnostics and offline checks

The worker writes start and completion evidence. Each minute timer has a three-minute grace window. Database and local provider summaries run every five minutes and become stale at fifteen. The daily object and ledger pass becomes stale after 25 hours. Checks run after business jobs. A manual request schedules a local pass and never refreshes an external account. The oldest signal is delayed after ten minutes. Provider last sync uses successful local job timestamps. Missing configuration and absent monitoring do not show healthy. Recovery state and release provenance are separate.

Configuration bytes are logical within PostgreSQL. Generated thumbnails are included in object disk usage and excluded from file-only bytes. Other filesystem usage is unclassified. A partial scan gives no all-clear. The journal retains up to 30 days and 512 MiB under the existing dedicated VM policy. Never prune the audit ledger with logs.

If PostgreSQL cannot serve the UI, use the following read-only checks on the dedicated host. Look for an inactive unit, missing listener, timeout, low space or missing scheduled cycle. Keep logs private. Do not reset data. Restore connectivity first and rerun checks. If storage or ledger integrity fails, preserve evidence and escalate to coordinated recovery.

```bash
systemctl is-active jasper-one jasper-workflows.timer postgresql@18-main
systemctl show jasper-workflows -p Result -p ExecMainExitTimestamp
pg_isready -t 4 -d jasperone
sudo -u postgres env PGOPTIONS='-c default_transaction_read_only=on -c statement_timeout=4000' psql -X -d jasperone -c 'SELECT 1'
df -h /var/lib/jasper-one
journalctl --disk-usage
```

Use a tested forward repair for interrupted upgrades. Preserve keys, data, old builds and journals. Never reverse migrations or resume jobs on a mixed installation.

9.1 · PostgreSQL 18 disposable Django tests core.test_platform passed 3 after correcting stale worker classification when no build was supplied. Migration check, runtime role script and npm frontend build passed. Commands use pg_virtualenv -v 18 with the project virtual environment. Full browser acceptance follows integration.

## 9.2 · JO-F003 and dependency evidence

PostgreSQL 18 core.test_platform passed 5 tests. The frontend production build passed. Admin → Maintenance offers a fixed read-only retest using the scheduler connection and migration check. Latest database evidence must be within 15 minutes. Signed previews expire after two minutes. Require exact confirmation and current password. The actor generation is rechecked at claim within five minutes. No downtime expected. There is no approved restart or reset target. Interrupted runs are never replayed on lease expiry. Inspect the audit and worker locally before reconciling. A failed retest leaves records alone. Use the offline guide above. Account recovery stays interactive.

Daily inventory reads Python distributions, the npm lock and fixed distribution package names. Frontend pins do not establish installed runtime versions. The optional root-maintained /etc/jasper-one/advisories.json file is the only input. It is outside web control. No remote fetch or installer action. Use an ISO offset timestamp in observed and a list in entries. Match group, name and version exactly and supply candidate, stable, compatible, severity, source and notice from reviewed distribution notices (ubuntu/USN or debian/DSA), python/PYSEC or npm/GHSA. Distribution backports require explicit review. Missing data or data older than seven days leaves coverage unknown. Last accepted evidence is retained. No advisory source was enabled. Preserve this file and remove no package on recovery.

## 9.3 · Independent recovery runbook

|ID|Change and access|Evidence|
|---|---|---|
|9.3-A|Admin → Backup and recovery reads core.0016. The workflow cycle schedules one due date. Notification migration 0005 limits alerts to the protected owner.|DST, hold, retention, duplicate cycle and denial tests|
|9.3-B|Separate root oneshot after workflow completion. No user-supplied path, executable or repository. The web process cannot read the recovery password.|Disposable Restic tests only. The actual systemd service has not been run.|
|9.3-C|scripts/rehearse-stage9.py exercises a clean isolated PostgreSQL target, both roles, duplicate intake, historical eligibility, grants, object revisions, encrypted records, pinned and overdue work, delivery cancellation and checksums.|55 PostgreSQL tests across core.test_platform and notifications. Build passed. PGPORT=57009 pg_virtualenv -v 18 python scripts/rehearse-stage9.py passed in 20.1 seconds including setup and fixture pruning. Cutoff age 14.5 seconds. No synthetic changes after cutoff. No external application socket connections. No production recovery claim.|

### Provisioning boundary

The old manual helper creates an encrypted local bundle. Its completion is never counted as an independent backup. The new dispatcher stays dormant without explicit provisioning. Do not enable during this development pass. Require a separate physical fault domain outside the VM and its SSD, mounted at /mnt/jasper-recovery with a pre-existing dedicated repository subdirectory. Verify the actual backing device independently. A mount test alone cannot prove physical independence. Match its full Restic repository ID to /etc/jasper-one/repository.id. Keep the root-only password file at /etc/jasper-recovery/password and an independently recoverable copy outside the bundle. Keep configuration root-owned. The deliberately last opt-in marker is /etc/jasper-one/independent.enabled. Never initialize a missing repository. No remote writes were authorized or attempted.

The local schedule uses the first valid instant at or after 02:00 and the first fold, with one catch-up per missed period. The initial cycle before 02:00 waits for today's window. Provisional overdue threshold is two hours. First transfer each business week starting Monday runs a full data check. Retention preview protects holds and latest verified and rehearsed copies plus 7 daily, 4 weekly and 6 monthly buckets. Keep destructive pruning confined to disposable repositories. Inspect capacity before enabling. Never delete business history.

The helper claims the authorized request, checks identity and capacity, drains the timer and web service, verifies the worker is inactive, records counts, schema, cutoff and ledger head, then captures a custom PostgreSQL dump and matching runtime archive. It restarts only formerly active services. Private staging is cleaned on exit. A stuck operation or service needs local reconciliation. Check service states, free space and repository locks before any retry. Never infer that a timed-out mutation stopped. If state is uncertain inspect snapshots and audit locally, preserve the last good one and withhold repeat dispatch. Monitor interrupted capture independently when the web service is down.

### Owner-controlled isolated recovery

1. Stop on missing secrets, insufficient capacity, incompatible version, unexpected repository identity, outstanding locks, suspect source or no known-good point. Use an earlier verified point. Never overwrite an active tree or generate replacement keys.
2. Start a clean compatible isolated VM with outbound and inbound traffic blocked, no timers, no worker and no web process. Keep the source untouched. Match the recorded repository ID, snapshot, independently retained manifest hash, cutoff, schema and build. Run Restic check with full data coverage. Restore only the three regular files to new private staging and verify their manifest before extraction.
3. Validate archive members against the documented roots, reject traversal, special files and escaping links. Recreate the matching Linux roles and restore runtime, protected configuration, keys, TLS, units and immutable objects with original restrictive permissions. Load the custom dump into a fresh database with matching owner roles and apply matching runtime grants. Keep dispatch disabled.
4. Verify ledger head, hashes, counts, one protected owner, access grants and revocations, business settings, deadlines, holds, activation floors, historical links, sample configuration and credential decryptions and subscription unsealing. Compare to the independent record. Stop on mismatch.
5. Review queued deliveries and cancel stale sends. Keep ambiguous billing assignments and provider jobs quarantined. Reconcile external outcomes before retry. Verify duplicate events in isolation and preserve obligations. Require separate approval to resume. No automatic failover. Only a real independent rehearsal may populate independent rehearsal evidence. The fixture does not write to that record.
