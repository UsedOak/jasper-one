# Security, privacy and recovery

## Native application security

Internal multi-user application behind owner-managed Cloudflare/routing. Native authentication and server-side authorization remain required even behind a proxy. Strong password hashing, rate limiting, secure sessions/cookies, CSRF/XSS/injection controls, access checks on every record/file/API, role-based permissions, least-privilege service accounts, safe uploads/downloads and audit. Email MFA only after mail is configured. Passkey/Face ID conflict between earlier security and later mobile approval must be resolved before implementation. Provide owner-only local recovery CLI to reset admin password with OS authorization and audit, never hidden credentials, remote bypass or unauthenticated web route. Revoke/reset sessions as appropriate. No external IdP/network provisioning by Codex. Use trusted proxy settings, restricted bind addresses/firewall assumptions and documented owner prerequisites.

## Secrets and sensitive storage

Encrypt vault credentials and sensitive configuration archives using established authenticated cryptographic libraries, unique nonces and key versioning; separate runtime secrets from repository, restrictive filesystem permissions, documented key rotation/recovery. Require authorization and recent reauthentication for sensitive reveal/export; auto-lock, masking and audited copy/reveal/download events without secret values. Never place plaintext in URLs, logs, notifications, telemetry, search, service-worker caches or generated fixtures. Do not store full card/bank credentials. No production/customer secrets or actual client configs in dev, GitHub or Codex. Secure file paths, prevent traversal and symlink escapes, sanitize metadata, validate content types and sandbox previews; no antivirus/OCR subsystem. Avoid unsafe auto-opening QR payloads. Public-site monitoring restricts private egress and SSRF.

## Audit and accountability

Append-only business audit records: actor, timestamp, context, action, before/after safe metadata, reason for every override, integration/event correlation. Ordinary operators cannot edit/delete audit history. Protect audit and include in backup; redact secrets; document threat model and limitations (local root/DB owner can tamper unless external tamper-evidence exists; do not claim absolute immutability). Preserve archive/tombstone history, configurable retention with explicit owner policy. Do not silently overwrite evidence. Avoid destructive deletes by default; controlled trash/restore and permanent deletion workflow where authorized.

## Backup / restore

Two complementary mechanisms: owner-controlled application-consistent full VM backup, and encrypted application-native Restic backup outside the dedicated VM/SSD. Owner-confirmed O08 retention (2026-12-25): daily automatic encrypted backup at 02:00 business time, manual backup before upgrades on request, keep 7 daily, 4 weekly and 6 monthly copies, verify integrity weekly, keep the encrypted copy outside the VM and SSD with the recovery key held separately, and never prune the last good copy. Native backup includes coordinated DB snapshot, consistent file objects/versions, configuration, mappings/cutoff/events/audit, version manifest and securely handled encryption material. Separate protected recovery keys; do not leave only copy inside VM. Verify checksum/integrity, record results, test restores to isolated compatible environment, surface failure/overdue status and storage usage. Offsite copy recommended if owner enables; no external live-storage requirement.

Restore into correct compatible version; pause integrations/jobs/notifications and external writes, check identity/environment and cutoff, migrate if needed, verify DB/file relationships, review reconciliation, require owner before resume. Restore test must never send mail or financial actions. Document RPO/RTO limitations and recovery steps. Snapshot alone is not independent backup. No destructive rollback without owner approval and validated recovery point.

## Release security

Private repository, secrets ignored and checked before commits, scoped credentials, synthetic test data, no production credentials available to Codex. Use dependency/security checks and address serious findings before release. Do not expose development publicly without native authentication and owner-approved routing. At v1.0 clean reinstall and owner takes exclusive control; revoke Codex VM SSH/access, temporary tokens/keys and any unneeded access. Owner manages manually initiated production releases; restoration and production activation are distinct operations.

## Stage 4 key and data boundary

See modules/EQUIPMENT.md. Preserve /etc/jasper-one/vault.key, systemd credential mapping and the equipment tables alongside the database, object store, TLS material and build. Rehearse isolated decryption and check audit continuity. Never place real configurations, keys or decrypted downloads in source, diagnostics, browser storage or screenshots.

## Foundation recovery

Preserve the PostgreSQL dump including authentication, journals and configuration ciphertext, /etc/jasper-one including secret, vault.key, TLS pair, host additions and environment, /var/lib/jasper-one including all objects, /opt/jasper-one and the systemd unit together. Keep a separate encrypted copy off the VM and its SSD, with the backup passphrase separately recoverable. A successful write or checksum alone is insufficient.

The development helper scripts/recovery-check.sh accepts capture or restore and an absolute private directory under the invoking operator's ~/jo-refine. Invoke with sudo from a trusted checkout. Capture briefly pauses the service, takes the dump and runtime archive, resumes service and creates a password-protected Restic repository inside bundle.tar. Transfer only the encrypted bundle to the independent destination. Retrieve that same copy as returned.tar and compare it before restore. Never extract an untrusted archive as root. Restore checks the Restic data, dump and archive, compares key material and TLS, restores PostgreSQL in pg_virtualenv, checks file integrity and authenticates every configuration revision. For this release it also verifies the restored journal. Zero revisions do not exercise decryption. Use the separate disposable upgrade fixture as supplemental evidence. Never restore over a running instance as a test.

Keep an independent record of the verified chain head and time with each future backup. Repeat after material changes. The one-time development rehearsal does not establish scheduled backups or test bare-metal recovery.

For routine disposable VM releases, the 2026-12-18 policy in AGENTS.md supersedes earlier backup and recovery gates. The recovery instructions above remain available on explicit request.

## Stage 8.2 Web Push and recovery

Web Push uses a server VAPID P-256 signing key at `/etc/jasper-one/push.key`, owned `root:root`, mode `600`, loaded only through systemd `LoadCredential=push.key` for `jasper-one.service` and `jasper-workflows.service`. The installer creates a raw 32-byte key only when no key exists and no subscription rows exist; otherwise a missing key stops installation with restore guidance. Never commit, log, export or display the key. Only the public VAPID key is returned to an authenticated session. `recovery-check.sh` captures `push.key`, verifies its presence, permissions and comparison, and checks synthetic subscription seal/unseal after restore without sending push. Restored subscription rows with an unreadable key are disabled as expired and require re-subscribe; never silently regenerate a key over existing subscriptions.

Push subscription endpoints and browser `p256dh`/`auth` keys are encrypted at rest with AES-GCM through the existing `vault.key` cipher, bound to the subscription UUID, account, version and field. An HMAC-SHA256 salted hash of the normalized endpoint enforces uniqueness; no endpoint, browser key, ciphertext or private VAPID material appears in logs, audit metadata, errors, exports or the UI. Endpoints must be HTTPS on port 443, pass public-address-only resolution with a bounded three-second timeout, reject mixed/private/non-public answers, and are revalidated before every send. The workflow sender pins the resolved public IP in a custom adapter with SNI and hostname verification, disables redirects and proxy environment variables, and uses a five-second attempt timeout.

Only `process_workflows` on `jasper-workflows.service` sends push in bounded batches (maximum 20 claims with a short committed lease; network work occurs outside the database transaction). Worker logs contain only safe notification IDs, kinds, priorities, status codes and bounded failure categories. Tests inject a synthetic transport and never contact a push service. Real OS push, trusted HTTPS, physical devices and outbound HTTPS to browser push services remain owner-managed Stage 10 prerequisites; no firewall, DNS or certificate change is made by Stage 8.2.

On restore, pause the timer and application writes, restore PostgreSQL, objects, `/etc/jasper-one` including `secret`, `vault.key`, TLS and `push.key`, then cancel/expire queued deliveries before resuming so old alerts are not sent. Snapshot without `push.key` fails the recovery check. If `push.key` is lost, disable affected subscriptions, require devices to register again and keep the in-app center and action center usable.

The PWA service worker caches only versioned static shell assets and removes old shell caches on activate. It never caches API responses, credentials, vault data, protected downloads, mail, provider evidence or synced photos. Unsent field drafts and bounded photo bytes live only in account-scoped IndexedDB on that browser until synced or discarded; sign-out with pending drafts asks for confirmation and clears local drafts, and account revocation cancels queued push deliveries. Browser and recovery tests use synthetic data and never send a real push.

Owner-confirmed retention and key handling (2026-12-25, U6 and Stage 8.2 O08): notifications and delivery status have no automatic purge for now; append-only audit history is kept; existing push, vault and application keys are preserved during installs and included in the independent encrypted backup outside the VM, with the recovery key held separately. Rotate keys only on explicit owner authorization.

## O08 remaining retention and logging confirmation · 2026-12-25

Live business records, file versions, settings revisions, vault data and audit history are retained without automatic purge. Permanent deletion requires an explicit owner-approved action with a reason. Notifications keep the Stage 8.2 no-purge rule until changed.

The independent encrypted backup runs daily at 02:00 business time, with a manual backup before upgrades on request. Retain 7 daily, 4 weekly and 6 monthly copies, verify integrity weekly, keep the encrypted copy outside the VM and its SSD with the recovery key separately, and never prune the last good copy. These are confirmed defaults for the Stage 9 backup implementation; the current development helper remains manual.

Operational logs stay redacted and are kept for 30 days with a size cap. The installer sets the systemd journal default to `MaxRetentionSec=30day` and `SystemMaxUse=512M`. This source default is applied on the next authorized installation; no host change was made for `0.8.0-dev.6`.

## Stage 5 boundaries
Project records contain internal business and technical details. Keep passwords, tokens and native configurations out of ordinary uploads, URL fields and notes. Only the existing protected vault can link vendor revisions to infrastructure deployments. Website exports select ordinary revisions explicitly. The operator must review their contents before release. No automatic export delivery or sensitive-content inspection.

Manual HTTPS tests require an authorized business session, CSRF, current project and website versions, the exact saved domain and per-request authorization. Only bare public DNS names are accepted. Resolve absolute A records with a bounded system resolver, reject nonpublic or mixed IPv4 answers, connect directly to one numeric address on 443 and validate TLS against the original domain. Send a single HEAD / with no credentials, cookies, proxy, redirect following, script execution or response body processing. Store timing, status, TLS version and certificate expiry or a bounded failure category. No automatic checks or IPv6 transport. The test suite uses mocks exclusively.

## Stage 5.5 sessions and recovery

Keep the existing ICU case-insensitive username index and case-sensitive Django password hashes. Secure, HttpOnly, Strict cookies, HTTPS, host validation, CSRF and the eight-hour maximum session remain in force. The login throttle uses address and canonical account buckets. Current-password checks have a separate five-failure, ten-minute limit. A server-side generation binds each login to its account. Incrementing it rejects all prior sessions on the next request, including after reactivation. A self-service password change rotates the current session, clears vault access and invalidates other sessions. Pre-upgrade sessions must sign in again.

Use the existing interactive command `sudo /opt/jasper-one/manage owner USERNAME --reset` on the dedicated VM for authorized recovery of the existing Administrator. Initial setup without --reset applies only to an empty installation. Never send passwords in chat or pass them as command arguments. Restore identities, profile UUIDs, history, secrets and encryption keys together. Check the sole Administrator before allowing access. Never create a second recovery administrator.

Customer credentials, secure customer notes and equipment backups are business data for both roles. Retain encryption, masking, scoped reauthentication and audited use. The future customer credential vault remains unimplemented. Jasper One encryption keys, recovery secrets, API tokens and Inkvoice, Gmail or DocuSeal authentication are platform secrets. Never expose them through business responses, search, logs, workflows or exports.
