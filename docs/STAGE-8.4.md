# Stage 8.4 · Credential vault — technical plan

> Historical plan. [Dev.17](STAGE-8-FINAL.md) sets the final credential access and expiry audience. [Dev.16](STAGE-8-OWNER-16.md) supersedes the original rules for Administrator justification, access to reporting and settings, and the vault unlock window.

**December 26 verification note.** The installation row below records the earlier handoff. The VM's installed VERSION file now reads `0.8.0-dev.14`. This identifies files on disk only. See [Stage 8 remediation](STAGE-8-REMEDIATION.md) for the separate local revision.

**Status:** Complete on source · 2026-12-25 · `0.8.0-dev.14`. Chunks 1–3 (backend credential vault, vault screen, expiry reminders and closeout) are implemented. Installation remains the owner's separate step. The credential vault is an encrypted, customer-linked business records module for both operating roles. It stays separate from the Stage 4 equipment configuration vault and the Stage 7 provider setup. See the [development handoff](DEVELOPMENT.md#current-development-handoff) for checks and carryovers.

**Read with:** [Roadmap](ROADMAP.md), [architecture](ARCHITECTURE.md), [decisions](DECISIONS.md), [security and recovery](SECURITY_RECOVERY.md), [business modules](modules/BUSINESS_MODULES.md) and the [development handoff](DEVELOPMENT.md#current-development-handoff).

## 1. Scope and boundaries

Stage 8.4 adds an internal encrypted credential vault for customer credentials. Each entry links to one customer and optionally to that customer's site, project and equipment. Entry contents use flexible fields with kinds `username`, `password`, `secret`, `url`, `note` and `billing`. Billing references must be masked (last up to four digits with a mask or the word "ending"); full card or bank numbers are rejected.

Out of scope for Stage 8.4, with no implied authority:

- Customer accounts, customer portal access, credential intake in Service forms or public links.
- Equipment configuration archives (Stage 4) and provider setup (Stage 7) stay separate.
- Native password generation, browser extension, offline secret cache, credential sharing outside the internal roles, key rotation, vault search indexing, or automatic external credential use.
- Production activation, live provider calls, real push, key changes or host changes.

Preserve all existing data, provider links, keys, workflow revisions, settings revisions, audit history, Stage 7/7.5/8.1/8.2/8.3 evidence and the untracked owner directive.

## 2. Carryovers to Stage 10

| Carryover | Current status | Destination | Rule |
|---|---|---|---|
| Physical iPhone, iPad and desktop checks | Unverified. Browser viewport checks validate layout only. | Stage 10 qualification | Record physical checks separately. |
| Physical copy and paste, touch selection and on-screen keyboard | Unverified. Clipboard API behavior differs by browser and permission. | Stage 10 qualification | Do not claim physical copy or device behavior from automated checks. |
| Real key rotation and independent backup restore | Not performed. Synthetic key-recovery tests replace and restore the same key bytes in isolation. | Stage 10 / owner | Rotation requires explicit owner authorization; backup must include the vault key. |
| Trusted HTTPS and live provider qualification | Unverified. | Stage 10 qualification | No provider call or certificate change in Stage 8.4. |
| Owner acceptance of credential vault policy choices | Provisional choices recorded in [decisions](DECISIONS.md#stage-84-credential-vault-implementation-choices--2026-12-25). | Owner review | Confirm or revise before production. |

## 3. Implementation plan

### 3.1 Chunk 1 · Backend credential vault (implemented on source · `0.8.0-dev.12`)

- Add the `credentials` Django app with `Entry` and append-only `Event` models. `Entry` stores customer, optional site, project and equipment links, optional expiry date, archived state, version, key version and an AES-256-GCM envelope. Title, category and flexible field labels and values live only inside the encrypted envelope.
- Use the preserved 32-byte `/etc/jasper-one/vault.key` through `CREDENTIALS_DIRECTORY` with a separate envelope version `v1` and authenticated context binding the entry UUID, entry version and key version. Missing, invalid or unsupported keys fail closed with 503. Wrong keys and tampered ciphertext fail closed with 422. No new key file, installer change or host change is added.
- Add `POST /api/credentials` actions `unlock`, `lock`, `list`, `draft`, `reveal`, `create`, `edit`, `archive` and `restore`, plus read-only `GET /api/credentials/options?customer=`. Both operating roles use `BusinessAccess`; anonymous callers receive 403.
- Recent password verification grants the active business session access for 180 seconds. Five failures in ten minutes block further attempts with 429. A password change clears the grant. Every request is strictly version-checked for edits, archive and restore.
- Validate customer ownership of the chosen site, project and equipment. Reject creation under archived or Do Not Engage customers and edits of archived entries. Customer merges move entries and keep ciphertext valid. Unknown fields, bad dates, oversized values, invalid kinds and unmasked billing references return 400.
- Mask every field in list and draft-independent responses. `reveal` with mode `view` or `copy` returns one field value and writes an audit event without the value, label or title. Billing reveal returns only the stored masked reference. Lifecycle actions create safe business events with version and field count only. Unlock, denial, reveal, copy, lock and verification failures write audit rows without business events.
- Add the `credentials` runtime grants, `credentials` test app registration, request body limit, migration, ledger projection, customer merge transfer, and focused backend tests covering access, rate limits, expiry, masking, reveal/copy audit, ownership, stale writes, merge, key recovery, fail-closed errors, search/export exclusion and options.
- Add the module plan and provisional choices. Update architecture, security/recovery, roadmap, business module note, decisions, changelog, development handoff and version.

### 3.2 Chunk 2 · Credential vault screen (implemented on source · `0.8.0-dev.13`)

- Add the `/vault` route, **Vault** navigation entry, favorite and start-page destination. Locked state shows recent password confirmation, rate-limit or error messages and the three-minute grant. Unlocked state shows a countdown, explicit lock action and automatic lock with state clearing.
- Show visual credential cards with customer, site, project and equipment links, category, expiry label and masked field rows. Provide controlled Reveal and Copy actions with short-lived inline state, masked billing-only rows, create and edit forms with flexible fields, archive and restore, show-archived toggle, loading, empty, error and retry states.
- Use the shared customer relationship picker and customer-scoped options for site, project and equipment. Keep values in component memory only; clear password inputs and secret state after use and on lock or unmount. No vault values in URLs, local storage, session storage or service-worker caches. Hide vault content in print styles.
- Keep controls keyboard accessible and at least 44 px, across 320, 390, 768 and 1440 px widths and light and dark themes. Add focused browser tests for unlock, create, mask, reveal, copy, lock, exclusion from storage/cache/URL and responsive/accessibility checks. Update the Development Center card and documentation.
- Runtime browser checks exposed a missing `updated` grant on `credentials_entry`; edits, archive and restore now save explicit mutable fields and `scripts/runtime.sql` allows `updated`.

### 3.3 Chunk 3 · Expiry reminders and closeout (implemented on source · `0.8.0-dev.14`)

- Add the `vault_expiry` notification kind and `credential` source type with a migration, safe kind label, `/vault` target path and source resolution. Add the bounded expiry pass to the existing notification pass called by `process_workflows`; emit one 30-day advance reminder and one expired notice per entry and expiry date to active operating accounts. Notifications contain only the customer name and expiry date, never titles, categories, labels or values.
- Resolve open credential notifications when an entry is archived or its expiry date changes, and when a customer becomes restricted. Personal notification preferences keep push off by default; `vault_expiry` maps to the existing reminders category, so push follows existing personal settings. No module-specific scheduler is added.
- Extend runtime access verification, upgrade fixture checks and exclusion checks (search, suggestions, activity/events, exports, notifications, logs and browser caches) with synthetic vault markers. Run focused and full regression checks, add the Stage 8.4 closeout table, docs and version. Installation remains the owner's separate step.

## 4. Requirement checklist

Status values: **Planned** means specified and not implemented. Do not mark implemented until source checks run; do not claim installed or physical verification.

| ID | Roadmap requirement | Planned implementation | Status |
|---|---|---|---|
| 8.4-01 | Keep customer credentials separate from equipment configuration archives and provider setup. | New `credentials` app and tables with independent envelope context and routes; no reuse of equipment or integration tables. | Implemented on source · chunk 1 |
| 8.4-02 | Flexible fields and masked billing references only. | Allowlisted field kinds, bounded flexible fields, strict masked billing validation; full card or bank numbers rejected. | Implemented on source · chunk 1 |
| 8.4-03 | Link to customer, site, project and asset with ownership checks. | Required customer, optional customer-owned site, project and equipment; ownership validation, cross-customer rejection and merge transfer. | Implemented on source · chunk 1 |
| 8.4-04 | Established authenticated encryption and protected versioned keys. | AES-256-GCM with `v1` envelope, key version, authenticated context, fail-closed missing/corrupt key handling and synthetic key-recovery test. | Implemented on source · chunk 1 |
| 8.4-05 | Recent reauthentication, auto-lock, masking and access tests. | 180-second password grant, five failures per ten minutes, explicit lock, password-change clearing, server expiry check and both roles; screen countdown, auto-lock and state clearing. | Implemented on source · chunks 1–2 |
| 8.4-06 | Controlled reveal and copy, audit without values. | Per-field reveal and copy modes with audit rows containing only mode and kind; lifecycle business events contain version and field count only. | Implemented on source · chunk 1 |
| 8.4-07 | Expiry reminders. | Entry expiry date and labels; shared notification pass emits bounded 30-day and expired notices with source resolution, safe customer/date subjects and reminder-category preference mapping. | Implemented on source · chunk 3 |
| 8.4-08 | Test secret exclusion from logs, search, events, notifications, exports and browser caches. | Backend exclusion tests in chunk 1; browser storage/cache/accessibility tests in chunk 2; notification, notification log, closeout and runtime grant checks in chunk 3. | Implemented on source · chunks 1–3 |

## 5. Definition of done

- Every checklist row is implemented and covered by recorded checks, or has an explicit unresolved decision with no false claim.
- Existing data, provider links, keys, workflow revisions, settings revisions, audit entries, notifications, Stage 7–8.3 evidence and the untracked owner directive are unchanged by tests.
- No credential title, label, value or masked billing reference leakage enters logs, audit metadata, business events, search, suggestions, notifications, exports or browser caches. Vault data remains absent from search because credentials are not registered as a searchable provider.
- Focused backend tests cover access, limits, masking, reveal/copy audit, ownership, merges, key recovery, verification failures and exclusions. Browser tests cover responsive layouts, keyboard/touch targets and storage/cache exclusion.
- Handoff records exact commands and results, installed state and carryovers. Installation, key changes, provider calls and production activation remain separately authorized.

## 6. Closeout verification

Recorded on source on 2026-12-25 for `0.8.0-dev.14`, before any owner-run installation.

| Check | Command | Result |
|---|---|---|
| Focused backend | `PGPORT=55999 pg_virtualenv -v 18` `credentials notifications` tests | 48 tests passed (`OK`, 17.507 s); earlier `credentials core.test_accounts` 10 tests passed (`OK`, 11.632 s) |
| Frontend build | `npm --prefix frontend run build` | passed (tsc and Vite; existing bundle-size warning only) |
| Browser credential checks | Chromium `PGPORT=55997 pg_virtualenv -v 18 bash scripts/browser.sh credentials.spec.ts` | 2 tests passed (8.5 s) |
| Full backend | `PGPORT=56015 pg_virtualenv -v 18 bash scripts/test.sh` | 316 tests passed (`OK`, 249.095 s); included `makemigrations --check --dry-run` reporting `No changes detected` |
| Full Chromium | `PGPORT=56011 pg_virtualenv -v 18 bash scripts/browser.sh` | 86 passed, 6 skipped (5.9 m); audit ledger verified (586 entries) |
| Runtime access | `PGPORT=56000 pg_virtualenv -v 18 bash scripts/verify-access.sh "$PWD" "$PWD/.venv/bin/python"` | passed; includes credential create, masked list, reveal, edit, archive, restore and lock under runtime grants |
| Upgrade fixture | `PGPORT=56016 pg_virtualenv -v 18 bash scripts/test-service-upgrade.sh` | passed; Stage 6, Stage 7 and Stage 8.2 data preserved |
| Migration and static checks | `makemigrations --check --dry-run`; `ruff check` and `ruff format --check` on `backend/credentials` and the new notifications migration; `bash -n scripts/verify-access.sh scripts/browser.sh`; `git diff --check`; `python3 logs/stage7/scan.py` | passed; `No changes detected` |
| Secret exclusion | `credentials` tests and browser checks | no vault title, label, value or masked billing marker in search, suggestions, handover preview, internal ZIP, notification subjects, notification list, notification logs, audit metadata, browser URL, local storage, session storage or Cache Storage; API responses remain `no-store` |
| Installed state | none | VM remains on installed `0.8.0-dev.11` from `fb5e8ed9c107a7a651277adc8179bf156dc7bf89`; no install, migration, key change, provider call or host change |
