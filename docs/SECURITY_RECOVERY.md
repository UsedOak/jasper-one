# Security, privacy and recovery

## Native application security

Internal owner-operated application behind owner-managed Cloudflare/routing. Native authentication and server-side authorization remain required even behind a proxy. Strong password hashing, rate limiting, secure sessions/cookies, CSRF/XSS/injection controls, access checks on every record/file/API, role-based permissions, least-privilege service accounts, safe uploads/downloads and audit. Email MFA only after mail is configured. Passkey/Face ID conflict between earlier security and later mobile approval must be resolved before implementation. Provide owner-only local recovery CLI to reset admin password with OS authorization and audit, never hidden credentials, remote bypass or unauthenticated web route. Revoke/reset sessions as appropriate. No external IdP/network provisioning by Codex. Use trusted proxy settings, restricted bind addresses/firewall assumptions and documented owner prerequisites.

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
