# Jasper One 1.0.0-rc.1 · Field guide

This is a development candidate for owner review. Keep fictional data, test accounts and approved test destinations separate from real customer work. The runtime still requires development mode. Production setup and outbound activation have no place in this procedure.

## Installation and upgrade

Use the dedicated Ubuntu 26.04 x86-64 development VM named jasper-one, a non-root account with sudo privileges, the approved private Git remote, the assigned IPv4 address and the full published candidate SHA. Check free space for dependencies, database and objects, resolve outstanding maintenance, save open work and allow for a service interruption. The native stack uses Python 3.14, PostgreSQL 18, Node 22.12 or later within major 22, systemd and HTTPS. Preserve host configuration and all existing keys. A local bundle alone cannot establish an independent recovery point.

Use the exact pin from the handoff. The following commands assume an existing clean clone. Supply PIN and BIND in the shell. Use a separate clone if the current checkout contains unfinished work.

```bash
set -e
: "${PIN:?Set the 40-character candidate SHA}" "${BIND:?Set the assigned development IPv4 address}"
git fetch origin codex/stage10-qualification
git switch codex/stage10-qualification
git merge --ff-only origin/codex/stage10-qualification
test "$(git rev-parse HEAD)" = "$PIN"
python3 -I scripts/release.py check "$PIN"
bash install.sh --development "$BIND" "$PIN"
```

Publication checks require the supplied pin to remain at the remote branch tip. Stop if the branch has advanced. Use the matching new handoff. Only on an empty installation follow the initial owner command printed by the installer. Use a trusted address covered by the certificate. For a configured LAN address the installer prints its HTTPS link on port 8443.

After startup check the login footer, sign in and open Admin → Development Center. Compare the installed and web SHA with the pin. Check the scheduler evidence after its next normal cycle. Publication is a dated snapshot. A branch candidate can legitimately be ahead of main. Check System details for storage, schema, audit chain and overdue work. Record the installed, running and accepted revisions separately.

## Daily operation

1. Open Overview. Address critical, overdue and blocked work. Open the underlying record before overriding an alert. An override applies to everyone until the condition changes. Reading or dismissing a personal notification leaves work open.
2. Review incoming correspondence. Resolve uncertain ownership in the review queue. Check the customer, location, contacts and restrictions before updating the opportunity. Search by name, serial or reference to avoid duplicates.
3. Confirm the current quote revision, accepted scope, required signers, execution evidence and designated payment in the authoritative systems. Inkvoice owns settlement. DocuSeal owns execution. A project planning record or a message saying “paid” cannot authorize work. Investigate missing, stale or reversed evidence.
4. Check the project origin, platform and scope. Work from active tasks, preserve milestones and confirm prerequisites before completion. Review original and revised deadlines in business time. Close out files, equipment and handover separately. Website preview requests remain local where provisioning is blocked.
5. For Service, verify the requester and site. Attach equipment to the right customer. Review approval, coverage, billable scope and outstanding balance separately for each order. Closing a ticket does not reconcile billing.
6. Check field drafts after reconnecting and resolve duplicates before resubmission. Signing out can discard pending drafts after confirmation. Use controlled storage for downloaded handover and reporting files. Export copies can remain readable outside Jasper One.

## Administration

The protected Administrator provisions Power Users, manages branding and global settings, grants vault access, administers connections and reviews reports, diagnostics and audit evidence. Power Users operate business records and can revise workflows. Review proposed changes before applying them to existing commitments.

A vault grant requires separate authorization. Grant changes end the affected sessions. Sign in again and register push again if needed. Unlock with the current password for a fixed 30-minute session window. Reveal one field at a time and lock when finished. Configuration archives have separate controls. No secrets belong in notes, diagnostic exports or tickets.

Use the connection check timestamps and stopped or review states. An earlier successful access check cannot establish current synchronization. Pause an uncertain stream and reconcile from its known checkpoint. Preserve the original account identity, creation evidence and activation cutoff. Do not backfill historical records.

## API reference for maintainers

Internal same-origin HTTPS endpoints are defined in [the URL registry](../backend/core/urls.py). They use the signed-in account and server policies. They are private application interfaces. Do not distribute browser cookies or build external clients around them.

| Task | Contract |
| --- | --- |
| Readiness | GET /healthz. A successful probe during activation only confirms web and database readiness. |
| Session | GET /api/session returns the current account projection and CSRF value. POST /api/login uses form credentials. Refresh CSRF after authentication. Send X-CSRFToken on mutations. POST /api/logout ends the session. |
| Work | GET /api/overview and GET /api/alerts. POST /api/alerts uses the current key and fingerprint for a confirmed override. Current user, target and justification are checked on the server. |
| Records | GET /api/customers and GET /api/customers/{id}. PATCH the current version and changed data. /api/projects, /api/service and /api/workflows use their own action payloads. Follow the existing UI and tests for required confirmations and version fields. |
| Administration | GET /api/admin/development, /api/admin/platform and /api/admin/audit. Use the protected UI to review the impact of maintenance, backup and destination changes. |
| Reports | GET /api/reports?scope=work and /api/reports/history. Access controls also apply to export preview and download. |

On validation failure correct the named field. On access loss clear protected state and authenticate again. On conflict reload current evidence and compare before editing. Respect a rate limit. After a timeout check recorded outcomes before retrying any mutation. Preserve idempotency keys. Never treat an unknown provider result as success.

## Backup, recovery and troubleshooting

See [destination setup and recovery](STAGE-9-TRACKING.md) and [security and recovery](SECURITY_RECOVERY.md). Keep the repository outside the VM and its SSD. Use the approved mounted target or a restricted SFTP destination. Independently confirm host identity and keep the passphrase and recovery record separately. Destination snapshots and deletion protection are recommended. Check scheduled results at 02:00 business time and weekly integrity evidence. Retain 7 daily, 4 weekly and 6 monthly copies.

| Symptom | Safe next step |
| --- | --- |
| Connection refused or 502 | Check the assigned HTTPS address and local service state first. A paused activation may intentionally withhold traffic. Check the installer phase before touching services. |
| Pending activation or wrong worker | Compare the verified source, installed manifest, activation phase and worker timestamp. Correct the reported prerequisite and retry the identical interrupted pin. Never edit the marker or start mixed builds manually. |
| Storage or ledger failure | Preserve files, keys and evidence. Record the failed check and time, avoid cleanup and reconcile in isolation. The approved local command is sudo /opt/jasper-one/manage verifyledger. |
| Repository inaccessible | Preserve the repository identity, host key and passphrase. Check mount, capacity and permissions. Resolve uncertain operations before another capture. Never reinitialize over a prior repository. |
| External timeout | Check last successful evidence and the review queue. Confirm the authoritative record before retrying. Hold release when evidence is uncertain. |

For disaster recovery preserve the original. Match snapshot, build, keys and cutoff on an isolated host with inbound and outbound traffic blocked and jobs paused. Follow the ordered validation in the [recovery procedure](STAGE-9-TRACKING.md#owner-controlled-isolated-recovery). Reconcile provider state before explicit owner resume. Independent recovery remains unverified. Do not restore into the running VM or downgrade in place.

## Owner review

Use one fictional customer across the desktop, phone and tablet. Check keyboard focus and touch in both themes. Open a project, reschedule an action, locate equipment, open a file and return to the same record. Test offline draft recovery, camera access, OS sharing, print/PDF and a permitted test push on trusted HTTPS. Compare a Power User session with the Administrator. Record device, build, task and expected versus observed outcome. Keep secrets and private information out of reports.

Separate future production work requires owner authorization, a clean install, reviewed portable settings only, independent backup, disabled outbound jobs, one owner, protected keys, a permanent UTC activation cutoff and verified forward-only provider ingestion. Never promote development accounts, files, subscriptions, tokens or history.
