# Stage 8.1 · Business settings and workflow actions — technical plan

**Status:** Implemented, source-verified and installed · 2026-12-24 · `0.8.0-dev.3` from source `cc845b9`. The owner installed it on the VM and bounded checks passed. Provider writes and production activation remain not authorized. See the [development handoff](DEVELOPMENT.md#current-development-handoff) for exact checks and remaining carryovers.

**Read with:** [Roadmap](ROADMAP.md), [architecture](ARCHITECTURE.md), [accounts and permissions](modules/ACCOUNTS.md), [workflows](modules/WORKFLOWS.md), [business modules](modules/BUSINESS_MODULES.md), [decisions](DECISIONS.md), [security and recovery](SECURITY_RECOVERY.md) and the [development handoff](DEVELOPMENT.md#current-development-handoff).

## 1. Scope and boundaries

Stage 8.1 has two connected parts:

1. **Business settings.** Versioned business identity, branding, timezone, hours, USD defaults, numbering, categories, tags and basic typed fields. Business settings stay separate from platform **Admin** and personal **Your profile** preferences.
2. **Workflow actions.** Extend the existing workflow builder, scheduler and active-work views with escalation, business-hours calendars, clearer manual and automatic task context, and stronger override and authority checks.

Out of scope for this increment, with no implied authority:

- Notification delivery, Web Push, quiet hours, dashboard layout and favorites. Escalation is configured, evaluated and shown in 8.1; delivery belongs to Stage 8.2.
- Global search, saved searches and reporting extensions. They belong to Stage 8.3.
- Provider writes, live provider qualification, real DNS or hosting changes, real preview publishing and production activation. They remain gated.
- Platform identity, accounts, credentials, provider connections and activation cutoffs. They stay under **Admin** and current provider controls.

## 2. Carryovers to Stage 10 and Stage 8.2

Keep these as unverified. Do not treat a mock, browser emulation or unit test as installed or live evidence.

| Carryover | Current status | Destination | Rule |
|---|---|---|---|
| Live installed-provider closeout for Gmail, Inkvoice and DocuSeal | Unverified. Stage 7 closeout used synthetic providers and isolated checks. | Stage 10 qualification | Requires the owner-approved installed environment, real provider responses and recorded evidence. |
| Live provider API behaviour and reconciliation | Unverified. Discrepancies, provider changes and real credentials are not exercised. | Stage 10 qualification | No live call, no provider write and no credential use in Stage 8.1 work. |
| Complete mailbox operations | Not qualified. Gmail owns correspondence and structured intake. | Stage 10 qualification, or later owner authorization | Do not widen mail scope inside Stage 8.1. |
| Provider writes for quotes, invoices, payments, agreements and acceptance | Disabled by policy. Provider remains the authority. | Stage 10 qualification after explicit owner authorization | Settings and workflow reasons never authorize a provider write or satisfy provider evidence. |
| Production activation, cutover and real preview domain/DNS/hosting | Not authorized. | Stage 10 qualification | Preview targets in development remain reserved synthetic names only. |
| Physical-device checks (iPhone, iPad, desktop) and owner acceptance | Unverified. Stage 7 and 7.5 used browser viewport checks. | Stage 10 qualification | Browser checks validate layout and keyboard behavior, not physical devices. |
| Escalation and reminder notification delivery | Not built. | Stage 8.2 | 8.1 stores escalation policy, evaluates it once per task and shows it. 8.2 delivers messages. |
| Real owner business hours, legal terms and pricing values | Not supplied. Never invent legal terms or rates. | Owner decision before those fields are used | Ship empty or compatibility defaults, as stated in section 9. |

Preserve all Stage 7 and 7.5 records and evidence, including JO7-02, JO7-16, the installed `0.7.0-dev.23`, and existing provider fixtures. Do not change them for Stage 8.1 tests.

## 3. Current behavior and gaps

| Requirement area | Current code | Gap |
|---|---|---|
| Separate Business Settings | `frontend/src/main.tsx` has **Admin** and **Your profile**. `backend/core/accounts.py` stores personal `theme`, `landing` and `activity`. `/admin` opens platform details. | No business settings route, navigation entry, model, API or revision history. |
| Business identity and branding | Product name `Jasper One` and business name `Jasper IT Solutions` are hardcoded in `frontend/index.html`, `frontend/src/main.tsx` and sign-in. | No configurable business identity, safe logo or theme-safe accent. No separation from platform name. |
| Timezone and hours | `backend/workflows/rules.py` fixes `ZONE = America/New_York`. `foundation/overview.py`, `equipment/api.py` and `service/execution.py` hardcode the same zone. `Service.tsx`, `Workflows.tsx`, `WorkflowBuilder.tsx` and `Readiness.tsx` show **Eastern**. | No business timezone, weekly hours or shared business calendar. Existing business-day rules skip weekends and recipe holidays but keep wall-clock time. |
| USD, service/pricing defaults, deposits, terms, quote expiry | All money is USD by architecture and provider checks. Workflow kickoff deposit percentage is stored per template in `rules.validate`. Service and pricing defaults, business terms and quote validity are not stored. | No settings source, validation, preview or snapshot rules. Never invent legal terms or prices. |
| Display numbering | `customers.models.Customer.number`, `equipment.models.Asset.code`, `projects.models.Project.number` and `service.models.Record` render fixed prefixes (`CUS-`, `EQ-`, `PRJ-`, `TKT-`, `WO-`, `REQ-`) over database sequences. `foundation/search.py`, API lookup and customer merge parse fixed prefixes. | No configurable prefix or width. Changing a constant would rewrite existing references. No stored reference snapshot. |
| Categories and tags | Customer `tags` and `industry` are free text. Equipment categories, project kinds, customer kinds, stages and workflow categories are fixed enums. | No managed registry, uniqueness, archive behavior or stable references. Existing fixed enums must stay fixed for authority and compatibility. |
| Basic typed fields | All forms have fixed fields. | No field definitions, typed values, validation, archive or history behavior. |
| Settings revision, preview, audit, restore, portable file | Workflow recipes have versioned revisions, simulation, signed preview, reason and audit (`workflows/api.py`, `workflows/rules.py`). | No settings revisions, preview token, restore-as-new-revision, ledger projection or allowlisted portable import/export. |
| Workflow cards and escalation | `WorkflowBuilder.tsx` has numbered-style outcome cards for trigger, condition, type, dependencies, priority, waiting party, deadline, holidays and a stored-only `notify` flag. | No escalation rule, UI or scheduler evaluation. `notify` sends nothing and stays that way until 8.2. |
| Business hours and DST | `rules.local()` rejects a nonexistent fixed local time in the fixed zone. `rules.due()` handles hours, calendar days, business days, weeks and DST with tests in `workflows/test_rules.py`. | Deadline math is not pinned to a settings revision or configurable hours. Changing the global zone later would change old calculations if wired naively. |
| Manual and automatic tasks | `workflows/engine.py` and `active_work()` return state, deadlines, waiting reasons, evidence and dependents. Project board shows next-step text and revision review. | Source, next action and dependent effects are assembled inconsistently across screens. Escalation and explicit source are absent. Manual and automatic tasks are not always presented with the same context. |
| Overrides and provider authority | Workflow edits and revision apply require a reason. Verified criteria and outcome type cannot change in place. `service.execution` checks provider proof. | Add tests that settings changes, a reason or a workflow revision never replace provider proof or fresh authority. Extend override reasons to every manual override path. |
| Parallel domain and hosting; preview target | `rules.CONDITIONS` supports `Needs domain`, `Needs hosting` and `Has *`; `test_rules.py` covers skipping a false condition. `core/synthetic_kickoff.py` uses reserved `example.org` preview domains and a 72-hour preview action. | No end-to-end four-combination scenario, no settings-backed preview policy and no explicit guarantee that the preview target is independent of domain and hosting outcomes. |
| Service scenario | `service/tests.py` covers verified orders, mixed coverage, billing review, closure and a blocked archive with billing due. | No single scenario with multiple orders, mixed coverage, billing review and an outstanding balance after ticket closure, combined with settings and workflow checks. |

## 4. Boundaries, permissions and audit

| Area | Who may read | Who may change | Guard |
|---|---|---|---|
| **Business settings** | Both roles through `BusinessAccess` after operating access checks. | Both roles through `BusinessConfiguration`. | This matches the existing rule that templates and future operational settings use the same authority as workflows. |
| **Your profile** | The signed-in account only through `PersonalAccess`. | The signed-in account only. | Theme, landing page and recent-activity visibility stay personal. Do not move them into business settings. |
| **Admin / System details** | Administrator only through `Administration`. | Administrator only. | Platform identity, accounts, provider credentials, worker setup, hostnames and activation state never move into business settings. |
| **Settings history** | Both roles through `BusinessAccess`. | Nobody edits or deletes history. | Changes, restores and imports append a new revision with actor, UTC time and reason. |
| **Logo and public brand** | Signed-in users; signed-out sign-in page gets a minimal public projection. | Both roles through `BusinessConfiguration`. | Public data is limited to business display name, logo version and accent. No contact, legal, default, field or history data is public. |

Rules:

- All settings calls need a valid session and CSRF token. Writes use JSON except the logo upload. New writes are rejected for retired, disabled or password-change-required accounts by existing policy.
- Every save, restore and import requires a nonblank reason, up to 500 characters. The reason documents the change. It never changes provider evidence or permissions.
- Settings contain no secrets. Provider credentials and connection mappings stay in existing encrypted integration storage and are never copied into settings, exports, previews or logs.
- Full settings revisions are kept in an append-only table. The common audit ledger stores only metadata: revision ID, version, source, changed section names or keys, a content digest and actor linkage. Do not put configuration content, terms text, contact data or logo data in business replay metadata. This follows the architecture rule against configuration content in the business projection.
- Settings changes take effect only after save. Existing records, accepted provider documents, completed tasks and queued deadlines are not rewritten.

## 5. Settings model and revision contract

### 5.1 Storage and identity

Add a dedicated Django app, `configuration`, with these tables:

1. **`SettingsRevision`** — immutable business settings revision. Fields: UUID, monotonic integer `version` (starts at 1), `schema` integer, `document` JSON, actor FK, UTC `created`, `reason`, `source` (`edit`, `restore`, `import`), optional `restored_from` FK and SHA-256 digest of canonical JSON. One current head is the highest version. No update or delete paths. A database trigger protects rows, following existing append-only patterns.
2. **`CategoryDefinition`**, **`TagDefinition`** and **`FieldDefinition`** — identity and scope records for definitions. Each has a permanent UUID, stable human `key`, scope, type where applicable, and creation metadata. Definition content changes are recorded in `SettingsRevision`; each revision carries the full active/archived state. The UUID is internal. Portable files use the stable key, never the UUID.
3. **`RecordClassification`** — optional managed category or tag assignment to one business record. Stores record type, record UUID, definition UUID, kind, and a snapshot of the key and label chosen at assignment. Unique on record type, record UUID, kind and key. Module save paths check record ownership and write these rows in the same transaction as the record change. Customer merges move them to the survivor and deduplicate.
4. **`TypedFieldValue`** — optional typed value for one record and field scope/version. Stores record type, record UUID, field UUID, field key, type, definition version, typed value and a label snapshot. Unique on record type, record UUID and field key. Values are written in the record save transaction and carry the record's history and version checks.
5. **`SettingsLog`** — protected append-only source row for the audit ledger, with actor, reason, changed keys, digest and revision FK.

No secrets, provider mappings, record data, accepted documents or workflow recipes are stored in `SettingsRevision`.

### 5.2 Document shape

One validated JSON document holds the current configuration. The server validates every field; it never evaluates input as code.

| Section | Contents | Validation and defaults |
|---|---|---|
| `schema` | `1`. | Reject any other value. Unknown top-level or nested keys are rejected. |
| `business` | Display name, legal name, business email, phone, website, address lines. Display name is required. | Length limits, existing website validator, no markup. Seed display name `Jasper IT Solutions` to preserve current sign-in text. Product name `Jasper One` stays fixed as the platform name. |
| `branding` | Accent choice from a design-system allowlist; optional logo asset reference. | Accent must pass contrast checks in light and dark themes. No arbitrary CSS, HTML or SVG. Logo is stored separately and is not in the settings document. Seed `default` accent. |
| `locale` | `timezone`, `currency`, `locale`. | Valid IANA timezone through `ZoneInfo`. `currency` must be `USD`; reject anything else. `locale` stays `en-US`. Seed timezone `America/New_York` to match current behavior. |
| `hours` | Seven weekday entries with zero to two local `start`–`end` intervals, plus holiday dates with optional labels. | Times are `HH:MM`; `24:00` is allowed only as an end. Intervals must be ordered and non-overlapping. Closed days use no intervals. Reject overnight intervals in this increment. Holiday dates are unique ISO dates, maximum 120. Seed every day `00:00`–`24:00` and no holidays so existing deadline math stays unchanged. |
| `defaults` | Service defaults (priority, category key, follow-up period), pricing defaults in USD cents, default deposit percentage, default quote validity days, business terms text. | All values are optional unless later required by the owner. Validate keys against active definitions and scopes. Percentages are whole numbers from 1 to 100; quote validity is 1–365 days when set; money is nonnegative integer cents. Seed no rates, no terms and no expiry. Never invent legal terms. |
| `numbering` | One entry per record type: `customer`, `equipment`, `project`, `service_ticket`, `service_order`, `service_intake`. Each has `prefix` and `min_width`. | Prefix is 2–8 uppercase letters or digits with at least one letter. Width is 6–18. Prefixes are unique case-insensitively within and across the six types, and must not use reserved `JO7` or `SYS`. Seed current prefixes and width 6. |
| `categories` / `tags` | Lists of definitions with stable `key`, scope, `label`, `archived`. | Keys are lowercase slugs with underscores or hyphens; labels have length limits. Unique key and case-insensitive unique label within collection and scope. Scopes come from the allowlist in section 6. |
| `fields` | Lists with `key`, scope, `label`, `type`, `required`, optional constraints, `archived`. | Types: short text, long text, number, date, yes/no, single choice. Constraints are finite: max length up to 2000, bounded decimal range, ISO date format, up to 50 unique choices. A field key and type are immutable once used. |
| `preview_policy` | Local preview base domain and target pattern. | Stored outside the portable export. Only reserved development domains are accepted in this increment. No DNS or publish action exists. |

The `SettingsRevision.document` contains the full validated state. A future schema migration must be a pure server-side upgrade with tests. Import rejects unknown schema versions instead of guessing.

### 5.3 Preview, save, restore and concurrency

- **Preview** validates a proposed document or import and returns a structured diff: changed sections and keys, before/after display values, dependency warnings, uniqueness errors, archive impact, and numbering examples. Preview is read-only and never advances sequences or writes rows.
- The server signs a preview token using the existing signing helper with a 15-minute lifetime. The token binds actor, base version, canonical document digest, operation and import format. Apply requires the same token, `confirmed: true` and base version.
- **Save** inserts a new revision in one transaction after locking the current head row and checking the base version. A stale base version returns 409 and makes no change. A concurrent second save therefore fails cleanly instead of overwriting.
- **Restore** copies a selected historical revision into a new revision. It never rewinds the version number or edits past rows. References to archived definitions return when the restored document marks them active; existing record assignments were never deleted.
- **Import** follows the preview/apply contract in section 7.
- All mutations take the existing workflow writer discipline: lock, validate, write revision and protected log together, then return the new head. No external call occurs inside the transaction.

## 6. How settings affect records and screens

### 6.1 Business identity, branding and timezone

- Add **Business settings** at `/business/settings` for both roles. It is not under **Admin**. Add a navigation entry next to **Workflows**. Keep **Your profile** and **Admin** where they are.
- Split branding into two layers: fixed platform name `Jasper One` and configurable business display name. Use the business name in sign-in context, page title suffix and business-facing labels. Keep the header product mark as **Jasper One** unless the owner later decides otherwise (U7).
- The signed-out sign-in page fetches a minimal public brand projection: display name, logo version URL and accent token. It falls back to `Jasper One` and `Jasper IT Solutions` if the request fails. No business contact details or settings data are public.
- Logo upload accepts PNG, JPEG or WebP up to 2 MiB and a bounded pixel count. The server decodes, applies EXIF orientation, strips metadata, limits dimensions and re-encodes to PNG or JPEG. Reject SVG, HTML, animated content and malformed images. Store immutable content-addressed bytes under `/var/lib/jasper-one/branding/` with restrictive permissions. Serve the active logo through a read-only public endpoint limited to that image, and past logo versions through authenticated access, with `nosniff` and immutable cache headers. Keep the previous logo until the new revision commits.
- Replace hardcoded `America/New_York` and **Eastern** labels with a shared server-provided business calendar label and IANA zone: workflow builder, workflow workspace, Service scheduling and follow-up fields, overview dates, equipment warranty dates and Readiness timestamps. Calendar-only dates keep their day in every timezone (D17). UTC storage and existing timestamp rules do not change.

### 6.2 Hours, deadlines and daylight saving

Business hours apply only where the configured calendar is actually used. Legacy workflow revisions keep current behavior until explicitly revised.

- **Existing recipe revisions** have no calendar pin. They continue to use `America/New_York`, weekends, their own holiday list and current wall-time business-day math. Do not seed or backfill a pin.
- **New and revised recipe revisions** pin the current settings revision (UUID) and a resolved calendar snapshot: timezone, weekly hours and holiday union. Save stores the pin in the immutable recipe spec. Simulation uses that pin. Editing settings later does not change the recipe or queued tasks. Applying a new calendar to active work requires a reviewed workflow revision.
- **Deadline rules** for pinned revisions:
  - `Hours` stays elapsed real time. A DST change does not add or remove elapsed hours.
  - `Calendar days` and `Weeks` keep local wall time in the pinned zone, as today.
  - `Business days` counts open weekdays excluding pinned holidays. Land at the same local wall-clock time when it is inside an open interval. Otherwise roll forward to the next opening. This is provisional (U1).
  - `Fixed` accepts a valid local time in the pinned zone. Reject a nonexistent local time during a DST gap, as today. An ambiguous fall-back time uses the earlier occurrence (`fold=0`), as today. Fixed times outside open hours are allowed with a builder warning; never shift them silently.
- Weekly interval boundaries resolve deterministically during DST changes: a nonexistent boundary moves to the first valid local time at or after it; an ambiguous boundary uses the earlier instant. Tests cover both transitions and a non-US zone.
- Use one shared pure calendar module so workflow rules, Service follow-up dates, overview **today**, equipment warranty **today** and UI labels cannot drift.
- Escalation uses the task revision's pinned calendar. Holds pause escalation (see section 8.3).

### 6.3 USD and defaults

- USD stays the only currency. The settings field documents that fact and rejects any other value. Format money with the existing USD conventions. No conversion or exchange rate exists.
- Service defaults prefill new draft forms only: default priority, active Service category and follow-up period. They never set status, billing disposition, approval or provider proof.
- Pricing defaults are optional USD cent values used as draft suggestions. Proposed field set (U3): labor rate, after-hours rate and service-call fee. Seed all empty. Do not invent actual rates or automatic totals. Provider documents remain financial authority.
- Default deposit percentage prefills a new kickoff template only. Each saved template still stores its own whole percentage, and each kickoff still checks the exact provider deposit amount. A settings change never alters an existing template or qualifying evidence (U11).
- Terms are optional plain text entered by the owner. Seed empty. Never generate legal wording (O07). When a later authorized provider draft uses them, snapshot the settings revision and text into that draft request. Existing accepted terms and signed provider documents are never edited (U4).
- Default quote validity days prefill a local draft suggestion only. The provider owns a quote's actual expiry. No countdown or expiry authority is invented locally (U5).

### 6.4 Display numbering without rewriting references

- Add a persisted immutable `reference` string to Customer, Asset, Project and Service Record records, plus a nullable reference-revision marker. A data migration fills existing rows with their current codes (`CUS-000001`, `EQ-000001`, `PRJ-000001`, `TKT-000001`, `WO-000001`, `REQ-000001`). Existing references therefore stay identical.
- Creation formats the active numbering policy once and stores it with the record. Later settings changes never recompute existing references. Database serial numbers and sequences stay unchanged and never rewind. Keep minimum width at 6 or more, matching the owner rule for permanent customer references.
- Enforce reference uniqueness per record type and prefix uniqueness across the six types. Preview shows example formats from sequence state without consuming sequence values; examples are not reservations.
- Keep existing API display fields (`number`, `code`) returning the stored reference. Add the numeric serial where an API needs it. Never trust a client-supplied reference.
- Update exact-reference lookup, universal search SQL, customer merge source parsing and suggestion/open paths to match the stored reference and configured prefixes instead of only `CUS-`, `EQ-`, `PRJ-` regexes. Old and new references remain searchable and usable for linking.
- Existing references are immutable. A prefix change applies only to records created after the revision. No bulk rename operation exists.

### 6.5 Categories, tags and typed fields

- Scope allowlist: `customer`, `opportunity`, `equipment`, `project`, `service_ticket`, `service_order`. Each category, tag and field belongs to one scope. Scope and key are immutable after first use.
- Existing fixed business enums stay fixed: relationship status, opportunity stage, customer kind, equipment category, project kind, workflow module/category, ticket and order states. They protect authority and history. Managed categories and tags are additive; they do not replace those enums.
- Existing free-text `Customer.tags`, industry and source remain untouched and continue to filter as today. Do not auto-convert them. Operators may add managed tags and categories alongside them. Search and reporting use for managed values belong to Stage 8.3, not this increment.
- Definition edits are settings revisions. Changing a label does not rewrite record snapshots. Archiving removes the definition from pickers but keeps stored assignments readable. Deletion is impossible. Preview lists record usage before archive; a default that still references an archived or missing definition blocks apply.
- Typed fields cover the allowlist scopes. Allowed types are limited as in section 5.2. Required means enforced when a record is created after the revision. Existing records without a value stay valid and show an optional missing hint; saving an unrelated historical field does not fail because of a new required field. Editing the field value uses the active definition.
- Field key and type are immutable once used. Constraint and label edits create a new definition version. Stored values keep the definition version and label snapshot. Archiving keeps values readable; editing requires restoring the definition. Records never lose saved values. No file, relation, computed or code fields in this increment.

## 7. Portable configuration

Use one allowlisted JSON file for Stage 8.1 business settings. Workflow recipes, records, users and provider data are excluded.

**Included:** schema version, business identity text fields, accent choice (not logo bytes), locale and timezone, weekly hours and holidays, portable defaults and numbering policy, and category, tag and typed-field definitions with their stable keys and archived state.

**Excluded:** database IDs, UUIDs, record identifiers and values, reference serials, logo bytes, local preview base domain, personal preferences, accounts, credentials, secrets, provider connections and mappings, integration setting IDs, development hostnames and identifiers, activation state, cutoffs, audit rows, revision actor/time metadata and workflow recipes (U8).

**Rules:**

- **Export** is an authenticated download with attachment headers and `no-store`. It contains canonical JSON, `schema: 1`, and a file format marker. It never includes hidden sections or local-only values. Both roles may export because both may read business settings.
- **Import preview** accepts a bounded JSON body (maximum 256 KiB, depth limit, no NaN or Infinity, numbers must not be booleans). It validates schema, types, ranges, uniqueness, dependencies, prefix collisions, choices, dates and timezones, then diffs against the current head. Unknown keys, duplicate keys, unknown scope, incompatible field type for an existing key and invalid dependencies fail closed with a specific message and no write.
- **Apply** requires the signed preview token, base version and confirmed flag. It applies portable sections as a whole in one new revision. Local-only sections stay unchanged. Definitions missing from the import are archived, not deleted; record snapshots and values survive. Existing definitions with the same key must have the same scope and type. New definitions match by key, never by UUID.
- Imported numbering applies to future records only. Imported defaults apply to future drafts only. Imported terms apply to future provider drafts only and never rewrite accepted terms. Nothing in an import calls a provider, sends mail, changes records or enables activation.
- Invalid imports, stale previews, concurrent edits and unchanged historical records are explicit acceptance tests (section 10).

## 8. Workflow actions

### 8.1 Builder cards

Keep the Stage 7.5 builder structure: **Basics**, **Trigger**, **Actions**, **Review**, side panel or full-screen edit, unsaved-change guard, module and trigger locks on revision, and dependency warnings. Extend it as follows:

- Number outcome cards in order (1, 2, …). Each card shows trigger context, outcome condition, type, title, dependencies, priority, waiting party, deadline mode and escalation summary. The edit panel contains the same fields. The trigger and workflow-level condition stay visible with the cards.
- Add an optional **Escalation** section per outcome: unit (`Hours` or `Business days`), amount 1–3660, and anchor (`Deadline` or `Activation`). Empty means no escalation. Validation rejects unknown units, zero or negative amounts and oversized values.
- Simulation returns deadline (UTC and local), escalation time when calculable, skipped reasons, prerequisite states and dependency order. Review shows before/after deadlines, state changes and escalation changes before save or revision apply.
- Keep `notify` as stored preference only until Stage 8.2. Label it clearly as not delivered yet. Escalation evaluation in 8.1 does not send mail or push.

### 8.2 Calendar pinning and scheduler

- Add an optional `calendar` object to new recipe specs: settings revision UUID, timezone, resolved hours and holidays. Validation requires it for new kickoff and revision saves that opt into business hours; legacy recipe specs without it remain valid and unchanged. `rules` always receives the effective calendar; no request reads the mutable head during deadline math.
- New task config stores escalation settings. Add `escalated` UTC timestamp (nullable) to `Task`. No escalation is backfilled for existing tasks.
- The existing workflow timer evaluates open tasks under the existing transaction and row-lock pattern. A task escalates when its threshold has passed relative to the configured anchor and current deadline, its own revision is current, and it is not on hold. Record exactly one `workflow.escalated` log entry per task, set `escalated`, and enqueue the internal workflow event only where the recipe already allows it. Do not send messages or change provider evidence.
- If a deadline is edited before escalation fires, recompute the threshold from the current deadline; keep `original` unchanged. If already escalated, keep the escalation timestamp and history. A new revision may update future escalation policy; preview shows effects, and apply never duplicates an already fired escalation.
- Holds suppress firing. When a hold resolves, a passed threshold may fire once on the next scheduler run. Waiting on a customer or prerequisite does not suppress escalation by itself; surface the waiting party and next action. This is provisional (U9).

### 8.3 Manual and automatic work together

- Create one server projection for workflow tasks used by the project workspace, **Active work**, Service and revision review. Manual and automatic tasks appear in the same groups and sorting. Each card has a server-issued **Manual** or **Automatic** label; clients do not infer it.
- Each task exposes: source (`origin`, actor when known, recipe name/revision, signal or provider source), next action, original deadline, current deadline, current state and hold/waiting reason, priority, waiting party, escalation state, blocking prerequisites and dependent outcomes. Next action is computed on the server with permitted-action checks and links to the target when allowed. Restricted, archived or held records show why instead of an active link.
- Source and next action come from stored data and current permissions. Never expose provider secrets, raw evidence or restricted customer data. Existing fields stay for compatibility; new fields are additive.
- History keeps before/after safe metadata, actor, reason, revision, and task version. Applying a revision updates only eligible active tasks, as existing code does. Closed outcomes retain completion history and are never repurposed.

### 8.4 Overrides and provider authority

- Require a nonblank reason for every manual override that changes state, deadline, priority, waiting party, cancellation, hold resolution or manual completion. Record before/after values and the reason in the same transaction. Blank reasons fail validation.
- A reason is documentation only. It never completes a provider-verified action, substitutes for Inkvoice deposit verification, DocuSeal execution or website release checks, changes protected criteria, or lets a manual event satisfy a verified outcome.
- Keep existing guards: verified criteria and outcome type cannot change in place; removed active actions must be manual; closed outcomes cannot be repurposed; stale task versions and revised review tokens fail with 409.
- Settings edits, imports, restores and numbering changes never satisfy evidence or alter task criteria. Tests assert this for workflow completion and Service approval, completion, closure and billing review.
- Provider freshness and customer restriction checks stay on every provider-dependent transition and retry. A workflow reason cannot bypass them.

### 8.5 Parallel domain and hosting and preview target

- Prove all four combinations from `Needs domain` / `Needs hosting`: both, domain only, hosting only, neither. Only applicable tasks are created; skipped outcomes stay skipped and never block dependents. With both, the two tasks are independent unless the operator explicitly adds a dependency.
- Preview target policy is a local settings section, excluded from portable files. Development accepts only reserved `.example.org` or `.example.test` base domains. The target is derived once per synthetic website project from the project identity and policy, checked for collisions, and recorded as the local test site. It must differ from the customer's real domain and must not wait for domain or hosting outcomes.
- The preview action remains an internal operator action. It never publishes, contacts DNS or hosting, or claims the preview is reachable. Existing JO7-02 and JO7-16 targets and records stay unchanged. Revision apply does not change an existing preview target unless a reviewed change explicitly shows it (U8).

### 8.6 Service proof scenario

Add one end-to-end synthetic test with:

- One service request linked to one customer, with two work orders.
- Mixed coverage lines across billable, covered, non-billable and unresolved choices, with provided authority proof for approvals.
- Billing review produced for the qualifying order, with exactly one task for that outcome.
- Ticket closure while an outstanding balance remains on an order. Closing the ticket must not mark billing resolved or paid. **Billing review** stays open, and archive or final done remains blocked with the existing billing-due message.
- Verified provider payment clears the obligation. A reason or settings change without provider proof does not.
- A settings change (defaults, terms, numbering, hours) after the records exist leaves the ticket, orders, lines, accepted evidence and existing references unchanged.

### 8.7 API and screen summary

- Add `/api/business/settings` for authenticated read, revision history, preview, save, restore, import preview, import apply and export. Use JSON parser, CSRF/session, permissions from section 4, size limits and the signed preview contract. Add a multipart logo operation only for the dedicated upload; never combine it with JSON mutation.
- Add a minimal signed-out brand read. Keep all other settings endpoints authenticated.
- New screen `/business/settings` with sections **Business**, **Branding**, **Hours & calendar**, **Service & pricing defaults**, **Numbering**, **Categories & tags**, **Typed fields**, **Portable configuration** and **History**. Use cards, explicit labels, inline errors, diff preview, confirm step and reason field. Follow the design system for keyboard access, focus return, 44 px targets, 320–1440 width and both themes.
- Extend record forms with optional managed classification and typed-field sections for allowlisted scopes. Do not break existing fields or filters.
- Extend workflow builder, active work and project/Service task views with numbering, escalation, calendar label, Manual/Automatic label, source, next action, original/current deadlines, dependents and escalation state. Replace hardcoded **Eastern** labels.
- Keep **Admin** and **Your profile** unchanged in permission and scope. Add a link from settings history to audit metadata only; do not expose raw configuration through the ledger.

### 8.8 Workflow settings UI safeguard

The workflows module must be beautiful and functional. Before it closes, each workflow screen must present the right options in a clean layout. A screen fails this gate if it shows too many choices at once, if a choice is unclear, or if a choice does nothing.

- **No stub controls.** Each shown option saves, reloads and changes real behavior. The engine uses it, and a test proves it. Hide a control that does not apply, or move it to the deferred list with a reason.
- **Curated options.** Show only the options the workflow needs now. Put the rest in a collapsed **Advanced** group. Group fields by purpose: **Trigger**, **Conditions**, **Actions**, **Time and calendar**, **Escalation**, **Tasks**, **Notifications**. Keep about 7 fields visible in each group. Start with a sensible default, so a simple workflow needs only a few clicks.
- **Plain help text.** Use plain names, not internal keys. Each choice gets one short line that says what it does. Each input gets a label, a visible limit or example, an error next to the field that says how to fix it, and a plain-English preview before save.
- **Clean layout.** Reuse the project's layout, spacing, colors and field styles. Use one aligned grid, clear section headings, one primary button (**Save**) and enough white space to scan the screen. Do not nest boxes or crowd controls. The screen works at normal desktop width with no sideways scroll, and adapts to available container width.
- **Closeout check.** Keep an options table in the module docs. Include one row for each workflow option: name, control, help text, default, where it is stored, where the engine uses it and the test that covers it. Do a visual review of each workflow screen and record the result. Any missing row, unclear choice, dead control, crowded screen or untested option blocks closeout of the workflows module.

## 9. Migrations, jobs, failure cases and recovery

### 9.1 Migrations

All migrations are additive. No existing sequence, UUID, audit row, accepted document or task is rewritten.

1. Create `configuration` tables and append-only protections. Seed revision 1 with compatibility values: business name `Jasper IT Solutions`, default accent, `America/New_York`, always-open hours, empty holidays, no rates or terms, current prefixes at width 6, and empty definitions. Seed through the same validator used by the API.
2. Add immutable `reference` and nullable numbering-revision markers to Customer, Asset, Project and Service Record. Backfill with the current formatted codes in one migration. Add uniqueness constraints after checking counts and duplicates. Keep database serials and sequences unchanged.
3. Add classification, typed-value and settings-log tables. No conversion of existing free-text tags, industry or fixed enums.
4. Add `Task.escalated` and no backfill. New config fields live in existing JSON specs/tasks. Existing recipes keep no calendar pin.
5. Add ledger projection mapping for `configuration.settingslog`. The projection carries revision ID, version, source, changed section names, digest and actor linkage only. Protected source reasons stay in the protected table, not in business replay metadata.
6. Register the app in settings, URL routing, test selection and runbook. Update backup verification to check settings history, references and definition/value preservation after isolated restore. Logo objects live under `/var/lib/jasper-one/branding/`, which is already in the runtime archive; verify their checksum in restore checks.

### 9.2 Jobs

No new worker or service. The existing workflow timer processes escalation using the current row-lock, retry and single-slot patterns. Settings save, preview, import and export run in request transactions or read-only requests. No job sends notifications, contacts providers or publishes previews.

### 9.3 Failure cases

| Case | Required behavior |
|---|---|
| Invalid timezone, DST-gap fixed time, unordered/overlapping hours, overnight hours, duplicate holiday | Reject with a field message; no revision. |
| Non-USD currency or malformed money | Reject. Money is integer cents; USD only. |
| Duplicate prefix, reserved prefix, bad prefix or width | Reject in preview/apply. Existing references stay untouched. |
| Duplicate category/tag/field key or label in scope; unknown or archived default dependency | Reject. Archiving a referenced default target is blocked until the default changes. |
| Missing required typed field on a new record | Reject the record save with the field label. Existing records are not invalidated. |
| Changing a used field's key or type; deleting a used definition | Reject. Only archive or new compatible revision is allowed. |
| Stale settings base version, concurrent save, expired or tampered preview token | Return 409 or 401/400 as appropriate; no partial revision. Reload and preview again. |
| Import oversized, deeply nested, wrong schema, unknown key, duplicate key, invalid JSON, incompatible existing key | Reject before write with a specific reason. No external call. |
| Missing, repeated or stale `confirmed` flag on apply | Reject. |
| Invalid, SVG, animated, oversized or metadata-heavy logo | Reject before replacing the current logo. |
| Escalation threshold invalid or duplicated after retry/revision | Reject invalid config; scheduler row lock and `escalated` marker keep one record. |
| Deadline edit before escalation; hold/resume around threshold | Recompute future threshold; original deadline unchanged; hold suppresses firing, resume can fire once. |
| Competing workers on one signal or task | Existing single-slot constraint and row locks yield one task obligation and one escalation. One worker may report a retryable conflict; no duplicate history. |
| Stale task edit or revision apply after new task change | Existing version/token checks return 409; no silent overwrite. |
| Provider evidence revoked or stale; reason supplied instead | Fail closed. Reason never substitutes for provider proof. |

### 9.4 Recovery

- A bad settings change is corrected by previewing and applying a new revision, or by **Restore** from a known-good revision. Never edit, delete or rewind history.
- Restoring a prior settings revision does not revert records, references, accepted terms or workflow revisions. Those are corrected only by permitted record, workflow or provider processes.
- A bad import archives definitions instead of deleting them. Restore reactivates them; record assignments remain. If numbering was changed, old references remain valid and new records keep their stored references.
- For workflow failures, keep the existing hold, failed-event retry and reviewed resume behavior. A settings restore does not resume a held task or replace evidence. Resume still requires current proof and a reason.
- After application rollback, additive tables and columns remain. Do not run reverse migrations that drop history. Note: an older application build does not read stored reference snapshots, so after any prefix change recover forward or restore numbering settings instead of rolling back the app to a hardcoded-prefix build.
- Backups must include PostgreSQL, `/var/lib/jasper-one/branding/`, runtime configuration and audit head. An isolated restore must verify settings revisions, references, typed values and audit continuity before any resume. Stage 10 carries full restore rehearsal where not yet recorded.

## 10. Test and verification plan

All checks run in isolated synthetic databases. None sends mail, calls a real provider or changes installed data.

### 10.1 Focused backend tests

- `configuration/test_schema.py`: document validation, unknown keys, USD-only money, hours and DST boundaries in at least two zones, holiday uniqueness, numbering examples without sequence use, category/tag/field key rules, canonical export excludes local-only and secret-like values.
- `configuration/tests.py`: both roles read and write; Administrator-only **Admin** remains separate; personal preferences unaffected; CSRF; preview token expiry/tamper; concurrent save conflict; restore creates a new revision; history immutability and ledger metadata only; import rejection cases (oversized, wrong schema, unknown key, duplicate key, invalid dependency, incompatible type, stale token, missing confirm); unchanged records after settings changes; numbering backfill and new-prefix creation; old and new references found by search, open and merge; category/tag archive and typed-field versioning; logo rejection and safe re-encode; forbidden access for retired/disabled/password-change accounts.
- `workflows/test_rules.py`: legacy and pinned calendar behavior, configured business hours, DST gap and overlap, fixed-time rejection, escalation math, parallel condition combinations, cycle checks, invalid templates.
- `workflows/tests.py`: escalation fires once under retry, hold/resume, deadline edit, revision apply, competing worker lock; source/next-action projection for manual and automatic tasks; reason required for each override; reason cannot complete verified outcomes; revision preview/apply binds task versions; stale edits return 409; one task per signal/outcome; preview target independent of domain/hosting and unrelated to customer domain.
- `service/tests.py`: section 8.6 scenario; settings changes leave history unchanged; provider proof remains mandatory for approval, completion, billing review and closeout.
- Migration tests: existing serials and references preserved; no migration drift; sequences unchanged; audit continuity after restore.

### 10.2 Browser and access checks

- Extend staged Chromium and WebKit checks with a settings suite covering read/edit/preview/confirm, restore, import error and import apply, stale conflict, logo fallback, light and dark themes, keyboard and focus, widths 320, 768, 1024 and 1440, and long labels.
- Extend workflow and project/Service browser checks for numbered cards, escalation fields, Manual/Automatic labels, source, next action, original/current deadlines, dependents and configured timezone label.
- Update `scripts/verify-access.sh` for **Business settings** access by both roles and separation from **Admin** and **Your profile**. Update `scripts/test.sh` to include the `configuration` app and migration drift.
- Add the section 8.6 scenario and the four domain/hosting combinations to the isolated workflow test script. Preserve existing Stage 7 workflow and Stage 7.5 UI checks.
- Run frontend build, Python lint and format checks on changed files, shell syntax checks, `git diff --cached --check` and `python3 logs/stage7/scan.py` for doc links. Record exact commands and results in the Stage 8.1 handoff after implementation.

### 10.3 Evidence rules

- Focused unit or database checks prove rules and transaction behavior. Browser viewport checks prove layout and keyboard behavior. Neither proves physical devices or live providers.
- Mocks may prove recovery and denial paths but are labelled synthetic. Do not claim installed evidence from source checks.
- Before install or deployment, update this plan's checklist and the handoff with actual results. Installation and production checks need separate owner authorization and follow existing backup and verification runbooks.
- Stage 10 keeps live-provider closeout, complete mailbox operations, provider writes, production activation, physical devices and owner acceptance. Escalation delivery is verified in Stage 8.2.

## 11. Requirement checklist

Status values: **Implemented** means code is on source and covered by isolated checks; **Verified** names the checks recorded in the handoff. Live providers, production installation, physical devices and owner acceptance remain carried to Stage 10, and notification delivery to Stage 8.2.

| ID | Roadmap requirement | Current state | Status |
|---|---|---|---|
| 8.1-01 | Separate Business Settings from platform Administration and personal preferences. | `/business/settings` available to both roles; **Admin** and **Your profile** stay separate. | Implemented · verified |
| 8.1-02 | Business identity and branding. | Business name, safe re-encoded logo, allowlisted accent and signed-out public brand projection; platform name stays fixed. | Implemented · verified · U7 unresolved |
| 8.1-03 | Timezone and hours. | IANA zone, weekly intervals, holidays, shared business calendar and compatibility seed. | Implemented · verified · U1 confirmed via O08 (2026-12-25); U2 owner values pending |
| 8.1-04 | USD, service and pricing defaults, deposits, terms, quote expiry. | USD-only defaults, prefill for tickets and kickoff templates, owner-entered terms and validity suggestion; provider draft wiring remains later scope. | Implemented · verified · U3–U5, U11 unresolved |
| 8.1-05 | Display numbering. | Stored immutable reference snapshots; prefix and width affect future records only. | Implemented · verified |
| 8.1-06 | Categories, tags and basic typed fields. | Managed additive definitions, snapshots, archive and record form sections; fixed enums unchanged. | Implemented · verified |
| 8.1-07 | Preserve immutable IDs, existing references, accepted terms and external authority. | Backfilled references, immutable history, no term rewrite, provider proof stays mandatory. | Implemented · verified |
| 8.1-08 | Validate dependencies and uniqueness. | Prefixes, keys, labels, defaults, field types, holidays, timezones and cycles validated with field errors. | Implemented · verified |
| 8.1-09 | Version, preview, audit and restore settings as new revisions. | Append-only revisions, signed preview, reason, metadata-only ledger and restore-as-new. | Implemented · verified |
| 8.1-10 | Validated portable configuration without records, credentials, mappings, development identifiers or activation state. | Allowlisted JSON excludes UUIDs, records, logo, secrets, mappings, preview domain, activation and workflows. | Implemented · verified · U8 unresolved |
| 8.1-11 | Test invalid imports, concurrent edits and unchanged historical records. | Backend, migration and browser cases cover invalid imports, stale conflicts and unchanged history. | Implemented · verified |
| 8.1-12 | Numbered editable cards with trigger, conditions, outcomes, dependencies, priority, waiting party, deadlines and escalation. | Builder has numbered outcome cards and optional escalation; priority chooser reviewed for clean desktop and mobile layout. | Implemented · verified · U9 unresolved |
| 8.1-13 | Simulation and reviewed application of revisions. | Simulation and signed revision review include escalation and pinned calendar. | Implemented · verified |
| 8.1-14 | Manual and automatic tasks together with source, next action, original and current deadline, history and dependent effects. | Shared server projection used by project, Active work and Service views. | Implemented · verified |
| 8.1-15 | Require reasons for overrides; never let a reason substitute for provider authority. | Reasons required on override paths; provider proof and protected criteria stay mandatory. | Implemented · verified |
| 8.1-16 | Prove parallel domain and hosting only when applicable, with an independent preview target under the selected policy. | Four combinations covered; local-only preview policy and reserved test target verified; no publish. | Implemented · verified · U8 unresolved |
| 8.1-17 | Test a service request with multiple orders, mixed coverage, billing review and outstanding balance after ticket closure. | `service.test_stage81` covers the scenario, provider payment, blocked closeout and unchanged history. | Implemented · verified |
| 8.1-18 | Exercise business hours, daylight-saving changes, retries, competing workers, hold/resume and stale edits. | Isolated backend tests cover DST, business hours, retries, locks, holds and stale edits; WebKit and physical devices remain unverified. | Implemented · backend verified |
| 8.1-19 | Verify exactly one obligation per qualifying outcome. | Single-slot constraint and escalation row lock cover retries and competing workers. | Implemented · verified |
| 8.1-20 | Workflow options pass the UI safeguard: no stub controls, curated choices, plain help text and clean layout. | Options table complete; controls save, reload and change behavior; action-editor overflow fixed after visual review. | Implemented · Chromium verified |
| 8.1-21 | Record the workflow options table and visual review before module closeout. | Table in [workflows](modules/WORKFLOWS.md#stage-81-options--0800-dev3); visual review recorded in the handoff. | Implemented · Chromium verified; WebKit blocked by host libraries |

## 12. Provisional choices and unresolved decisions

These are explicit decisions to confirm with the owner. Implementation may start with compatibility defaults and empty values; do not invent business values.

| ID | Choice | Proposed handling |
|---|---|---|
| U1 | How `Business days` lands outside open hours. | Confirmed as O08 and Stage 8.1 U1 on 2026-12-25: keep local wall time when inside open hours, otherwise move to the next opening. |
| U2 | Actual business timezone, weekly hours and holidays. | Seed compatibility values to avoid changing existing records. The owner supplies actual hours and zone in **Business settings**. |
| U3 | Exact pricing default fields and values. | Proposed optional labor rate, after-hours rate and service-call fee. No rates seeded. Confirm names and whether more fields are needed. |
| U4 | Business terms text. | Owner writes terms; seed empty; never invent legal wording. Confirm whether terms are notes, default quote terms or only provider draft input. |
| U5 | How quote validity and defaults reach future provider drafts. | Store and preview locally. No provider write or local expiry authority. Wire to provider drafts only when those writes are authorized. |
| U6 | Required typed fields and module-specific rules. | Support optional/required definitions; seed none. Owner confirms required fields and scopes. |
| U7 | Business name placement versus platform name. | Keep **Jasper One** product mark; use business display name in sign-in and page context. Confirm if the header mark should also change. |
| U8 | Scope of portable configuration and preview policy. | Stage 8.1 excludes workflow recipes, logo bytes and local preview base domain. Real preview domains and publishing remain Stage 10. Confirm whether workflow definitions belong in later portability scope. |
| U9 | Escalation behavior without notifications. | 8.1 records one escalation state and shows it in active work; holds suppress; no message or reassignment until 8.2. Confirm escalation target and delivery rules in 8.2. |
| U10 | Live-provider and physical-device qualification. | Carried to Stage 10. No Stage 8.1 test may claim them. |
| U11 | Default deposit percentage versus per-template percentage. | Settings default only prefills new kickoff templates. Saved templates and qualifying provider evidence keep their own percentages. Confirm. |

## 13. Implementation order

Implement in reviewable slices after this plan is accepted:

1. **Settings foundation.** Create `configuration` app, schema validation, append-only revisions, signed preview, permissions, audit metadata projection, seed revision, API, **Business settings** shell, history, restore and portable import/export. Add core tests and access checks.
2. **Settings effects.** Wire branding, timezone/calendar, defaults, stored numbering references with migration, categories, tags, typed fields and record form sections. Update search and reference lookup. Add unchanged-history and concurrency tests.
3. **Workflow actions.** Extend builder cards and validation with escalation; pin calendars on new/revised recipes; add scheduler escalation with locks and holds; unify the task projection; enforce override reasons and provider-authority denial tests; add parallel domain/hosting and preview-target scenarios.
4. **Service scenario and UI checks.** Add the multiple-order mixed-coverage scenario, browser suites, access script updates and documentation. Record results and remaining carryovers. Do not install, deploy or activate without separate authorization.

## 14. Definition of done for the increment

- Every checklist row is marked implemented and verified, or has an explicit unresolved decision with no false claim.
- Existing records, references, accepted terms, completed tasks, JO7-02, JO7-16 and Stage 7 evidence are unchanged by tests.
- Stage 7 and Stage 7.5 backend, workflow, access and browser checks pass with the new work.
- New tests cover invalid imports, concurrent edits, DST/hours, retries, competing workers, hold/resume, stale edits, one obligation per outcome, override reasons without authority, and the Service and domain/hosting scenarios.
- The workflows module passes the workflow settings UI safeguard in section 8.8: all shown options are real, the options table is complete, and the visual review is recorded. Chromium visual review passed; WebKit remains blocked by missing host libraries.
- Settings revisions, history and portable files contain no records, credentials, mappings, development identifiers or activation state.
- The handoff records what was built, exact checks run, and that live-provider, mailbox, provider-write, production, physical-device and owner-acceptance checks remain carried to Stage 10 (and notification delivery to Stage 8.2).
