# Installing Jasper One

Use a dedicated Ubuntu Server 26.04 x86-64 host, a non-root account with sudo, an assigned IPv4 address and access to Ubuntu and Python package repositories. Development builds also need access to npm. Reserve TCP 8443 on the trusted network. The installer configures native systemd units, PostgreSQL 18, an application virtual environment and a host-wide journald retention policy. It needs at least 2 GiB free for staging. Allow additional capacity for documents, database growth and recovery operations.

## Upgrading to 1.5.3

Use the matching archive and existing install profile. Review existing Power User accounts before upgrading. Every enabled business account gains access to unassigned mail, financial records, settings, customer credentials and archives. Vault still requires an unlock. No role conversion or individual grant migration is needed. Core 0020 adds a nullable protected opportunity link. Notifications 0008 expands the kind and source constraints. Reapply the runtime grants through the installer. Existing messages, sync checkpoints and push preferences remain in place. Confirm migration status and verify the ledger. Prefer forward repair. Older code cannot interpret new notification kinds. Reverting requires a coordinated pre-upgrade database and application restore and reconciliation of intervening mail and opportunity changes.

## Upgrading to 1.5.2

Use the matching 1.5.2 archive, checksum, profile and origin. Projects migration 0012 seeds one replaceable preview job per website, including installations upgrading from 1.5.0. Only eligible live sites are fetched. No change to original files or maintenance records. Retain a matching recovery set, and resume an interruption with the same package. Prefer forward repair. Older versions do not manage the new jobs. Stop the preview socket if restoring an older installation and restore matching database and application versions together.

Both profiles require Ubuntu Node.js, AppArmor and Chromium libraries. The archive includes the locked Playwright Core runtime. First installation needs access to the Playwright browser CDN for the pinned Linux x64 headless shell. The installer verifies the executable digest, installs a path-specific user namespace profile and tests the renderer using a synthetic HTML document and PNG without external traffic. Keep the browser sandbox enabled. A failure of this check requires remediation before activation.

The existing workflow timer claims one due job per cycle. Check `systemctl is-active jasper-workflows.timer jasper-preview.socket`. The socket allows one temporary renderer at a time, with a private network namespace, no application credentials, 768 MiB memory limit, 125% CPU quota and 42-second lifetime. Only the separate broker connects, using certificate-verified HTTPS on public IPv4 port 443. Each anonymous GET and redirect is validated and pinned. Administrative and provider hosts are excluded. The broker has a 38-second deadline, 96 requests, 4 MiB per response and 18 MiB total. Oversized assets, authenticated content, IPv6-only sites and challenge pages can be unavailable. The renderer retains no profile. PostgreSQL stores one WebP up to 1 MiB per website, included in database backups.

## Upgrading to 1.5.0

Save drafts and let active uploads finish. Install the 1.5.0 archive using the original mode, address and matching full revision. Applies customer responsibility, logistics and location link migrations and grants. Existing linked files are company-wide. Billing and original job titles remain intact. Refresh open clients after installation. Verify grant application, pending migrations and the ledger before resuming edits.

The new fields have defaults for additive upgrades. An older client cannot represent location scope or new maintenance terms. Avoid concurrent older writers, especially file deletion and customer merge. After interruption repeat the same archive and revision. Prefer forward repair. For a full rollback stop all writers and restore the matching pre-upgrade database, protected configuration, stored files and application together. Never reverse migrations against populated links or swap only the binaries.

## Upgrading to 1.4.0

Use the 1.4.0 package and its exact source revision with the current mode and origin. Finish uploads and save drafts first. Existing accounts retain their settings. Business accent and Expressive motion are the personal defaults. New keys use existing account JSON. No schema, grant or activation change is required from 1.3.0.

Refresh clients when safe. Check System details and open Work. Keep unsynced field work on the device. Retry an interruption with the same package and pin. Prefer forward repair. The installer refuses downgrades. Although the schema is unchanged, older profile saves may discard personal keys and older servers cannot accept the inline checklist operation. For authorized recovery restore the matching server, database, objects, keys, static assets and worker together. Verify migrations, ledger, health and client refresh. Never reset records to undo a visual change.

## Upgrading to 1.3.0

Use the signed-in installation's existing profile and origin with the matching release package and source pin. The supported installer checks both fresh and existing installations. No new schema, grant, identity, enrollment or provider setup is required from 1.2.4. Save open work before refreshing installed tabs. The new server adds /work to shell routes and the worker includes all locally built motion chunks.

Retry an interruption with the same package and source pin. Prefer a forward repair. While 1.2.4 and 1.3.0 share a schema, the installer rejects downgrades. If restoring a matched pre-upgrade installation through the recovery procedure, use the old backend and static files together, return to /, refresh all clients and verify health and audit. Do not clear browser storage with unsynced field drafts.

## Upgrading to 1.2.4

Keep the original profile, HTTPS origin, application secret, vault and push keys. The installer applies projects 0011 and notifications 0007. An interrupted run can repeat the same pinned installer with services paused. Recheck migrations, permissions, ledger and both service builds before resuming. No historic reminder replay, payment reassignment, key replacement or subscription reset is needed. Use a compatible forward repair. Earlier binaries lack the new notification insert column and can lose follow-ups. Never drop fields from populated tables to roll back. See [recovery](SECURITY_RECOVERY.md).

### Push diagnostics

Use [device setup](USER-GUIDE.md#register-a-device). The Administrator can expand Worker health in Notification settings. The workflow timer normally starts a pass a minute after completion. Check the timer and workflow service exit status if the last push pass or a ready queue item is more than 150 seconds behind. A verified pass can have zero items. Maintenance and incomplete activation can suspend processing. Inspect the last ordinary decision and the specific test result separately. A past device acceptance cannot confirm a new test.

For an optional reachable public signing contact, use a root-owned mode 0600 systemd environment file at `/etc/jasper-one/push-contact.env` containing only `JASPER_VAPID_SUBJECT=mailto:contact@example.org` with the address replaced by your monitored public contact. A public HTTPS contact URL without credentials, query or fragment also works. The value goes to push providers. Never put a secret here. Restart the web service and let the next timer pass read the same file. The compatibility default is a reserved placeholder. Its presence alone cannot diagnose provider rejection. Preserve signing keys.

Check UTC clock synchronization, public DNS and trusted outbound TLS on port 443 to the actual browser push service, including Apple push hosts and Chrome FCM. Do not share subscription URLs. Never disable certificate checks, use a private endpoint or replay a real request to diagnose a queue. 401/403 requires checking signing identity, audience, contact and clock. 404/410 retires a stale endpoint. Check local registration again. Rate limiting respects bounded Retry-After. Temporary network failures and 5xx use bounded retries. A timeout may have occurred after remote acceptance. Avoid repeated tests. A successful handoff cannot confirm display. Review operating system settings and the installed app before replacing a registration.

## Upgrading to 1.2.3

Use the same profile and address. The installer adds renewal follow-ups, a short-lived foreground check record, expense source claims and recurring review retry fields. It retains historical source links and reopens review for reserved drafts and reversed payments. Compare claim counts, posted cents and the ledger before resuming work. On interruption leave the application and workflow timer paused, preserve keys and storage and repeat the same installer and build. Verify migrations, runtime grants, ledger and worker health. Use a compatible forward repair for populated schemas. Earlier application code cannot interpret dual claims or discarded drafts. Never downgrade a populated financial schema.

## Upgrading to 1.2.2

Reuse the installed profile and address. There are no schema changes from 1.2.1. Retry an interrupted install with the identical package. Opening live website records can issue a public HTTPS HEAD request as described in SECURITY_RECOVERY.md.

## Upgrading to 1.2.1

Use the same profile and address. This navigation update adds no migrations to 1.2.0. Existing website links continue to open. If interrupted, retry the same package and revision. For earlier versions, review the upgrade notes below.

## Upgrading to 1.2.0

Upgrade directly from 1.0.3 or 1.1.0 with the same profile and address. A direct upgrade also performs the website migration below. Finance 0001 installs the register, allocations, schedules, work, mileage and private receipt records. Finance 0002 protects history and limits allocations. Finance 0003 protects payment shares. No previous payments or expenses are posted by these migrations.

Retry interruptions using the identical package and revision. Verify the active build, migrations, workflow timer, storage and audit chain. Do not run older workers or applications against the upgraded schema. Once populated, use a forward fix or restore matching software, database, complete object storage and keys from the same recovery point. Reconcile later activity before restoring.

## Upgrading to 1.1.0

Keep the existing address and installation profile. Projects migrations 0005 through 0008 preserve website identities, claim unique domains, seed unconfirmed service drafts and protect history. Credentials 0002 and notifications 0006 add website links and renewal subjects. Review the migration counts for conflicts and invalid dates. Open Websites → Missing setup to review the affected sites. No reminders start from draft data.

After interruption retry the identical package and revision. Verify the recorded build, schema, audit chain and service health. Use forward fixes once new website data exists. Older applications cannot honor the new claims and service records. Recovery to a prior version requires a consistent pre-upgrade database, files, keys and matching software. Reconcile any intervening work before restoring.

## Choose one installation profile

| Package command | Installed behavior |
|---|---|
| `bash install.sh --production` | Uses compiled browser assets. Uses Node.js for previews and excludes npm and backend test suites. Opens in Setup Mode. |
| `bash install.sh --development` | Uses Node.js 22.12+ within major 22 and adds npm, installs locked frontend dependencies and rebuilds assets. Retains backend tests. Use fictional data. |

**Release 1.2.3** — Production opens in Setup Mode. The protected Administrator can activate the local workspace once. Never switch profiles or import a development database. Use a clean host with new keys. Keep evaluation hosts isolated from real providers and use fictional data during qualification.

## Verify and install

Download the named Jasper One installer archive and matching checksum from the [release](https://github.com/UsedOak/jasper-one/releases/tag/v1.2.3). GitHub’s automatic source archives omit compiled assets. Confirm the digest independently against the handoff. Extract into a new empty directory. Replace the archive name with the exact file received.

```bash
archive=jasper-one-VERSION-COMMIT.tar.gz
sha256sum -c "$archive.sha256" &&
mkdir jasper-install &&
tar -xzf "$archive" -C jasper-install &&
cd jasper-install &&
bash install.sh --production
```

Change only the flag to install a development instance. If more than one IPv4 address is assigned, append the intended address after the flag. An optional third argument pins the full Git SHA. The archive includes its build identity. A Git checkout is supported only for development and requires both address and SHA. Use a clean source tree on the published branch.

The installer downloads Python 3.14 venv, PostgreSQL, OpenSSH client, restic, libseccomp2, OpenSSL, CA certificates and curl through apt. It installs pinned binary wheels from [the runtime requirements](../backend/requirements.txt). Gunicorn serves Django and WhiteNoise serves compiled browser assets. Node tooling runs only during builds. Playwright browser binaries and developer workstation tools are separate from the running services.

## Custom domains

On a fresh installation, enter an exact ASCII hostname you control, such as `office.example.com`, or press Enter for LAN access only. For unattended installation set `JASPER_INITIAL_DOMAIN=office.example.com` before the installer command. Omit the variable for a noninteractive LAN-only install. The initial value applies only on first install. Upgrades keep existing domains. Do not enter a URL, IP, port, path or wildcard.

1. Sign in over the trusted LAN at the HTTPS address printed by the installer. Keep this address available for recovery.
2. For a later addition, open **Admin → Network access**, enter the domain, select **Add domain** and confirm **Apply change**. Setup Mode includes the same page.
3. Configure DNS and trusted HTTPS with your tunnel or reverse proxy. Connect the proxy to the server's LAN HTTPS endpoint on port 8443, verify the origin certificate and preserve the original Host header. Keep the origin restricted to trusted networks. Jasper One does not register domains, create DNS records, provision certificates or open ports.
4. Open the external HTTPS URL and sign in separately. A local health check does not prove that DNS or proxy routing works. HTTP 400 can indicate that the forwarded hostname differs from the approved name.

For Gmail, open Integrations on the approved public hostname you intend to use. Register the exact redirect URI shown there in your Google OAuth client. Start and finish consent on that same address. Restart any consent flow that was in progress during the upgrade.

## Provider addresses

The fresh installer prompts separately for Inkvoice and DocuSeal. Press Enter to skip either service. For unattended installation, set `JASPER_INKVOICE_HOST` and `JASPER_DOCUSEAL_HOST` independently in the installer environment. Omit unused values. These settings only apply to new installations.

Use a distinct hostname for each service, such as `billing.example.com` and `sign.example.com`. Enter an ASCII hostname or its HTTPS origin without a port, credentials, query or path. Each service must accept HTTPS on port 443 with a certificate trusted by the VM. A private DNS name behind a trusted HTTPS proxy can work. Provider addresses do not allow inbound requests to Jasper One.

**Upgrading from 1.0.2 or earlier** applies core migration 0019. No provider address is selected automatically. Open **Admin → Network access → Provider addresses** and approve the matching address for each saved connection. Until then, access checks and sync for that provider stay paused. Confirming a matching address can resume previously enabled work. See [provider settings](OPERATIONS.md#provider-addresses) before changing servers.

## First sign-in

1. Confirm the printed TLS fingerprint through the server console. Use the printed HTTPS address. The initial certificate is self-signed. Arrange trusted HTTPS before relying on browser services.
2. Run `sudo /opt/jasper-one/manage owner USERNAME` interactively. Keep the password private. The command refuses a second initial account.
3. Sign in, review Business settings and upload the company logo. Check System details. We recommend configuring Backup and recovery and checking the last successful transfer. In Admin, choose **Activate Jasper One**. If no current independent backup can be confirmed, choose **Cancel** to configure one or **Accept risk and activate** to proceed.
4. Verify the service and scheduler with `systemctl is-active jasper-one.service jasper-workflows.timer` and history with `sudo /opt/jasper-one/manage verifyledger`.

## Updates and interruption

Save open work. Verify and extract the new archive separately. Repeat the original command with the same mode and address. Never reuse an extraction directory. Preserve /etc/jasper-one, /var/lib/jasper-one, PostgreSQL and the installed manifests. The installer rejects mismatched modes and incompatible versions. A failed verification can leave services paused. Inspect the failed phase and service journal, correct the cause and retry the same pin. Do not delete keys, reset the database or force an older schema. If recovery is necessary use a consistent independent recovery point and the [recovery guide](SECURITY_RECOVERY.md).

## Upgrading to 1.5.1

Use the published 1.5.1 archive and checksum with the existing mode and address. The installer applies customer migration 0008 and grants the runtime account read and insert access to the append-only guidance table. Existing notes and activity rows are untouched. Verify migrations, ledger, version and the served worker after installation. A 1.5.0 client can still read the legacy profile shape, but cannot manage guidance. For recovery preserve the database and evidence, stop writes and follow SECURITY_RECOVERY.md using a matching release and recovery set. Do not reverse a populated guidance migration or restore only an older application directory.
