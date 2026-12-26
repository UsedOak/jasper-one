# Stage 8.2 · Action center, notifications and field work — technical plan

> Historical plan. [Dev.16](STAGE-8-OWNER-16.md) supersedes the original rules for Administrator justification, access to reporting and settings, and the vault unlock window.

**Status:** Chunks 1–7 implemented and source-verified; installed and verified on the development VM · 2026-12-25 · `0.8.0-dev.5` from source `1c58b620d156215fab7711f95358742713ca85d1` (previous baseline `0.8.0-dev.3` from source `cc845b9`). Chunk 1 adds the action center, required alerts, urgent banner and reasoned override. Chunk 2 adds the validated personal dashboard layout, widget order and visibility, density, favorites and expanded landing choices. Chunk 3 adds the notification center models, personal list/summary/action endpoints, `/notifications` screen and the Notifications destination, favorite and landing option. Chunk 4 adds strictly validated personal notification preferences (`GET/POST /api/notifications/preferences`, `/notifications/settings`), owner-confirmed defaults (U1–U4, 2026-12-25), quiet-hours evaluation with business-timezone DST handling, workflow `notify` ready/reminder/overdue generation, manual Service follow-up opt-in notices, escalation notices, holds/deadline/revision/no-flood handling and queued per-device push delivery gating. Chunk 5 adds root-only `push.key` installer/systemd credential handling, pinned `pywebpush` dependencies, encrypted subscription/device API (`GET/POST /api/notifications/subscriptions`) and settings device panel, the bounded delivery worker with endpoint validation/pinning, retries, expiry, revocation and synthetic transport tests. Chunk 6 adds the installable PWA shell (manifest, local icons, versioned static-shell-only service worker, update notice, badges, install guidance), account-scoped IndexedDB quick Service note and photo drafts with conflict review and sign-out cleanup, request-key idempotent field notes (`service.0005`), upload/attach revision metadata and active-order revision links, QR field shortcut and permission fallback, internal Share and print styles, notification focus deep links and service worker push handlers, with backend and browser offline/cache/security tests. No live provider call or real OS push was made for Stage 8.2; the existing push key was preserved and no push key was generated during installation. Chunk 7 completed source hardening and closeout on 2026-12-25 as `0.8.0-dev.5`: full backend, migration drift, access, upgrade, build, lint, shell, diff and full Chromium/WebKit suites passed; documentation and carryovers were updated. WebKit host libraries are installed on the development VM and WebKit browser checks pass. The owner authorized installation from commit `1c58b620d156215fab7711f95358742713ca85d1`; `bash install.sh --development 192.168.0.140 1c58b620d156215fab7711f95358742713ca85d1` installed `0.8.0-dev.5` with only additive `service.0005_event_request_key`, and bounded checks verified version, build SHA, `{"ready": true}`, active/enabled app and timer, clean migration check, `push.key` permissions and timestamp, preserved keys/data, 342 audit entries and no notification/override/subscription/delivery rows. Physical iPhone/iPad/desktop checks, real OS push, trusted HTTPS and owner acceptance remain Stage 10/owner items. The owner confirmed U1–U13 and the Stage 8.2 parts of O08 on 2026-12-25. The installed runtime defaults already matched the confirmed values; this record does not install a new build.

**Read with:** [Roadmap](ROADMAP.md), [architecture](ARCHITECTURE.md), [accounts and permissions](modules/ACCOUNTS.md), [workflows](modules/WORKFLOWS.md), [Service](modules/SERVICE.md), [Equipment](modules/EQUIPMENT.md), [design system](DESIGN_SYSTEM.md), [decisions](DECISIONS.md), [security and recovery](SECURITY_RECOVERY.md) and the [development handoff](DEVELOPMENT.md#current-development-handoff).

This plan is written in chunks. Each chunk is a reviewable part of one Stage 8.2 increment:

1. Scope, boundaries, carryovers and gaps.
2. Permissions, privacy and audit.
3. Action center, urgent banners and dashboard preferences.
4. Notification center and stored data.
5. Preferences, reminders, quiet hours and escalation.
6. Push subscriptions, delivery worker and Web Push contract.
7. PWA shell, offline drafts, conflict handling and field work.
8. API and screen summary.
9. Migrations, installer, jobs, failure cases and recovery.
10. Test and verification plan.
11. Requirement checklist.
12. Owner-confirmed Stage 8.2 choices.
13. Implementation chunks and definition of done.

## 1. Scope, boundaries and carryovers

Stage 8.2 has three connected parts:

1. **Action center.** Order Overview around urgent and overdue obligations, opportunities, active project work, upcoming commitments and secondary health. Separate actionable work from waiting and blocked work. Keep required urgent banners until the source is verified resolved or an operator records a permitted reason to override the banner.
2. **Notifications.** Add a searchable personal notification center, per-user settings, multi-device Web Push, priorities, configurable reminders, quiet hours, privacy and escalation delivery. Distinguish queued, sent, failed, read and resolved. Reading or dismissing a notification never completes work.
3. **Field work.** Make the installed PWA usable on iPhone, iPad and desktop for navigation, badges, deep links, quick Service notes, camera uploads, external QR lookup and assignment, sharing and printing. Add visible draft and sync state, stale-draft conflict resolution, and strict exclusion of secrets and protected downloads from offline caches.

Out of scope for this increment, with no implied authority:

- **Stage 8.3:** global record search redesign, saved searches, reporting center, BI metrics, PDF/spreadsheet/ZIP exports and portability packages. Stage 8.2 adds search only inside a user's own notification center.
- **Stage 8.4:** customer credential vault, credential reveal and expiry features.
- **Email or Gmail notifications:** no new email sender, mailbox mutation, Gmail draft or SMTP service. Gmail owns correspondence and remains gated.
- **Provider writes and live qualification:** no Inkvoice, DocuSeal, Gmail, DNS, hosting or preview write. No live provider call.
- **New scheduler:** no second timer or module scheduler. The existing `jasper-workflows.timer` and `process_workflows` command run notification work in bounded batches.
- **Paid push service or external account:** Web Push uses the browser vendor's standard push service through the endpoint supplied by the browser. No paid messaging service, external account or analytics service is added.
- **Native mobile app or full offline replication:** the existing responsive React PWA remains the single client. Offline support is limited to app shell and explicitly created field drafts. No customer data directory, full record cache or background database replication.
- **Passkeys, biometric login or MFA changes:** Stage 5.5 password/session rules stay in force. O01 remains open.
- **Customer portal or customer-facing reports:** no customer login, public status page, customer-facing installation report or customer-facing service report. Existing internal Forms printing stays internal.
- **QR generation or label printing:** external QR identifiers only. No QR creation or label printing subsystem.
- **Production activation:** no production cutover, real DNS/hosting or production data.

Carryovers that stay unverified:

| Carryover | Current status | Destination | Rule |
|---|---|---|---|
| Physical iPhone PWA, iPad and desktop checks | Unverified. Existing checks used browser viewports. | Stage 10 qualification and owner review | Browser emulation does not prove iOS standalone install, real camera, OS push delivery, badges or share sheet behavior. |
| Real OS Web Push through Apple, Google, Mozilla or Microsoft push services | Unverified. Development VM uses a self-signed LAN certificate. | Stage 10 qualification after trusted HTTPS and owner network approval | Tests use a synthetic push endpoint. No test claims a real device receipt. |
| Trusted HTTPS origin for PWA install and service worker | Development uses self-signed LAN HTTPS. Browsers require a trusted secure context for service workers and push on devices. | Owner-managed routing/TLS before physical qualification | No DNS, Cloudflare or certificate change in Stage 8.2. Show the prerequisite in the UI and handoff. |
| WebKit browser checks | Verified on the development VM after host libraries were installed. | No source carryover; physical devices remain Stage 10 | Record the actual WebKit result in the chunk 7 handoff. WebKit emulation is not physical iPhone/iPad evidence. |
| Live provider operations, mailbox work and provider writes | Not built or not authorized. | Stage 10 or later explicit owner direction | Notifications never become provider evidence or authorization. |
| Real owner reminder defaults, quiet hours, retention and escalation targets | Confirmed by the owner on 2026-12-25 (U1–U6 and Stage 8.2 O08). | Applied as confirmed defaults; remaining O08 items were confirmed on 2026-12-25 (see decisions) | Use the confirmed values; do not invent business policy. |

Preserve all Stage 7, 7.5 and 8.1 records and evidence, including JO7-02, JO7-16, the data and evidence from installed `0.8.0-dev.3`, existing workflow revisions, provider fixtures, Workflow `escalated` rows, settings revisions and audit entries. Do not backfill notifications for past events.

## 2. Current behavior and gaps

| Requirement area | Current code | Gap |
|---|---|---|
| Overview and action center | `backend/foundation/overview.py` returns project workflow `urgent`, `ready` and `waiting` lists, website verification attention and Service attention. `frontend/src/Overview.tsx` renders Action required, pipeline, projects, relationships and recent activity. | Overview is not ordered as an action center. Waiting and blocked items are mixed into summary cards. No unified required-alert projection or app-wide urgent banner. No server-issued alert override. |
| Deep links and next action | Workflow `task_data` returns `nextAction` with permission checks. Overview uses direct links. | Deep links are inconsistent across alerts, Service attention, website attention and notifications. Notification links need server permission checks at read time and click time. |
| Urgent banner | No persistent urgent banner. Urgent work is shown only on the Overview route. | No banner across routes. No rule for keeping it until verified resolution or a reasoned override. No stored override history. |
| Dashboard layout and favorites | Account has fixed `theme`, `landing` and `activity` columns in `backend/core/models.py`. Profile can choose only seven landing routes. | No widget order, visibility, density, favorite pages or new landing routes. No server validation for personal layout data. |
| Notification center | No notification model, API, screen or search. Account has a reserved `notifications` JSON field that is unused. | No personal inbox, search, filters, read state, dismissal, resolution, delivery status or tests. |
| Workflow notification preference | `notify` is stored on each workflow outcome. Stage 8.1 labels it as not delivered. | No delivery. Normal task notifications and reminders are not wired to the flag. |
| Reminders and quiet hours | No reminder scheduler or preferences. | No per-user reminder offsets, quiet-hour evaluation, priority filtering, business-timezone handling or DST tests. |
| Escalation delivery | Stage 8.1 stores escalation policy, fires once per task, sets `Task.escalated` and logs `workflow.escalated`. It sends nothing. | No recipient rule, no notification row, no push delivery and no UI to configure or inspect delivery. |
| Priority levels | Shared `Critical`, `High`, `Standard` and `Informational` values exist in `workflows.rules.PRIORITIES` and Service. | Notifications do not apply or display these priorities. Urgent state is not defined consistently. |
| Web Push and devices | No manifest, service worker, icons, VAPID key, push dependency, subscription storage or delivery worker. | No browser permission flow, multi-device management, encrypted subscription storage, endpoint validation, retries or revocation handling. |
| PWA install, badge and deep links | `frontend/index.html` is minimal. No manifest, service worker, app icons or Badging API use. | Not installable as a PWA. No OS badge, push click handling, offline shell, update notice or iOS install instructions. |
| Offline drafts and sync | The app shows a simple browser `offline` banner in `frontend/src/main.tsx`. Requests fail with a generic retry message. | No local draft storage, queue, sync state, retry, discard, conflict review or account-scoped cleanup. |
| Quick Service notes | Service note action appends a Service Event with a nonblank reason up to 1000 characters. It has no client request key. | No fast field sheet. Retry can duplicate a note if a response is lost. No stale-version conflict screen. |
| Camera uploads | File upload has a nonce-based idempotency key and server inspection. Service intake can hold synthetic attachments. | No phone camera capture flow tied to Service field work. No offline photo draft. No visible upload/sync state. |
| External QR lookup and assignment | `frontend/src/Codes.tsx` supports camera, imported image and manual text; it checks a code and assigns, reassigns or retires through equipment APIs. | Flow is not tuned as a field-first PWA screen or deep link. No explicit offline refusal screen or physical-device evidence. |
| Sharing and printing | Files and Forms have existing download and print paths. No general share control. | No installed-PWA share action or print stylesheet for internal record views. Must keep customer-facing service/installation reports prohibited. |
| Offline security | Service worker is absent, so no cache policy exists yet. Server sets `Cache-Control: no-store` except the immutable brand logo. | Need explicit rule and tests that API responses, credentials, vault data and protected downloads never enter offline caches. |
| Audit and recovery | All domain changes use append-only logs or the shared ledger. Backup runbook covers DB, objects, settings, keys and audit head. | No notification audit projection, push key handling, delivery cleanup on logout/account change, or restore rule for queued deliveries. |

## 3. Permissions, privacy and audit

| Area | Who may read | Who may change | Guard |
|---|---|---|---|
| Action center, required alerts and source projection | Both roles through `BusinessAccess`. | Derived from source state. | Server computes urgency, timing and permitted next action. Clients do not infer or supply urgency or targets. |
| Alert override | Both roles through `BusinessAccess`. | Both roles may record a reasoned override for a business alert. | Reason is required and audited. Override hides only the current banner condition. It never completes, cancels or edits the source task, record or evidence. |
| Notification center and search | Signed-in account only through `PersonalAccess`. | Owner marks own notifications read or dismissed. | Queries always filter by the signed-in account. No Administrator view of another user's notification content. No user action can set `resolved`. |
| Reminder, priority and quiet-hour preferences | Signed-in account only. | Signed-in account only, with version check. | Stored on the personal account record or validated personal settings. Never stored in Business Settings. |
| Push subscriptions and devices | Signed-in account only. | Signed-in account registers, renames or removes its own devices. | Endpoint and browser keys are encrypted. Server binds subscription to the current account generation. Test push sends only to the caller's own devices. |
| Notification generation and delivery | System worker, with initiating actor recorded when known. | System only. | Server-owned allowlist of kinds, server-issued targets and priority. No client-supplied recipient, priority, title or URL. |
| Administrator account controls | Administrator through `Administration`. | Administrator through existing account operations. | Reset, require password change, revoke sessions, disable and retire cancel the target account's subscriptions and queued deliveries. Admin responses never show endpoint, keys or private notification text. |
| Push signing key and transport | Neither business role reads the private key. | Installer creates it once; owner backup controls it. | Root-only systemd credential. Only public VAPID key is sent to an authenticated browser. No secret in Git, logs, exports or chat. |
| Platform diagnostics | Administrator only. | Stage 9 platform tools, not a new Stage 8.2 admin screen. | Stage 8.2 shows delivery failure categories to the device owner. No raw provider errors or endpoints in logs. |

Rules:

- All business and personal API calls need an active session, CSRF token and `Cache-Control: no-store`. Writes fail for retired, disabled or password-change-required accounts under existing policy.
- Notification recipients are active accounts that can operate the business. A forced password-change account receives no push until it completes the change. Role changes, disable, retire, password reset, session revocation and sign-out cancel affected queued deliveries.
- **Minimize content.** Notifications store a server-generated safe subject from existing record/task fields (title or reference), source identifiers and state. They never store raw email bodies, internal notes, provider evidence, credentials, vault data, full customer contact details or file contents. Push payloads contain only an opaque notification ID, a short kind code and a priority code.
- **Recheck permission.** Every notification read, search result and click target rechecks current account policy and record restrictions. If a customer is restricted, a record is archived or access is gone, the center hides the link and explains why. It does not expose stale restricted details.
- **Audit without content.** Use a protected append-only `NotificationLog` row and the shared ledger for queued, sent, failed, read, dismissed, resolved, override, preference and subscription changes. Ledger metadata carries only IDs, kind codes, priority, status codes, timestamps, actor linkage and a MAC/digest. It never carries note text, task subject, email text, endpoint, browser key, push payload or reason. Protected reasons for alert overrides stay in the protected source row, with a MAC in the business replay where needed.
- **No authority change.** Reading, dismissing, overriding a banner, sending a test push or changing quiet hours cannot satisfy provider proof, complete a workflow action or change Service approval, billing or closeout. Only the existing source transition can resolve the obligation.

## 4. Action center, urgent banners and dashboard preferences

### 4.1 Required alert projection

Add one server projection used by the app shell, Overview and notification links. It combines existing sources and removes duplicates:

- Open workflow tasks (including Service follow-up tasks) that are urgent: priority `Critical`, deadline passed/overdue, or escalation already fired. Holds do not hide a required urgent banner; the banner says the work is blocked or held.
- Existing Website verification attention items that block release or require refresh.
- Existing Service attention items (Critical active tickets or due follow-ups), de-duplicated against the same Task where a follow-up is already a task.

An alert has a stable opaque key, a source type and UUID, a server-generated summary, urgency reason, timing, current hold/waiting reason, a server-issued permitted `nextAction` and a condition fingerprint. The fingerprint includes the source ID, condition type, source version, deadline and escalation marker. Closed, skipped or cancelled tasks and closed/resolved/archived sources leave the projection. A restricted or archived customer keeps an existing obligation visible as a restriction with no active mutation link.

### 4.2 Persistent banner and override

- Show required alerts in one app-wide banner at the top of the workspace content, below the offline banner and above route content. It stays across routes, including phone-sized screens, until the source is resolved or a reasoned override exists for the current fingerprint.
- The banner has a clear reason, the source reference/title, a link to the next permitted action and an **Override alert** button. Override opens a focused dialog with a required reason (maximum 500 characters), explains that the task remains open, and confirms only after save. Use a native dialog with focus trap, Escape close and focus return.
- Store one append-only `AlertOverride` row per source fingerprint and reason. The current override hides the banner only while the fingerprint matches. If priority, deadline, escalation or source state changes in a way that creates a new urgent condition, the old override no longer matches and the banner returns. A new override needs a new reason.
- Verified source resolution clears the banner automatically. An override never writes to Task, Service, Project or provider evidence and never acts as completion. Blank reasons fail with a field error and no row.
- Include a small server-issued count in the top bar/navigation. Do not show the full list in a tooltip or client-generated modal.

### 4.3 Overview order

Reorganize Overview and its API response around operational priority:

1. **Required alerts and action required.** Urgent/overdue obligations and blockers first. Separate **Actionable now** (operator can act) from **Waiting** (customer, external provider, prerequisite) and **Blocked/Held** (manual hold, automatic evidence hold, restriction). Each row shows why, timing, priority and the permitted next action link or blocked explanation.
2. **Opportunities.** Open pipeline count, estimated USD value, stage links, due follow-ups and scheduled follow-ups. Lead with today's/overdue follow-ups before stage counts.
3. **Active project work.** Late/due milestones, active projects, ready project actions and blocked/waiting reasons. Do not present waiting work as ready.
4. **Upcoming commitments.** Next milestones, future follow-ups and upcoming deadlines. Keep separate from overdue work.
5. **Secondary health and context.** Relationships, equipment/warranty count, recent activity and compact file/storage context. Administrator-only diagnostics stay in **Admin**/System details and are omitted for Power Users, matching existing projection rules.

Keep existing quick actions and `/api/search` command center. Do not duplicate every list on the page; use bounded summaries and deep links to filtered views. On mobile, stack in reading order with touch targets of at least 44 px.

### 4.4 Dashboard layout, density, landing page and favorites

- Extend personal preferences in **Your profile** and Overview with a validated `dashboard` object on the account:
  - `widgets`: order and visible state for allowlisted widgets `actions`, `opportunities`, `projects`, `upcoming`, `relationships`, `activity`.
  - `density`: `comfortable` or `compact`.
  - `favorites`: up to eight allowlisted app destinations (`/`, `/customers`, `/opportunities`, `/projects`, `/service`, `/equipment`, `/files`, `/forms`, `/business`, `/business/settings`, `/notifications`), each with a server-recognized key/label. No arbitrary URLs or client HTML.
- `actions` and the required-alert banner cannot be hidden. Other widgets may be hidden or reordered with accessible **Move up** / **Move down** controls and touch-safe handles. Density changes spacing and table density, never hides alerts or required actions.
- Extend landing-page choices in Profile to allowed top-level destinations, including Service, Business settings and Notifications. Keep the existing `landing` column and validate the allowlist on save.
- Persist changes through the existing personal profile path with account version check, CSRF and a new version. Invalid widget, duplicate/missing sections, unknown favorite or stale version returns 400/409 with no change. Record a safe personal/account event; no layout values in business replay metadata.
- Defaults preserve the current Overview order and comfortable density, so existing accounts see no surprise layout change.

## 5. Notification center and stored data

### 5.1 New app and records

Add a dedicated Django app `notifications` with additive migrations. It owns personal inbox rows, push subscriptions, delivery attempts, alert overrides and protected notification logs. Keep action-center projections in the existing overview/workflow/Service modules and render them through shared server functions.

1. **`Notification`** — one row per recipient for one source event. Fields: UUID; account FK (`PROTECT`); allowlisted `kind`; priority copied from the source (`Critical`, `High`, `Standard`, `Informational`); source type and UUID; safe subject (maximum 160 characters, from task title or record title/reference only); record reference (maximum 32 characters); server-generated internal target path (maximum 200 characters); optional task/record version; `dedupe_key` (maximum 240 characters); created UTC time; `read_at`; `dismissed_at`; `resolved_at`; `resolution` allowlist; version. Unique on `(account, dedupe_key)`.
2. **`PushSubscription`** — one row per browser/device subscription for an account. Fields: UUID; account FK (`PROTECT`); display label (maximum 80 characters, bounded plain text chosen by the user or a short browser/OS label); encrypted endpoint; endpoint HMAC for uniqueness; encrypted `p256dh` and `auth` browser keys; created; last seen; last success; failure count; disabled time and failure category. Unique active endpoint hash. Never expose ciphertext or plaintext outside the sender.
3. **`PushDelivery`** — one row per notification and subscription. Fields: UUID; notification FK (`PROTECT`); subscription FK (`PROTECT`); status (`queued`, `sent`, `failed`, `cancelled`); not-before time for quiet hours; attempts; next attempt; lease owner and lease expiry; last attempt; last status code class; failure category (`network`, `rate_limited`, `provider_error`, `rejected`, `expired`); sent time. Unique on `(notification, subscription)`. Never store endpoint or push payload in this table or logs.
4. **`AlertOverride`** — append-only reasoned override. Fields: UUID; alert key; condition fingerprint; source type/UUID; actor FK; reason (maximum 500 characters); created UTC time. Unique active override on `(alert_key, fingerprint)` or append new revisions only if superseding is needed. Never updated or deleted.
5. **`NotificationLog`** — protected append-only source row for the audit ledger. Fields: actor (nullable for System), action, subject UUIDs, safe status/kind/priority metadata, created. Project only IDs and status codes into the business ledger. Keep any protected reason out of ledger metadata.

`NotificationPreference` is not a separate table in this increment. Use the existing reserved personal `Account.notifications` JSON field with a strict server-validated schema. Add `Account.dashboard` JSON for layout/favorites. Both stay under `PersonalAccess`; runtime grants add update privileges only for those personal columns.

### 5.2 Priorities, states and resolution

- **Priority** is copied from the source task or Service record. Escalation and overdue add urgency flags and display, but do not invent a fifth priority. The four priorities keep their existing shared spelling.
- **Urgent** means open source with priority `Critical`, deadline timing `Overdue`, or escalation fired. The urgent banner uses the same urgency rule and source resolution as notifications.
- **Delivery state** is per device: `Queued`, `Sent`, `Failed` or `Cancelled`. `Sent` means the push service accepted the encrypted request. It does not prove OS display, sound or reading.
- **Personal state** is `Unread` or `Read`, plus `Dismissed` as a separate flag. Opening a notification detail or following its source link marks it read only after an authenticated request. **Read all** affects read state only.
- **Resolution** is server-owned. `resolved_at` and `resolution` are set only from a verified source projection or when a condition no longer applies. Allowlisted resolution codes: `source_closed`, `source_cancelled`, `source_skipped`, `condition_cleared`, `deadline_changed`, `restricted`. A deadline edit marks old overdue/reminder notifications resolved as `deadline_changed` and cancels pending deliveries, but leaves the task open. A restricted record resolves stale actionable notifications as `restricted` and never exposes a link.
- No API action lets a user set resolved. Dismissing hides an item from the default open view and cancels that user's not-yet-sent deliveries. It never changes Task, Service, Project or provider state. A dismissed notification still displays **Resolved** later when its source closes; the filters keep dismissed and resolved separate.
- Delivery status does not roll up destructively. A notification can be `Read` and `Sent` on one device, `Queued` on another and `Resolved` because the task closed. The UI shows these facts separately with plain labels and text, not color alone.

### 5.3 Center behavior and search

- Add `/notifications` with a navigation entry and unread count. On phones it opens as a full-width list; selecting an item opens a side panel on desktop or full-screen detail on phones, matching the workflow action-editor pattern. Trap focus, close on Escape/Back, and return focus to the selected row.
- Search is bounded to the signed-in account's notifications: safe subject, record reference, kind label and priority. Use parameterized PostgreSQL queries and existing LIKE/trigram patterns where useful. Do not call this universal search and do not index note bodies, email text or protected records. Add filters for all, unread, open, resolved, dismissed, priority and kind. Return 24 items per page with explicit actions.
- Each row shows safe subject/reference, kind, priority, urgency text, source/timing, read state, dismissal state, resolution text and a compact delivery summary (for example `Sent to 1 device · Queued on 1 device`). Detail shows each owned device's delivery status, last failure category and retry guidance. Do not show raw provider responses or endpoints.
- Server-issued next action links come from the current shared task/record projection. If the target is no longer permitted, show the restriction reason and no link. Never open a URL supplied by a notification row without allowlist validation and current permission checks.
- Payloads and DB content never contain vault secrets, passwords, tokens, raw customer emails, email bodies, internal note bodies, provider evidence, file contents or browser keys. Safe subject must omit free-text notes, descriptions and email content.
- Reading, dismissing, `Read all` and clicking a notification de-duplicate queued push deliveries for that account. Already accepted pushes cannot be recalled; the center still shows read/resolved state on next refresh. Opening a push when signed out shows the sign-in screen and no notification content.

## 6. Preferences, reminders, quiet hours and escalation

### 6.1 Personal notification settings

Add a **Notifications** settings screen, linked from the notification center and **Your profile**. It uses the signed-in account only and saves with the account version. Validated schema for the existing `Account.notifications` JSON field:

- `push_enabled`: boolean, default false. Browser permission and a registered subscription are still required per device.
- `categories`: booleans for `task_ready`, `reminders`, `overdue`, `escalations`, `service_followups`. Default off for workflow push and Service follow-up notices until the user enables each category; escalation category and flag default on (U4 confirmed 2026-12-25).
- `priorities`: booleans for all four priorities, default all true. A push is skipped when its notification priority is off. In-app history still records the notification unless dismissed.
- `reminders`: ordered list of 0–3 offsets in minutes from 0 to 43,200 (30 days), no duplicates; confirmed default is 1 day and 1 hour before deadline. Offset 0 means at deadline. Applied only to reminders, never to escalations.
- `quiet_hours`: `enabled` (default false), `start` and `end` local `HH:MM` in the current business timezone, start not equal to end. Supports overnight windows such as 22:00–07:00. Applies to push only; the banner and center are never hidden.
- `quiet_bypass`: not user-editable in the first slice. Server policy, confirmed in U3 (2026-12-25): `Critical`, overdue and escalation notifications bypass quiet hours; other pushes wait until the window ends.
- `escalations`: boolean to receive escalation notifications; default true for active accounts when push enabled. Escalation does not reassign work, change priority, send email or bypass permissions.

Validate every key and value on the server. Reject unknown keys, booleans as numbers, duplicates, out-of-range offsets, equal quiet start/end and stale version. Saving increments the account version and records a safe personal event. Quiet hours use the shared business calendar; if the owner changes timezone later, the current local window applies at evaluation time. Tests cover DST gap/overlap and overnight windows with a non-US zone.

### 6.2 Reminder and escalation rules

- **Normal workflow task notifications.** When an outcome has `notify: true`, generate `task_ready` once when the action becomes Ready/active and eligible for operator work. Generate reminder and overdue notifications according to each account's offsets and priority settings. `notify: false` generates no normal ready, reminder or overdue push for that outcome. Existing recipes keep their stored flag; no historical messages are backfilled.
- **Escalation notification.** When the existing scheduler fires `workflow.escalated`, generate one `work_escalated` notification per eligible account regardless of the outcome's `notify` flag. Escalation is an explicit rule, so it must deliver. This resolved Stage 8.1 U9 and is confirmed under U1/U2 (2026-12-25). It fires only for new escalations after deployment; tasks already marked `escalated` before Stage 8.2 receive no retroactive message.
- **Manual Service follow-ups.** A manual follow-up is a Task with no recipe. Generate ready/reminder/overdue notifications when the account enables `service_followups`, so an operator's own explicit follow-up is not silent. No workflow `notify` flag exists on these tasks.
- **Holds.** Existing holds continue to suppress escalation. Holds also suppress reminder, overdue and ready push generation for the held task. The urgent banner still shows a Critical/overdue held task as blocked until source resolution or a reasoned override. When a hold resolves, the next scheduler run can generate one eligible notice without duplicates.
- **Waiting and blocked.** Reminders may still be generated for an open waiting task when the account enables them, because a follow-up may be needed. The notification states the waiting party/blocked reason and uses the server `nextAction`, never an active action link that is not permitted. Actionable and waiting lanes stay separate in Overview and Active work.
- **No flooding.** A scheduler never emits offsets whose moment has already passed when a task is first observed. One overdue notice is allowed per deadline value. A deadline edit cancels queued future reminders/overdue deliveries for the old deadline and marks old notifications `deadline_changed`. Revisions keep one obligation per task slot; closed outcomes never generate new notices.
- **Recipient set.** Active, non-retired, non-forced-password accounts with operating access. Because Jasper One has no project owner field, the confirmed default (U1, 2026-12-25) is all active operating accounts, filtered by each account's preferences. Service assignment is not used as a hidden ownership rule. No automatic reassignment occurs.
- **No new scheduler.** Existing workflow hook points enqueue notification rows in the same DB transaction as task state changes. The existing `process_workflows` run evaluates open tasks for reminders/overdue and delivers queued pushes in bounded batches. No HTTP call occurs inside a database transaction.
- **Resolution hooks.** When a task reaches a final state, complete/cancel/skip, or a Service/Project source becomes closed or restricted, resolve linked open notifications with the allowlisted resolution code inside the same transaction. A later scheduler pass repairs missed projections idempotently.

## 7. Push subscriptions, delivery worker and Web Push contract

### 7.1 VAPID key and dependency

- Web Push needs a VAPID signing key pair. Generate one P-256 key once in the installer at `/etc/jasper-one/push.key`, owned `root:root`, mode `600`. Never commit it, log it, put it in business settings or export it in a portable file. If the notification schema already has subscriptions and the key is missing, the installer stops with a clear restore instruction. Do not silently replace it.
- Load the key through systemd credentials (`LoadCredential=push.key:/etc/jasper-one/push.key`) for `jasper-one.service` and `jasper-workflows.service`. The web service serves only the public VAPID key to authenticated sessions. The workflow service is the only sender that signs requests.
- Pin a supported Web Push library after compatibility verification on Python 3.14 and the VM (candidate: a pinned `pywebpush` with its pinned dependencies and `cryptography` already present). Record the exact versions and license in `backend/requirements.txt`, lock/build artifacts and `pip check`. Do not hand-roll JWT or RFC 8291 encryption. If the candidate fails compatibility, document the substitute before use.
- Backup and recovery include `push.key` together with the database, objects, `/etc/jasper-one` and systemd units. A restore without the key fails closed: subscriptions remain disabled and devices must subscribe again; the in-app center still works. No automatic key rotation or silent regeneration. Key rotation needs an explicit owner procedure later.

### 7.2 Browser subscription contract

- Register a subscription only after a user gesture and an explicit explanation. Never prompt on page load. If the browser lacks support, show a plain explanation. If permission is denied, show browser-specific steps to re-enable it and do not loop prompts. If permission is later revoked in browser settings, show the device as needing setup and keep the center working.
- Client sends the browser subscription JSON (`endpoint`, `keys.p256dh`, `keys.auth`) plus a bounded device label over authenticated, CSRF-protected JSON with a small body limit (maximum 8 KiB). Server validates HTTPS endpoint URL, size, no userinfo/fragment, public host and key lengths (uncompressed P-256 public key and 16-byte auth secret). Reject malformed or duplicate subscriptions for another account.
- Encrypt endpoint, `p256dh` and `auth` at rest with the existing authenticated envelope helper based on `/etc/jasper-one/vault.key` (same key path and cipher already used for integrations and vault), with binding that includes subscription UUID, account and version. Store an HMAC hash for uniqueness and lookup. Never include the endpoint in logs, audit metadata, UI errors or exports.
- Multi-device management lists the account's devices with label, created time, last success, last attempt and bounded failure category. The user can rename, remove or send a test to their own devices. Removing a device disables server delivery and asks the browser to unsubscribe that endpoint when available. If the browser rotates a subscription, the client reconciles it on next app open through an authenticated request; the service worker does not cache a session or CSRF token to renew silently.
- On sign-out, the client unsubscribes the current browser endpoint and calls the server to revoke that subscription; server also cancels queued deliveries for that account/device. On password change, reset, require-change, session revoke, disable or retire, cancel queued deliveries and revoke all affected subscriptions. After sign-in and opt-in, a device registers again as a new subscription. Tests cover logout, revoked subscription and role/account changes.
- Rate limit test pushes (for example three per ten minutes per account) and subscription writes. A test push is labelled **Test notification**, sends only to the caller's own devices, does not create business work, does not change source state and bypasses quiet hours only after explicit confirmation. It never calls a live provider in tests.

### 7.3 Endpoint safety and delivery

- Validate every push endpoint before storage and before every send: HTTPS only, port 443 or another standard public HTTPS port as allowed by a small server allowlist, no credentials/fragment, no private, loopback, link-local, carrier-grade NAT, multicast or reserved IP; resolve with a bounded resolver and reject mixed public/private answers. Disable redirects. Limit DNS and connect/read timeouts (5 seconds per attempt). Fail closed with a safe category. Do not allow arbitrary operator-supplied proxy or URL targets.
- Only `jasper-workflows.service` sends outbound push. The web service never calls a push endpoint during a user request. Host firewall/proxy ownership stays with the owner; document required outbound HTTPS to browser push services. If egress is blocked, deliveries fail visibly and the in-app center still works.
- The worker claims a bounded delivery batch (proposed maximum 20 attempts per run, small concurrency, short lease) using row locks/`SKIP LOCKED` and a committed claim. Send outside the database transaction, then record the result under a new short transaction. Never hold a DB transaction during network work.
- Retry policy: queued rows have `not_before` for quiet hours, a small attempt count and a 24-hour expiry (confirmed U6, 2026-12-25). Notification records have no automatic purge for now (Stage 8.2 O08, 2026-12-25). 404/410 marks the subscription disabled and delivery failed with `expired`; 429 sets next attempt from bounded Retry-After; 5xx, timeout and network errors retry with exponential backoff (for example 1m, 5m, 15m, 1h, 4h) up to five attempts, then `failed`. Other 4xx fail closed with `rejected`. A `sent` result means the push service returned success. Never retry a cancelled or expired delivery. Restore instruction cancels queued deliveries before resume to prevent old alerts after a backup restore.
- Duplicate prevention: unique `(account, dedupe_key)` on notifications, unique `(notification, subscription)` on deliveries, lease/lock ownership for competing workers, and a service-worker `tag` based on notification ID so a repeated provider delivery replaces the same OS notification instead of stacking. Reading/dismissing/resolution cancels queued deliveries for that notification.
- **Push payload contract:** encrypt a tiny JSON body such as `{v, id, kind, priority}`. No customer name, record title, note text, amount, address, email, URL path or secret. The service worker maps allowed kind codes to generic text such as **Jasper One: work needs attention** or **Jasper One: escalation**. Clicking opens `/notifications?focus=<opaque-id>` after authentication; the server checks current permission again. Browser push services and device lock screens never receive business details.

### 7.4 Notification delivery lifecycle

1. Source transaction creates or schedules a deduplicated notification and, for each active subscription whose owner prefs allow it, queued delivery rows with quiet-hour `not_before`. No external call.
2. Worker claims due deliveries, verifies account/role/subscription/source still valid, and skips or cancels if not. It checks quiet hours again at send time using the business calendar, then sends.
3. Worker records `sent`, `queued` with next retry, or `failed`/`cancelled` with a bounded failure category. It updates subscription last success/failure and disables expired endpoints.
4. Notification center updates read/dismiss/resolved independently. Source resolution cancels queued deliveries. The API exposes normalized delivery summaries without leaking endpoint data.

## 8. PWA shell, offline drafts and field work

### 8.1 Installable app shell

- Add a web app manifest served from the app origin with fixed product name **Jasper One**, short name, standalone display, start URL `/`, scope `/`, theme/background tokens, and local PNG app icons at 192 and 512 plus maskable and Apple touch variants. Icons are fixed platform assets in the repository; business logo remains inside the app. No dynamic manifest or remote icon fetch.
- Add the manifest link, theme color, Apple mobile web app tags and fixed Apple touch icon to `frontend/index.html`. Keep the existing business display name and brand behavior inside the app.
- Add a root-scope service worker (`/sw.js`) and register it only for supported secure contexts. Show a short **Update available — Reload** notice when a new shell is waiting; do not force reload during editing. On phones, provide plain **Add to Home Screen** guidance for iOS and an install action only where the browser exposes a real install prompt. If install is unsupported, explain the browser menu path; no dead button.
- Service worker caches only the versioned static app shell and local icons. Cache name includes the build hash/version; activate removes old shell caches. Never cache `/api/*`, `/oauth/*`, downloads, file content/previews, photos, branding logo responses, vault routes, credentials, CSRF tokens or authenticated HTML data. Offline navigation returns the cached static shell, which shows the offline state and local draft summaries only. Add tests that inspect Cache Storage and IndexedDB for forbidden responses.
- CSP gains `worker-src 'self'`; service worker and manifest get correct content types and cache headers. Keep `no-store` on APIs. The service worker handles only `install`, `activate`, static asset fetch, `push`, `notificationclick` and `pushsubscriptionchange` marker/notice behavior.
- Use the Badging API where supported to show unread count on the installed app icon. Update from the lightweight unread summary when signed in, clear on read-all/logout, and leave the badge unchanged when unsupported or signed out. Badges are never a source of truth or a way to complete work.
- Installed navigation keeps the same routes and responsive shell. Notification click focuses an existing window and routes to the notification focus view; otherwise it opens `/notifications?focus=<id>`. If signed out, sign-in shows first. Back closes detail and returns to list. Preserve safe areas, 44 px targets, landscape and portrait layouts.

### 8.2 Offline drafts and sync

- Scope offline drafts to field work only: quick Service notes and camera photo uploads started by the signed-in operator. Do not cache customer directories, task lists, record details, signed URLs, vault data or protected downloads for offline reading. When offline, show the cached shell, clear offline status and local drafts only.
- Store drafts in IndexedDB under an account-scoped namespace plus a random device install ID. Store only what the operator entered: record UUID, record reference/title summary, base record version, note text, photo blobs, client request/nonce keys, state, timestamps and last safe error. Never store passwords, tokens, session cookies, vault contents, protected file bytes or other accounts' drafts. Bound storage: up to three photos per draft, each accepted image bounded (proposal 10 MiB before server processing), and a small maximum number of pending drafts; show a clear quota error when full.
- Visible sync states: **Draft (saved on this device)**, **Pending**, **Syncing**, **Synced**, **Failed — retry**, **Needs review** (conflict) and **Discarded**. Show state text and icon, not color alone. Add **Sync now**, retry, discard and last-sync time. Trigger sync on reconnect, app foreground and explicit action; do not rely on Background Sync being available on iOS. Never show **Synced** until the server response confirms the note event or upload/revision.
- Sign-out with pending drafts asks for confirmation, explains unsaved items will be removed from this device, then clears that account's drafts and caches and unsubscribes push. Account switch uses the same cleanup. Pending drafts are not server-saved drafts; never imply they are backed up.
- Conflict rule: server version checks stay authoritative. A 409/stale response stops sync and opens a conflict review with the current server source, the local draft text/photo and clear choices: **Add to latest record** (after operator review, re-submit against the current version as a new append-only note or upload), **Keep draft**, or **Discard draft**. Never silently overwrite, merge without review or retry a stale payload automatically. Archived/restricted/Do Not Engage records fail closed with the reason and no retry until permitted. Duplicate retries use the same client key so they cannot create a second note or upload.

### 8.3 Quick Service notes and camera uploads

- Add a **Quick note** action in Service ticket/order detail and a field shortcut where a Service record is selected. It opens a full-screen phone sheet and desktop side panel: short note text (maximum 1000 characters), optional up to three photos, record context/reference, and explicit **Save note** action. Do not add a new note storage model; notes continue as append-only Service Events with `note_added` and history.
- Add an optional client request key to the Service note path, stored uniquely on the Service Event (record/action/key). A retry with the same key and same payload returns the original detail. Reusing the key with different text returns 409. The note still requires a reason/nonblank text and a current record version. Existing callers without a key keep current behavior; only field quick notes require a key.
- Photo capture uses a native file input with `accept="image/jpeg,image/png,image/webp"` and `capture="environment"` plus a choose-file fallback. Request JPEG where needed for iPhone camera conversion; verify HEIC behavior on a physical iPhone in Stage 10. Client can downscale before queueing, but the server inspects, limits dimensions and size, strips metadata and re-encodes/validates through the existing Files storage pipeline. Never trust client MIME, dimensions or EXIF.
- Upload photos through the existing `/api/files/upload` nonce idempotency path into the linked customer's Files area, then attach the saved revision to the Service record with the existing link action and version check. Do not place field photos in vault/configuration archives or protected downloads. If the note succeeds but a photo fails, show each item's own state and allow photo retry/discard without duplicating the note. No automatic external sharing or customer report is created.
- Offline note/photo drafts persist across reload in the same account/browser. If offline before any record is chosen, offer local draft with record context unavailable until online; require explicit record selection before sync. If the record changed before sync, require stale-draft conflict review. Keep secrets and sensitive customer details out of note text; show the existing no-secrets hint.

### 8.4 QR lookup, sharing and printing in the field

- Reuse the existing external-QR flow (camera, imported image, manual text; lookup, assign, reassign, retire). Make it reachable from the installed app via `/equipment?scan=1` and field shortcuts, with a full-screen mobile layout, rear-camera preference, stop-camera control, permission-denied message and manual/image fallback. Do not auto-open scanned URLs or arbitrary targets. Lookup requires a connection; do not queue QR assignments offline because current assignment/conflict checks must be live. Do not store scanned values in URLs, logs or drafts.
- Add a small **Share** action on permitted internal record views using the Web Share API when available, otherwise copy the internal deep link. Share only the internal link/text; never include secrets, vault data, protected downloads, customer email bodies or tokens. User gesture only; no automatic share. No external public share links are introduced.
- Add print stylesheet rules for internal Service/Project record views and existing Forms printing: hide navigation, actions, vault and secret sections, preserve readable labels and page breaks. Do not build a customer-facing service/installation PDF report, native document editor or new server PDF generator. The existing ban on customer-facing service and installation reports remains.
- Installed iPhone/iPad/desktop verification is recorded separately from Chromium emulation. Test trusted HTTPS prerequisite, Add to Home Screen, real camera permission/focus, OS push receipt/click, badge clear, share sheet and print dialog on physical devices in Stage 10.

## 9. API and screen summary

### 9.1 APIs

All endpoints use session, CSRF, `PersonalAccess` or `BusinessAccess`, JSON limits, `Cache-Control: no-store` and permission/version checks from section 3.

| Endpoint | Purpose | Notes |
|---|---|---|
| `GET /api/overview` | Reordered action-center projection. | Add required alert summary, grouped actionable/waiting/blocked work, server next actions. Preserve existing fields used by current screens; omit admin-only diagnostics for Power Users. |
| `GET /api/alerts` | Lightweight required-alert list for the app-wide banner and navigation count. | Server-generated keys/fingerprints; no admin data. Polling is bounded and pauses when hidden. |
| `POST /api/alerts` | Action `override` with alert key, fingerprint/version and reason. | Reason required, maximum 500 characters; append-only override; no source mutation; 409 on stale fingerprint; audit safe metadata. |
| `GET /api/notifications` | Searchable own notification list with filters, counts and pagination. | Query params `q`, `view`, `priority`, `kind`, `page`; 24 per page; only caller's rows; safe subject only; permission-checked action links. |
| `GET /api/notifications/summary` | Small unread/open counts and top urgent summary for nav/badge. | Never returns notification text or another account. No-store. |
| `POST /api/notifications` | Actions `read`, `read_all`, `dismiss`, `restore` (visible again). | Version checked; never sets resolved; cancels caller's queued deliveries; no source mutation. |
| `GET/POST /api/notifications/preferences` | Read and save personal preferences. | Schema and version checks from section 6; PersonalAccess; invalid values fail with field errors. |
| `GET /api/notifications/subscriptions` | Return public VAPID key, own device list and browser capability hints. | PersonalAccess; no encrypted values or endpoints; never lists other accounts. |
| `POST /api/notifications/subscriptions` | Actions `subscribe`, `rename`, `remove`, `test`. | Body max 8 KiB; public-key encryption at rest; ownership and account-generation checks; test push rate-limited. |
| `POST /api/service` | Existing endpoint; extend `note` with optional client request key. | Preserves existing calls; idempotent field retry; stale version still 409; no note table. |
| Existing `/api/profile`, `/api/files/upload`, `/api/files/change`, `/api/equipment`, `/api/workflows` | Extend profile for dashboard/notifications; reuse upload nonce, File linking, QR and workflow endpoints. | No new provider route, no external write, no client-supplied actor/role. |
| `GET /manifest.webmanifest`, `/sw.js`, `/notifications` | Static/PWA and SPA routes. | Serve app shell or static asset; no API data in SW cache; SPA fallback to `index.html`. |

### 9.2 Screens

- **Overview / Action center:** required banner at top, ordered sections, actionable vs waiting/blocked groups, server next actions, layout edit panel with accessible order/visibility/density and favorite destinations. Keep both themes, keyboard, 320–1440 width and touch checks.
- **Notifications (`/notifications`):** search field, filters, unread count, results list, detail panel/sheet, read/dismiss/open actions, delivery summary and resolution text. Search only own notifications. Empty, loading, error, offline, restricted, dismissed and no-result states are explicit.
- **Notification settings (`/notifications/settings`, linked from Profile):** push status per device, preference checkboxes, reminder offsets, quiet hours in business timezone, escalation flag, device list with rename/remove/test and permission instructions. Each shown control saves, reloads and changes behavior; denied/unsupported states are honest.
- **Profile:** extend landing options and link to notification settings; preserve all existing profile/password flows. Show pending draft count? No, drafts belong to the device and are shown in the field/offline bar.
- **Service field work:** Quick note sheet/panel, photo capture/upload queue, sync/conflict/discard states, QR field flow. Mobile-first layout; desktop parity. No dead controls.
- **Installed PWA shell:** manifest, icons, update notice, offline shell, local draft summaries, share/print controls on permitted views only. No customer-facing service/installation report.

### 9.3 Plain-language rules for UI

- Every option must have plain help text and a visible effect. Hide a control when it is unsupported instead of showing a dead button.
- Use labels `Queued`, `Sent`, `Failed`, `Read`, `Resolved` and `Dismissed` with explanatory text. Never use color alone. Say `Sent means the push service accepted it`, not `Delivered` or `Seen`.
- Say `Read` and `Dismissed` do not close work. Say `Resolved` comes from the source record closing or the condition ending.
- Show exactly why a banner/notification cannot link to an action: restricted customer, archived record, on hold, waiting for prerequisite, waiting on customer/external party, or sign-in required. Do not offer a fake action button.

## 10. Migrations, installer, jobs, failure cases and recovery

### 10.1 Migrations

All migrations are additive. No existing task, notification history (none exists), Service Event, workflow recipe, settings revision, identity, audit row or provider fixture is rewritten.

1. Create the `notifications` app tables: `Notification`, `PushSubscription`, `PushDelivery`, `AlertOverride`, `NotificationLog`. Add database constraints for allowlisted kinds/priorities/states/resolutions, unique dedupe keys, unique notification/subscription pairs, unique active endpoint hash, valid timestamps and append-only triggers for logs/overrides where required. No backfill: zero notifications/overrides/deliveries after migration.
2. Add `Account.dashboard` JSON default for layout/favorites (empty/default meaning current order, comfortable density, no favorites). Use existing `Account.notifications` JSON with schema validation and empty default. Update runtime grant for `core_account` columns to include `dashboard` and `notifications` without broadening access to other accounts. No existing preference values are rewritten.
3. Add nullable `request_key` UUID to Service Event with a partial unique constraint scoped to record/actor/action where present, for idempotent quick notes. Existing events keep NULL; no backfill. Verify runtime insert grant works.
4. Add ledger projection mapping for `notifications.notificationlog` and alert override log rows using safe IDs/status metadata only. Do not put reasons, subjects, endpoints, payloads or secrets into `foundation_business` metadata.
5. Add `notifications` to `INSTALLED_APPS`, URL routes, `scripts/test.sh`, runtime grants, browser harness, installer and docs. Verify Django migration drift check is clean.

### 10.2 Installer and host changes

- Installer keeps all existing data, `secret`, `vault.key`, TLS, `extra-hosts`, build and identity. It generates `/etc/jasper-one/push.key` only if absent and no existing subscription rows exist; otherwise missing key stops install with restore guidance. Use root:root 600.
- Add `LoadCredential=push.key:/etc/jasper-one/push.key` to `scripts/jasper-one.service` and `scripts/jasper-workflows.service`. Keep existing vault credential and hardening flags. No new service, timer or database.
- Install pinned Web Push dependency from `backend/requirements.txt`, run `pip check`, build frontend assets including manifest/icons/service worker, run additive migrations as `jaspermigrate`, apply runtime grants and verify ledger.
- Backup/recovery instructions and checks include `push.key`, notification tables, service worker assets and audit continuity. `recovery-check.sh` must verify key presence/permissions and restored subscription decryption using synthetic fixtures; it must never send push or mail. A missing key after restore marks subscriptions unreadable/disabled and requires re-subscribe; no silent key replacement.
- Document that a trusted HTTPS origin and outbound HTTPS to browser push services are owner-managed prerequisites for real device push. No DNS, Cloudflare, firewall or certificate changes by Codex.
- After owner-authorized install, verify installed version, backend and frontend parity, `/healthz`, active app/timer, successful workflow run, push key permissions, no forced re-subscription for existing accounts, preserved data/keys/directive, and that no push was sent by install. Installation remains the owner's explicit step.

### 10.3 Jobs

- Reuse `jasper-workflows.timer` every minute and `process_workflows`. Run workflow drain and provider jobs as today, then run a bounded notification pass: project reminders/overdue/resolution state, create missing notification/delivery rows and send due pushes. Enforce batch limits for scan/creation/sends and per-request timeout.
- Test execution must never call a real push endpoint. Inject a synthetic transport or mock sender in isolated tests. If called inside an atomic test transaction, skip real network delivery or use the injected transport only.
- Alert projection and notification search run read-only in request handlers with bounded queries and indexes. No network call in a web request. Preference/subscription writes are local DB transactions with audit rows.

### 10.4 Failure cases

| Case | Required behavior |
|---|---|
| Browser permission denied or unsupported | Show plain instructions; no subscription; never prompt on load or loop. Center still works. |
| Subscription revoked, expired or endpoint 404/410 | Disable device with safe category; delivery failed/cancelled; UI shows needs setup; re-subscribe works with new row. |
| Invalid, non-HTTPS or private push endpoint | Reject before storage/send; no outbound request; safe field error. |
| Missing or unreadable push key | Fail closed for push registration/test/send; in-app center still works; log redacted; no silent regeneration. |
| Push service 429, 5xx, timeout or offline | Keep queued with bounded backoff; after five attempts or 24h expiry mark failed; no duplicate row; show Failed with guidance. |
| Duplicate event, timer run or competing worker | Unique dedupe key, unique delivery pair and lease/lock produce one notification/delivery; one OS tag replaces duplicate. |
| Read, dismiss or override | Cancel not-yet-sent deliveries; never resolve/complete source; source and provider proof unchanged. |
| Logout, disable, retire, password reset/require or session revoke | Revoke affected subscriptions, cancel queued deliveries, clear local drafts/caches on client; no notifications for prior user on shared browser. |
| Role or restriction change | Recheck policy before send/read/link; cancel or hide disallowed content; explain restriction; never leak Admin data to Power User. |
| Quiet hours crossing midnight or DST | Do not send during business-timezone quiet window; schedule next valid end; Critical/overdue/escalation bypass per U3; deterministic DST tests. |
| Reminder offsets changed or deadline edited | Cancel old queued deliveries, resolve old reminder/overdue notifications with `deadline_changed`, create new dedupe keys for new deadline; original deadline remains source history. |
| Task closed before push sends | Cancel queued deliveries and resolve notification; no send; history preserved. |
| Stale quick-note draft or photo attach | 409 conflict review; never silent overwrite; options add to latest, keep or discard; restricted/archived fails closed. |
| Duplicate quick-note/upload retry | Request key/nonce returns original note/upload; changed content with same key returns 409; no duplicate history/files. |
| Oversized, unsupported, malformed or metadata-heavy photo | Reject with field message; strip/validate server-side; offline quota shows clear discard/retry. |
| Offline cache leak risk | Service worker caches only static shell; tests inspect caches/IndexedDB; no API, credentials, vault, downloads or photos cached after sync/logout. |
| Restore from old backup | Pause timer/restore; queued deliveries expired/cancelled before resume; never send old alerts; verify decryptable subscriptions and audit head. |

### 10.5 Recovery

- Bad preferences or layout: save a new personal version or reset to defaults; history stays. Bad overrides: a changed source condition reopens the banner; override history is append-only, never edited or deleted. Bad reminder policy: restore workflow revision; notification history stays.
- Restore rules: pause app writes/timer, restore PostgreSQL, objects, `/etc/jasper-one` including `push.key`, TLS and secret, then verify. Cancel queued deliveries before resuming notifications. Never restore over a running instance as a test. An isolated restore must prove notification tables, audit continuity and synthetic subscription decryption without sending push.
- If `push.key` is lost, push subscriptions cannot decrypt. Disable them, inform signed-in owners in device settings, and require each device to subscribe again. Never regenerate silently over existing subscriptions. The in-app center and action center remain usable.
- After application rollback, additive tables and columns stay. Older builds ignore them and do not run push delivery. Do not drop notification tables or history. Service worker old caches are cleaned by versioned activate; a browser with an old worker must remain compatible with the server's static assets and CSP.
- No destructive rollback, reverse migration or history deletion without explicit owner authorization and validated recovery point.

## 11. Test and verification plan

All source checks run in isolated synthetic databases and browser contexts. None sends real push, mail, provider calls or modifies installed data.

### 11.1 Focused backend tests

- `notifications/test_preferences.py`: defaults, schema limits, priority/category toggles, reminder offset validation, quiet hours overnight and non-US DST, stale version, unknown keys, PersonalAccess isolation, Admin cannot read another user's prefs, audit metadata only.
- `notifications/test_alerts.py`: projection from project/Service tasks and website/Service attention, de-duplication, actionable/waiting/blocked grouping, server next links, hold behavior, verified resolution clears, override requires reason, stale fingerprint 409, changed condition resurfaces, override cannot complete task or satisfy provider proof, Power User and Admin access.
- `notifications/test_center.py`: read, read all, dismiss, restore, source resolution, deadline superseding, restricted/archived hiding links, search/filter/pagination, no note/email/evidence content stored, read/dismiss never changes source, badge summary counts, account isolation.
- `notifications/test_scheduler.py`: ready/reminder/overdue generation honors `notify`, escalation always generates once for new fires, manual Service follow-up path, holds suppress, no past-offset flood, deadline edit cancels/supersedes, revision apply no duplicate, competing workers single claim, existing escalated tasks get no retroactive notice.
- `notifications/test_push.py`: subscription validation/encryption/unique hash, endpoint SSRF cases (HTTP, loopback, private, mixed DNS, userinfo, fragment, redirect), public VAPID key only, multi-device list/rename/remove, logout/reset/disable/retire cancels, quiet-hours scheduling and bypass, retry 429/5xx/network, 404/410 disable, expiry, minimal payload assertion, test push rate limit, encrypted DB check (raw endpoint/keys absent).
- `notifications/test_delivery_transport.py`: synthetic push server verifies VAPID JWT and decrypts RFC 8291 payload, returns 201/410/429/500/timeout; no live egress. Use an injectable transport so unit tests never depend on public DNS.
- `service` tests: quick-note request key idempotency and conflict, stale version, archived/restricted denial, photo upload nonce reuse, upload/link validation. Add one field-note scenario with record change between offline capture and sync.
- `workflows` tests: `notify` flag behavior, escalation hook one notification per recipient, hold/resume, revision/deadline interactions, no duplicate task obligations. Existing rules/engine tests must stay green.
- `foundation` tests: ledger projection for notification log/override safe metadata only; audit verification continues; no content/endpoints in business replay.
- Migration tests: additive upgrade from `0.8.0-dev.3` on populated synthetic data; existing account fields, workflow tasks/escalated rows, recipes, Service events, audit and Stage 7 fixtures unchanged; no backfill notifications; migration drift check clean.
- Access script: `scripts/verify-access.sh` extended for notifications preferences/subscriptions/alerts, both roles on business alerts, personal isolation, Admin denial of business projection? Keep existing role boundaries; retired/forced accounts denied; runtime role grants verified (insert/update limited columns, append-only logs protected).

### 11.2 Browser and PWA checks

- Extend Chromium suites with `notifications.spec.ts` and `field.spec.ts`, plus updates to shared/overview/projects/service/accounts/equipment suites:
  - Action center ordering, actionable vs waiting/blocked separation, persistent banner across routes, override reason dialog/focus return/Escape, source resolution clears, server links checked, mobile and desktop, light/dark, 320/390/768/1024/1440 widths, no horizontal overflow.
  - Dashboard layout edit: visibility/order/density/favorites save/reload, invalid options denied, required alerts cannot be hidden, keyboard operation and focus.
  - Notification center search/filter/read/dismiss/restore/reset states, detail sheet keyboard/focus, read/dismiss does not complete source (verify source API unchanged), empty/loading/error/offline states.
  - Notification settings with mocked browser permission: default, granted, denied, unsupported; subscription add/rename/remove; test push guarded; quiet hours/reminder validation.
  - Offline drafts with `context.setOffline(true)`: create quick note/photo while offline, reload retains local draft and shell, reconnect syncs once, duplicate retry idempotent, 409 conflict review choices, discard, quota/storage error, logout confirmation clears drafts.
  - Camera/QR field flow with synthetic image and mocked media permission/denial; manual fallback; no auto-open payload. Share/print stubs; print CSS hides secret/vault/nav sections and invokes browser print only on request.
  - Service worker/manifest checks: manifest fields/icons, registration, static shell cache only, API/download/vault responses never in Cache Storage, old cache cleanup on update, push event shows generic payload only, notification click focus/navigate, badge clear on read-all/logout, signed-out push click shows sign-in with no content.
- Mock push API routes for browser tests; do not call real browser push services. Browser emulation is not physical-device evidence.
- Run `npm --prefix frontend run build` (`tsc --noEmit` + Vite), full Chromium and WebKit browser suites, Python lint/format on new/changed files, `bash -n` and `shellcheck` on scripts, `git diff --check`, and documentation link checks that are actually available (`python3 logs/stage7/scan.py` is unavailable on the current host; do not claim it passed). Record exact commands/results in the handoff.

### 11.3 Evidence rules

- Unit/database tests prove rules, permissions, transaction safety, encryption at rest and retry/claim behavior.
- Browser tests prove layout, keyboard, mocked service-worker/offline behavior and PWA manifest/service-worker caching. They do not prove real OS push, iOS standalone install, real camera or physical share sheet.
- A synthetic push server proves the wire contract and failure handling. It does not prove Apple/Google/Mozilla/Microsoft push delivery or device receipt.
- Before installation, update the plan checklist and handoff with source results. Installation, bounded installed checks, physical tests and owner acceptance are separate. Stage 10 carries live infrastructure/HTTPS push qualification and physical devices.

## 12. Requirement checklist

Status values: **Planned** means specified in this plan and not implemented. Do not mark implemented until source checks run; do not claim installed or physical verification.

| ID | Roadmap requirement | Planned implementation | Status |
|---|---|---|---|
| 8.2-01 | Order Overview around urgent/overdue items, opportunities, active project work, upcoming commitments and secondary health. | Server action-center projection and reordered Overview sections. | Implemented on source · chunk 1 |
| 8.2-02 | Separate actionable work from waiting and blocked items. | Grouped projection with server reasons and no active link for blocked work. | Implemented on source · chunk 1 |
| 8.2-03 | Deep-link to next permitted action. | Server-issued `nextAction` rechecked on read/open; restriction explanation. | Implemented on source · chunk 1 |
| 8.2-04 | Keep urgent banners until verified resolution or permitted reasoned override. | App-wide required banner, fingerprint, append-only reasoned override, source projection. | Implemented on source · chunk 1 |
| 8.2-05 | Support widget position, visibility, density, landing page and favorites without hiding required alerts. | Validated `Account.dashboard` layout, profile landing allowlist, fixed required alerts. | Implemented on source · chunk 2 |
| 8.2-06 | Searchable notification center. | `/notifications`, own-inbox search/filter/pagination, permission-checked safe subjects. | Implemented on source · chunk 3 |
| 8.2-07 | Per-user, multi-device Web Push management. | Subscription list/add/rename/remove/test, browser permission states, encrypted subscriptions. | Implemented on source · chunk 5 |
| 8.2-08 | Apply Critical, High, Standard and Informational priorities. | Shared priorities copied from source, priority filter and preference. | Implemented on source · chunks 3–4 |
| 8.2-09 | Configurable reminders, quiet hours, privacy and escalation. | Personal offsets/priority/category/quiet-hour settings, escalation delivery, minimal generic payload. | Implemented on source · chunks 4–5 (synthetic push transport; real OS push remains Stage 10) |
| 8.2-10 | Minimize payloads. | Push payload only opaque ID, kind code and priority; no customer/task details. | Implemented on source · chunk 5 |
| 8.2-11 | Distinguish queued, sent, failed, read and resolved. | Separate delivery status, read/dismiss flags and server-owned resolution with plain labels. | Implemented on source · chunks 3–5 (synthetic push transport; real OS push remains Stage 10) |
| 8.2-12 | Test denied permission, revoked subscriptions, duplicates, offline retries, logout and role changes. | Backend, mocked browser and synthetic push transport tests; account lifecycle cancellation. | Implemented on source · chunks 5–6 |
| 8.2-13 | Reading or dismissing a notification cannot complete work. | No resolve action; read/dismiss only personal state/cancel queued pushes; tests assert source unchanged. | Implemented on source · chunk 3 |
| 8.2-14 | Installed iPhone PWA, iPad and desktop navigation, badges, links. | Manifest/icons/service worker, standalone shell, deep links, Badging API, responsive navigation. | Implemented on source · chunk 6; physical checks Stage 10 |
| 8.2-15 | Quick service notes. | Field sheet using append-only Service note with request-key idempotency and conflict review. | Implemented on source · chunk 6 |
| 8.2-16 | Camera uploads and photo/file upload state. | Native camera input, bounded/re-encoded upload through existing Files upload nonce, per-item sync state. | Implemented on source · chunk 6 |
| 8.2-17 | Externally supplied QR lookup and assignment. | Field-first QR screen/deep link reusing existing external QR APIs; online-only assignment. | Implemented on source · chunk 6; physical camera checks Stage 10 |
| 8.2-18 | Sharing and printing. | User-invoked internal link share and internal print stylesheet only; no customer-facing service/installation report. | Implemented on source · chunk 6 |
| 8.2-19 | Show draft and sync state. | Account-scoped IndexedDB drafts with visible states, retry/discard/last sync. | Implemented on source · chunk 6 |
| 8.2-20 | Require conflict resolution on stale drafts. | Explicit 409 conflict review with add-to-latest/keep/discard; fail closed on restrictions. | Implemented on source · chunk 6 |
| 8.2-21 | Keep secrets and protected downloads out of offline caches. | Static-shell-only SW cache, no API/secret/download cache, tests inspect storage and logout cleanup. | Implemented on source · chunk 6 |
| 8.2-22 | Record physical tests separately from browser emulation. | Carryover table and handoff keep physical/OS push/trusted HTTPS unverified until owner tests. | Implemented on source · chunk 6; physical/OS push/trusted HTTPS remain Stage 10 |

## 13. Owner-confirmed Stage 8.2 choices

The owner confirmed U1–U13 and the Stage 8.2 parts of O08 on 2026-12-25. The runtime defaults already matched these values; they are now recorded as confirmed and remain reversible only by an owner decision.

| ID | Choice | Confirmed handling |
|---|---|---|
| U1 | Notification recipients and escalation target. Stage 8.1 U9 deferred the target to 8.2. There is no project owner field. | All active operating accounts, filtered by personal preferences. The Service assignee is not a hidden recipient rule. Escalation notices go to all eligible operators. No automatic reassignment. |
| U2 | Workflow `notify` flag and escalation delivery. | `notify` gates normal ready/reminder/overdue push; escalation always delivers its own notification even if `notify` is off. Existing recipes keep their flag, no retroactive messages, no change to existing escalated rows. |
| U3 | Quiet hours defaults and bypass. | Quiet hours are off by default; when enabled the user chooses start/end. Critical, overdue and escalation notifications bypass quiet hours; other pushes wait until the window ends. Banner/center are never hidden. No other non-Critical push bypasses quiet hours. |
| U4 | Reminder defaults and Service follow-ups. | Default offsets: 1 day and 1 hour before deadline; configurable 0–3 offsets from 0 to 30 days; one overdue notice per deadline; no past-offset flood. Service follow-up notifications are enabled only when the user enables that category. |
| U5 | Priority and urgency mapping. | Copy source priority unchanged; escalation/overdue set urgent flags and banner urgency without adding a fifth priority. Escalation is shown as Critical only when its source priority is Critical. |
| U6 | Push retry, expiry and retention. | Five attempts with exponential backoff and a 24-hour delivery expiry. Notifications have no automatic purge for now; append-only audit history is kept. |
| U7 | Favorites scope. | Favorite allowlisted pages only, maximum eight. Individual record favorites are not included because they need extra permission/stale-link policy. |
| U8 | Alert override scope. | Business-wide override by either role with required reason; fingerprint change reopens the banner; no time expiry; append-only history. |
| U9 | Trusted HTTPS and push infrastructure. | Physical PWA install and real Web Push wait for owner-managed trusted HTTPS and outbound access to browser push services. Development VM self-signed LAN HTTPS is not enough for iPhone standalone push. Stage 10 qualification plan applies. |
| U10 | Field photo limits and formats. | JPEG/PNG/WebP, up to three photos per draft, 10 MiB before server re-encode; iPhone camera requests JPEG; HEIC rejected unless the browser converts it. HEIC is not added in Stage 8.2. |
| U11 | Local draft lifetime and sign-out. | Drafts stay only until synced or discarded; sign-out with pending drafts asks confirmation and then clears them. No server-side saved drafts and no background replication. |
| U12 | Admin/platform notification scope. | Stage 8.2 covers business alerts/notifications only; both roles receive permitted business work. Admin-only platform diagnostics stay in Stage 9. No platform notification channel is added now. |
| U13 | Live evidence boundary. | Real OS push receipt, physical iPhone/iPad/desktop checks, trusted certificate and owner acceptance remain Stage 10. No source or synthetic test claims them. |

Stage 8.2 O08 confirmation (2026-12-25): notification defaults follow U1–U6; notifications and delivery status have no automatic purge for now, and append-only audit history is kept; existing push, vault and application keys are preserved during installs and included in the independent encrypted backup outside the VM with the recovery key held separately; keys rotate only on explicit owner authorization. O08 is fully confirmed: the remaining workflow deadline, escalation business-rule, initial BI metric catalog and storage/backup/log retention values were confirmed on 2026-12-25 (see [decisions](DECISIONS.md#o08-remaining-confirmations--2026-12-25)).

## 14. Implementation chunks and definition of done

After owner approval, implement in small reviewable chunks. Do not install until the owner authorizes it.

1. **Action center and required alerts.** Add server alert/action-center projection, urgent banner/override model/API/audit, reordered Overview with actionable/waiting/blocked groups and permitted links. Add backend and Chromium tests, including banner persistence/override and unchanged source.
2. **Personal layout.** Add `Account.dashboard` validation, widget order/visibility/density/favorites and expanded landing choices; update Profile/Overview UI and tests. Keep required alerts fixed.
3. **Notification center.** Create the `notifications` app models/log/ledger projection, personal center/search/filter/read/dismiss/restore endpoints and `/notifications` screen; wire shared task/source resolution and restriction hiding. Add access/runtime tests.
4. **Preferences and scheduling.** Validate personal notification preferences; add reminder/overdue/escalation generation hooks and scheduler pass with dedupe, holds, deadline/revision handling, quiet hours/DST and no backfill. Activate workflow `notify` behavior and update module docs/options table for Stage 8.2.
5. **Web Push.** Add `push.key` installer/systemd credential handling, pinned Web Push dependency, encrypted subscription/device API and settings screen, delivery worker with retries/expiry/endpoint safety and synthetic transport tests. No real push in tests.
6. **PWA and field work.** Add manifest/icons/service worker with static-shell-only caching, update notice, badges, push handlers; implement quick Service note request-key idempotency, camera upload drafts, sync/conflict UI, QR field polish, internal share/print. Add offline/cache/security browser tests.
7. **Hardening and closeout.** Completed on source, published to `main`, and installed on the development VM on 2026-12-25 as `0.8.0-dev.5`. Full backend regression and migration drift, runtime access script, frontend build, Chromium suites, WebKit checks, lint/format, shell and diff checks passed. Changelog, VERSION, handoff, [workflows options table](modules/WORKFLOWS.md) for `notify`/escalation behavior, Service/mobile docs and recovery checks were updated. Physical-device and real-push carryovers remain unverified. After owner authorization, `bash install.sh --development 192.168.0.140 1c58b620d156215fab7711f95358742713ca85d1` installed commit `1c58b620d156215fab7711f95358742713ca85d1`; bounded checks verified version, health, timer, `push.key` permissions and preserved data.

Definition of done for the increment:

- Every checklist row is implemented and covered by recorded checks, or has an explicit unresolved decision with no false claim.
- Existing data, identifiers, references, workflow revisions, escalated rows, settings revisions, audit entries, JO7-02, JO7-16 and Stage 7/7.5 evidence are unchanged by tests.
- No notification, push payload, log, audit row, export, search result or offline cache contains secrets, vault data, raw mail, note bodies, provider evidence, browser keys or push endpoints.
- Backend tests cover dedupe, concurrency, holds, quiet hours/DST, permissions, retries, expiry, logout/role/account changes, overrides and stale drafts. Chromium tests cover action center, center search, mocked permissions/push, offline drafts/conflicts, PWA caching and responsive themes. Browser emulation is not physical proof.
- Installer changes are reproducible, idempotent, preserve all keys/data/directive and fail closed on a missing push key once subscriptions exist. No undocumented VM hand edits.
- Handoff records exact commands/results, the installed and verified state on the VM, the `install.sh` install and recovery command, WebKit results, and physical iPhone/iPad/desktop and real push/trusted HTTPS carryovers.
