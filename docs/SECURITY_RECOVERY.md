# Security, privacy and recovery

## Native application security

Internal multi-user application behind owner-managed Cloudflare/routing. Native authentication and server-side authorization remain required even behind a proxy. Strong password hashing, rate limiting, secure sessions/cookies, CSRF/XSS/injection controls, access checks on every record/file/API, role-based permissions, least-privilege service accounts, safe uploads/downloads and audit. Email MFA only after mail is configured. Passkey/Face ID conflict between earlier security and later mobile approval must be resolved before implementation. Provide owner-only local recovery CLI to reset admin password with OS authorization and audit, never hidden credentials, remote bypass or unauthenticated web route. Revoke/reset sessions as appropriate. No external IdP/network provisioning by Codex. Use trusted proxy settings, restricted bind addresses/firewall assumptions and documented owner prerequisites.

## Secrets and sensitive storage

Encrypt vault credentials and sensitive configuration archives using established authenticated cryptographic libraries, unique nonces and key versioning; separate runtime secrets from repository, restrictive filesystem permissions, documented key rotation/recovery. Require authorization and recent reauthentication for sensitive reveal/export; auto-lock, masking and audited copy/reveal/download events without secret values. Never place plaintext in URLs, logs, notifications, telemetry, search, service-worker caches or generated fixtures. Do not store full card/bank credentials. No production/customer secrets or actual client configs in dev, GitHub or Codex. Secure file paths, prevent traversal and symlink escapes, sanitize metadata, validate content types and sandbox previews; no antivirus/OCR subsystem. Avoid unsafe auto-opening QR payloads. Public-site monitoring restricts private egress and SSRF.

## Audit and accountability

Append-only business audit records: actor, timestamp, context, action, before/after safe metadata, reason for every override, integration/event correlation. Ordinary operators cannot edit/delete audit history. Protect audit and include in backup; redact secrets; document threat model and limitations (local root/DB owner can tamper unless external tamper-evidence exists; do not claim absolute immutability). Preserve archive/tombstone history, configurable retention with explicit owner policy. Do not silently overwrite evidence. Avoid destructive deletes by default; controlled trash/restore and permanent deletion workflow where authorized.

## Backup / restore

Two complementary mechanisms: owner-controlled application-consistent full VM backup, and encrypted application-native Restic backup outside the dedicated VM/SSD. Configurable daily schedule with weekly/monthly retention, manual and pre-upgrade backups. Native backup includes coordinated DB snapshot, consistent file objects/versions, configuration, mappings/cutoff/events/audit, version manifest and securely handled encryption material. Separate protected recovery keys; do not leave only copy inside VM. Verify checksum/integrity, record results, test restores to isolated compatible environment, surface failure/overdue status and storage usage. Offsite copy recommended if owner enables; no external live-storage requirement.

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

## Stage 5 boundaries
Project records contain internal business and technical details. Keep passwords, tokens and native configurations out of ordinary uploads, URL fields and notes. Only the existing protected vault can link vendor revisions to infrastructure deployments. Website exports select ordinary revisions explicitly. The operator must review their contents before release. No automatic export delivery or sensitive-content inspection.

Manual HTTPS tests require an authorized business session, CSRF, current project and website versions, the exact saved domain and per-request authorization. Only bare public DNS names are accepted. Resolve absolute A records with a bounded system resolver, reject nonpublic or mixed IPv4 answers, connect directly to one numeric address on 443 and validate TLS against the original domain. Send a single HEAD / with no credentials, cookies, proxy, redirect following, script execution or response body processing. Store timing, status, TLS version and certificate expiry or a bounded failure category. No automatic checks or IPv6 transport. The test suite uses mocks exclusively.

## Stage 5.5 sessions and recovery

Keep the existing ICU case-insensitive username index and case-sensitive Django password hashes. Secure, HttpOnly, Strict cookies, HTTPS, host validation, CSRF and the eight-hour maximum session remain in force. The login throttle uses address and canonical account buckets. Current-password checks have a separate five-failure, ten-minute limit. A server-side generation binds each login to its account. Incrementing it rejects all prior sessions on the next request, including after reactivation. A self-service password change rotates the current session, clears vault access and invalidates other sessions. Pre-upgrade sessions must sign in again.

Use the existing interactive command `sudo /opt/jasper-one/manage owner USERNAME --reset` on the dedicated VM for authorized recovery of the existing Administrator. Initial setup without --reset applies only to an empty installation. Never send passwords in chat or pass them as command arguments. Restore identities, profile UUIDs, history, secrets and encryption keys together. Check the sole Administrator before allowing access. Never create a second recovery administrator.

Customer credentials, secure customer notes and equipment backups are business data for both roles. Retain encryption, masking, scoped reauthentication and audited use. The future customer credential vault remains unimplemented. Jasper One encryption keys, recovery secrets, API tokens and Inkvoice, Gmail or DocuSeal authentication are platform secrets. Never expose them through business responses, search, logs, workflows or exports.
