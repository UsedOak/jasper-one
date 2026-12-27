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
