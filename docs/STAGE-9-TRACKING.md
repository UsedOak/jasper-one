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

## 9.4 · Release and interruption evidence

The protected Development Center reads local publication, installation, activation and process evidence. Publication is a dated observation of the pinned GitHub branch and main during the owner install. Offline pages do not poll GitHub. A newer publication needs fresh trusted evidence. The running worker reports independently after its next scheduled cycle. Unknown test counts, absent releases and missing acceptance evidence remain unknown. The login footer remains based on the installed VERSION.

The Stage 8 baseline is 2d786dfcc822bf64568b047258aa79cafcbac4bb. The successive published checkpoints are 98753f04b0d3583dc17a75c0a85e32014dde5b26, 1d914109bd61f0d89a178dfe4bc19b43176aac3b and 6e60265887c4c09b4156c0acf7f1ce33dfd30082. The final source is the commit introducing this section. Use the exact verified SHA in the publication report. Check it against GitHub before installation.

| Requirement | Boundary and evidence |
|---|---|
|9.4-A|Administration only. Development Center and System details use core.platform.release. Fixture comparisons cover newer dev.17 beside running dev.16, mismatch, offline, stale and interrupted processes. The previous release notes remain available.|
|9.4-B|Owner shell only. scripts/release.py validates the exact source and phase order. install.sh archives tracked content, holds the maintenance lock, drains the worker, preserves prior code and assets, applies migrations and grants, verifies protected rows and probes web and worker identity. Tests exercise the release helper and disposable install layers.|
|JO-F001–003|Implemented for source review. Follow Admin links to System details, Audit, Maintenance, Recovery and Development Center. A database retest has no authority to restart, wipe or restore a database.|

### Verification record

Use the project Python environment. The PostgreSQL commands below used separate disposable 18 clusters with unique PGPORT values. Counts overlap across focused runs.

- `pg_virtualenv -v 18 bash scripts/test.sh` passed 336 tests, Django checks and migration consistency. After extending fault coverage, `python backend/manage.py test core.test_platform --noinput` passed all 12 inside a clean cluster with synthetic development settings. This includes failed audit insertion, denied dispatch, failed post-check, stale services, pressure, partial scans and preservation of prior backup evidence. The full backend suite was not repeated after the focused additions. An occupied temporary port was replaced before the focused run.
- `pg_virtualenv -v 18 bash scripts/verify-access.sh "$PWD" "$PWD/.venv/bin/python"` and `pg_virtualenv -v 18 bash scripts/test-service-upgrade.sh` passed. The runtime role retained business operations and denied platform access. No drift from the migration graph.
- `npm --prefix frontend run build` passed TypeScript and Vite with bundle size and dependency directive warnings. `pg_virtualenv -v 18 bash scripts/browser.sh` yielded 104 of 105 Chromium tests initially. A project detail response could overwrite a new preview version. Cancel the older query when committing the returned project. The regression now holds the earlier response until after the change. Both project tests passed and the final focused Chromium run with platform.spec.ts, projects.spec.ts and service.spec.ts passed 14 of 14.
- Playwright WebKit via a disposable copy and the local WebKit launcher covered platform, accounts, credentials, owner16, notification-center, service and reports. Initially 28 of 29 passed. At 320 px the new ticket click timed out twice as the page settled. Wait for queue controls and fonts before interacting. The 12 platform and service tests passed, followed by four final administration tests with stale evidence, keyboard access, refresh and audit. Screenshot checks included 375, 440, 768 and 1440 CSS pixels and both themes. Browser results are emulation only.
- Two clean application passes via `pg_virtualenv -v 18 bash scripts/clean-application.sh` in a separate tracked copy. Two passes via `pg_virtualenv -v 18 bash scripts/test-stage9-upgrade.sh` using a Stage 8 archive, synthetic TLS and storage, preserved settings, role grants, hashes, protected values, journal and held task. The latter also checks the no-dispatch worker identity command. No real unit startup or installed file changes.
- `python scripts/test_release.py` passed six isolated tests including offline and mismatched source, capacity, unsupported prior version, interrupted writes, phase resume, inactive service and failed restart handling. `bash -n install.sh`, `shellcheck -x install.sh scripts/verify-access.sh scripts/test-stage9-upgrade.sh`, Ruff E9/F63/F7/F82/F401 for changed Python and Git whitespace checks passed.
- Final `pg_virtualenv -v 18 python scripts/rehearse-stage9.py` passed in 21.5 seconds with a cutoff age of 14.5 seconds, zero later synthetic changes and no outbound connections. The invalid-dump probe deliberately produced a pg_restore error. The isolated fixture checked TLS, units, revision identity, missing and incorrect keys, corrupted object, invalid chain, protected revisions, grants, duplicate intake and preserved business commitments. These timings are for the small local fixture only.

### Owner installation and recovery

Use the published main SHA supplied in the handoff. On the dedicated development VM run `bash install.sh --development 192.168.0.140 FULL_SHA` from the clean, verified main checkout. The invocation now requires the full SHA. Keep operator-managed extra hosts and all original keys. Release preflight requires network access to the trusted origin, compatible Ubuntu and PostgreSQL 18, at least 2 GiB free and no conflicting operation. Existing deployments must have the supported baseline. Optional independent recovery additionally needs Restic and separately provisioned storage. No routine backup gate.

On failure keep logs private and inspect /opt/jasper-one/activation.json and the offline checks above. Stop on key, integrity, source or migration mismatch. Before a pause, verify what remains active. After the pause leave writes stopped and reconcile any interrupted work. Correct the cause and retry the same trusted build. Never edit the marker to verified. Prior code and assets are retained for diagnosis. Stage 8 binaries are supported only with the matching pre-upgrade database and configuration. They do not enforce the new write barrier or recognize backup notifications. No reverse migration or binary-only rollback after migration is qualified. Use a tested forward correction or restore the matching coherent set with separate owner approval.

After installation compare installed, running web and worker identities after a complete timer cycle. Journal allocation is a host measurement at installation with its own time. Unavailable measurements remain unknown. Check the local evidence timestamp, then request a refresh, preview diagnostics and find the audit entry. Confirm a Power User retains contextual business access. Leave independent backup disabled until the owner provisions and verifies the destination. No off-VM recovery is claimed.

Physical phone, tablet and desktop review, print/PDF, sharing, trusted HTTPS, OS push, live Gmail, Inkvoice and DocuSeal, the privileged host service path and independent recovery remain separate checks. No installation, owner acceptance, production activation or Stage 10 work was performed.

## 0.9.0-dev.5 · Forward repair for the dev.4 storage stop

The owner reported 425 valid audit entries followed by an incomplete storage scan. The installed dev.4 marker is migrated and the timer and web service stopped. A synthetic prior-version branding directory reproduced the same failure. The earlier flat store rejected all directories. The actual private directory has not been inspected.

Only this migrated dev.4 SHA with matching installed version and manifest can advance to dev.5 across an unfinished build. Use the normal owner command with the new published SHA. Do not edit the marker, remove objects, use cleanup or start either service manually. All schema, key, file, ledger and process checks still apply. The scanner verifies historical logo digests separately, rejects unexpected directories and links, and excludes branding from file cleanup. No schema changes. If verification still fails, keep writes stopped and report the new reason and aggregate storage counts.

The logo regression failed with incomplete scan before the change. On isolated PostgreSQL 18, Django core.test_platform, files and configuration passed 68 tests. The Stage 8 upgrade fixture now stores an actual re-encoded transparent synthetic PNG and checks its hash through both passes under the restricted database role. Both passed. Seven release tests passed. Also verified the prepared transition on temporary copies of the observed activation and installation manifests. Frontend type check and build, Ruff fatal and unused imports, ShellCheck and whitespace checks passed. Browser tests were not repeated for the changelog text. Installation and recovery of the owner's endpoint await the owner.

## 0.9.0-dev.6 · Admin navigation and connection health

The owner confirmed service restored after dev.5 and exercised Admin. The local activation record reported verified at 2b19cb7c08be30e8a90fe44256f8d9a75bc8dc8f. The new navigation uses a named group with matching muted bold links and decorative separators. Existing access boundaries apply.

Integration cards use local evidence on the existing one-minute refresh. Green means a successful check within the past 15 minutes with no outstanding issue. Amber includes paused discovery with a stopped scan, review items, authentication problems, rate limits, server errors and outdated evidence. Red means the last recorded attempt reported a transport failure or mailbox timeout. Gray means no usable check yet. A dot is paired with text. No active network probe runs on page open. Access checks, sync schedules and provider controls are unchanged.

No schema changes. Install only via the verified owner command. On failure preserve the checkpoint, review the stopped phase and correct forward with the matching build. Do not bypass a pre-existing interruption. Stage 10 remains paused.

### Backup destination proposal for owner discussion

Keep the existing mounted target, identity checks and independent password custody. A second adapter could use [Restic over SFTP](https://restic.readthedocs.io/en/stable/030_preparing_a_new_repo.html#sftp) for a LAN NAS or an offsite host. Keep capture local and isolated. A dedicated transfer service could have outbound access only to a configured host, an SFTP-only account with a per-install key, and a verified server fingerprint. Avoid arbitrary SSH command strings, network privileges on the web process and credentials in backups. The current dispatcher permits local sockets only.

Before enabling a target, verify its identity and independence, test writing and reading a synthetic snapshot, then restore into isolation. Keep a separate recovery record, including the repository location and password, outside the appliance. Recommend independent destination snapshots or offline copies protected from deletion by the transfer account. Keep the agreed calendar and retention preview. Do not automatically create or prune repositories. No SFTP transport was implemented or enabled in this presentation change.

### dev.6 checks

Isolated PostgreSQL 18 Django suites core.test_platform, core.test_integrations, core.test_mail_sync and core.test_billing_sync passed 37 tests. Seven release tests passed. The frontend type check and Vite build passed with the existing bundle and dependency warnings. The initial browser runs caught two older API fixtures without health data. Older responses now get a neutral fallback. In isolated copies, scripts/browser.sh with integrations.spec.ts, platform.spec.ts and shared.spec.ts passed 16 Chromium tests. WebKit ran integrations and platform with five successes before a runner interruption and eight remaining cases passing separately. Checked rendered links and badge layouts at phone, tablet and desktop widths with synthetic data. No physical device, live provider, backup transfer or deployment checks. Whitespace, Ruff fatal and unused imports checks passed.

## 0.9.0-dev.7 · Owner-selected destinations and startup feedback

This supersedes the dev.6 proposal for new setups. The owner made destination snapshots and deletion protection optional and declined a restore rehearsal. Independent restore is unverified. No restore exercise gates installation or scheduling. Stage 10 remains separate.

### Administrator setup

1. Choose storage outside the appliance and its SSD. A different device number, hostname or address alone cannot establish independence. Destination snapshots, protected retention or an offline copy are recommended. Keep the repository address, identity, access recovery instructions and encryption passphrase somewhere independent. A replacement SSH key can be authorized at the destination if the VM is lost.
2. In Admin → Backup & recovery choose mounted storage or SFTP. For the mount, provision a separate filesystem at `/mnt/jasper-recovery` and grant the local `jasperbackup` user access to its existing `repository` subdirectory. The helper checks the mount, pins the directory descriptor and refuses fallback to the local state filesystem. Existing operator-managed repositories retain their original marker and password configuration. The wizard cannot replace them.
3. For SFTP use a dedicated restricted account, DNS hostname or IPv4 address, port and existing absolute directory as seen by that account. Use simple directory names with letters, numbers, dots, underscores and hyphens. The server must support Ed25519 host keys and SFTP free-space reporting. Prepare generates a dedicated Ed25519 key or accepts an unencrypted dedicated Ed25519 private key. Add the displayed public key at the destination. Independently compare the SHA256 fingerprint with the operator's trusted host key before confirming. A host-key change blocks connections.
4. Reauthenticate each change. Use a unique passphrase of 12–512 characters with no surrounding spaces. Test an existing repository or explicitly select creation for a new empty directory. This writes a small encrypted random sample tagged `jasper-test` and reads it back. The sample remains outside the recovery-point count. After an interruption inspect the target and test the existing repository first. Discard removes only local draft credentials. Remove obsolete public keys at the destination separately.
5. Confirm independence and passphrase custody to enable. The first automatic backup waits for the next 02:00 business-time window. Manual capture still requires confirmation and briefly pauses access. The existing weekly full read, individual transfer verification, Administrator failure notifications and 7 daily, 4 weekly, 6 monthly retention preview continue. Nothing automatically deletes snapshots.

### Operations and recovery

The setup socket is local to the application account. The transfer socket accepts root requests only. Both handlers run as the dedicated unprivileged OS account. The root dispatcher remains restricted to Unix sockets. The web process forwards submitted secrets transiently, never persists them and cannot read the saved credentials. The protected profile lives in `/var/lib/jasper-destination` outside the captured runtime. Keep this directory private. The audit records requests and outcomes without form values. Network checks occur only during explicit setup and backup operations. Remote free space is checked with SFTP df and can still be limited by destination quotas. Do not infer health from an old setup verification.

An enabled profile is pinned. No online replacement, automatic reinitialization or automatic pruning. For a failed check preserve the original repository, passphrase and host identity, correct connectivity or permissions, and reconcile uncertain jobs before retry. For a planned change, preserve the old profile and independently recorded recovery details. Coordinate an offline cutover with the scheduler stopped and no queued, running or uncertain operations. Do not redirect a running backup. On appliance loss provision access separately and use the recorded repository ID, passphrase and verified snapshot with Restic into isolation. Follow the existing isolated recovery controls before allowing any writes.

No migration. Use the pinned owner installation command. Preserve host configuration and keys. If startup fails the installer leaves the activation checkpoint unverified. Inspect the service and TLS binding and retry the same trusted revision after correcting the cause. The installer waits for an affirmative readiness response using the appliance certificate and prints the bound HTTPS URL after final verification. Initial owner instructions appear only when there is no superuser.

### dev.7 verification

- `PGPORT=57200 pg_virtualenv -v 18 bash logs/s9/run` used a disposable database, `python backend/manage.py makemigrations --check --dry-run` and `python backend/manage.py test core.test_platform --noinput`. No changes detected. 15 passed, including access, audit redaction and first-window scheduling.
- `python scripts/test_release.py` passed 7. `python scripts/test_destination.py` passed 5 after correcting the fixture key-scan format. Real Restic, an isolated directory on tmpfs with simulated mount detection, generated and imported temporary keys, a mock server key scan and OpenSSH's local pipe SFTP subsystem. The latter substitutes for network SSH. Includes a synthetic snapshot, byte verification and full read. `python scripts/test_destination.py Destination.test_readiness` passed again after enabling pipe failure detection.
- `PGPORT=57201 pg_virtualenv -v 18 bash scripts/test-stage9-upgrade.sh` passed twice within one run. `npm --prefix frontend run build` passed with existing bundle warnings. Clean tracked copies ran `pg_virtualenv -v 18 bash scripts/browser.sh platform.spec.ts` on isolated ports 18542 and 18541 with Chromium and the local WebKit launcher respectively. Four passes each at 375, 440, 768 and 1440 pixels. Mocked setup responses. Chromium used the final certificate-checked installer readiness helper with no connection noise. Browser emulation only.
- `shellcheck -x install.sh scripts/ready.sh`, fatal Ruff checks and `git diff --check` passed. `systemd-analyze verify scripts/jasper-{recovery.service,destination.socket,destination@.service,transfer.socket,transfer@.service}` succeeded with unrelated host XFS warnings. No installed systemd dispatch, physical destination, LAN/WAN authentication, offsite independence or restore verified. Installation remains owner-controlled.

## 0.9.0-dev.8 · Adaptive workspaces

Owner approved Option B across the app after installing dev.7. Shared widths and supporting layout rules are in the design system. The required alert bar keeps the lead condition, nonzero critical count, keyboard disclosure and Overview link. The Search library stays available alongside results, then follows results on narrow screens. Workflow creation moves into the heading. Directory layouts bound sparse cards. Backup evidence and destination reflow independently.

No migration, dependency, provider, permission or backup configuration changes. Installer preflight accepts dev.7 upgrades and dev.8 retries. Install the exact published revision with the development installer. If interrupted, preserve configuration, storage, keys and activation evidence and retry the same revision after correcting the reported failure. For a visual regression, publish a forward correction against dev.8 with the prior layout restored for the affected view. Do not downgrade or reset data. Stage 10 remains on hold.

### dev.8 verification · synthetic data

- `npm --prefix frontend run build` passed after moving the route lookup into the component rendering the shell. Existing bundle warnings remain. `python scripts/test_release.py` passed 8 including dev.7 upgrade and dev.8 retry preflight. `shellcheck -x install.sh scripts/ready.sh` and `ruff check --select E9,F63,F7,F82 scripts/release.py scripts/test_release.py` passed.
- In disposable PostgreSQL 18 with the development settings, `python backend/manage.py makemigrations --check --dry-run` found no changes and `python backend/manage.py test core.test_platform --noinput` passed 15. No installed services or live integrations used.
- `pg_virtualenv -v 18 bash scripts/browser.sh wide.spec.ts` passed against synthetic data. 23 routes at 13 widths from 320 to 3840 CSS pixels, including checks for centering, alert disclosure, vault width and Search columns. Compared 2560px captures with dev.7. A separate dark sweep passed. `CAPTURE=1 pg_virtualenv -v 18 bash scripts/browser.sh review.spec.ts` passed 2 and produced 104 light and dark captures after retrying a temporary database port conflict.
- WebKit passed 11 with `wide.spec.ts platform.spec.ts search.spec.ts reports.spec.ts` using the isolated launcher and alternate localhost port. This preceded a wording-only correction in Notifications. Browser emulation, no physical device or installed dev.8 verification.
- Initial Chromium run stopped with signal 15 after 63 tests. One assertion expected the established notification safety sentence. Restored that sentence and reran `notification-center.spec.ts wide.spec.ts` successfully (4). Split final browser runs used clean tracked copies with local test ports substituted, REFINEMENT_CAPTURE enabled and the same disposable database harness.
- Final Chromium passed all 107 distinct cases. Ran `pg_virtualenv -v 18 bash scripts/browser.sh` with the first 16 alphabetical specs (accounts through projects, 60 passed) and the remaining 11 (qa through workspace, 50 passed including three repeated notification settings matches). Both audit ledgers verified, 424 and 213 entries respectively.
