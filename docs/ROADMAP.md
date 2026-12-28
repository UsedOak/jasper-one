# Build sequence and acceptance gates

Proposed engineering sequence, not independent product authorization. Each milestone is a coherent tested vertical slice; avoid trying to build every module at once. Owner controls acceptance and material scope changes.

| Stage | Deliverable | Gate / evidence |
|---|---|---|
| 0 Foundation | Private GitHub source, baseline VM backup confirmation, native installer scaffolding, pinned dependencies, CI/test structure, versioning | Clean install/re-run on authorized disposable dev VM; no secrets or unrelated host changes |
| 1 Application core | Real branded login, admin setup, Django/Postgres, responsive shell, themes, fictional dashboard, health/version | Login/session/authorization tests, DB persistence, desktop/iPhone/iPad layouts, install from repo |
| 2 Customer core | Customer/contact/location IDs, relationships, workspace, pipeline, activity | Create/edit/archive, stable IDs, association validation, audit, no auto-create from unknown sources |
| 3 Storage/forms | Visual file manager, safe previews, versions, shared links, template library, export foundations | Integrity/permissions/traversal tests, correct archives, no duplicate file copies, no excluded functionality |
| 4 Asset/config | Equipment, warranties, QR import/link, config backup vault | Scan conflict/assignment tests, warranty date accuracy, history/secure access, no network probing |
| 5 Projects | Website/infrastructure workflows, galleries, handoff, approved preview provisioning | Distinct WordPress/static workflows, explicit publish/unpublish, public-only test restrictions, no customer portal |
| 5.5 Access | Protected Administrator, Power Users, profiles and Admin | Migration, session revocation, immutable attribution, two-user conflicts and responsive role tests |
| 6 Service | Intake parser, tickets/work orders, approval/coverage links | Synthetic Gmail intake, dedupe/review, authorization gate, service history, no client-facing report |
| 7 Integrations | Gmail, Inkvoice, DocuSeal adapters and local synced views | Verify actual API contracts; cutoff tests, retries/reconciliation, external writes disabled unless separately authorized |
| 8 Operations | Extend the Stage 5 workflow engine, tasks, push, search, dashboards/reporting, secure vault | Persistent urgent banners, override reasons, end-to-end task verification, no secret leaks, mobile parity |
| 9 Administration | Backup/restore, storage/health, release tools, Development Center | Restore on isolated environment; repeatable upgrade, rollback/recovery plan, real version/status |
| 10 Qualification | Integrated acceptance, security, performance and recovery | Full clean-install/reinstall rehearsal, owner visual acceptance, no critical failures, complete v1.0 docs |
| 1.0 Production | Clean owner-controlled install and activation | No dev data; verified release, backup destination/key, admin recovery, integration readiness/cutoff; revoke Codex access |

## Required cross-cutting checks

Stage 5.5 establishes permanent shared access policies. Stages 6–10 must separately verify business use, business configuration, personal settings and Administrator-only infrastructure. Test both roles and sensitive projections before release. Stage 6 implementation is authorized within the development scope below.

Introduce security/audit/search/event/backup foundations at first relevant stage, not delayed until the final row. Automated tests for validation, authorization, cross-record links, migrations, jobs and error paths. Contract tests with fake external services; only authorized sandbox/live checks with clear distinction. Responsive UX at each stage. Synthetic fixtures must never run in production. Check known failure modes: duplicate events, late events, network outage, malformed documents, ambiguous matches, backup failure, interrupted install/migration, untrusted QR, private address URL, offline draft conflict and permission denial. Record evidence in changelog; no pass without verification.

## Per-revision workflow

Read AGENTS and relevant docs; state scope and plan; implement; run tests and inspect UI; verify install reproducibility for meaningful changes; commit with descriptive message; update changelog and Development Center data; report what changed, commands/results, actual deployment/version, incomplete/broken items, risks and next stage. No undocumented VM-only tweaks. Owner approves major design deviations. Keep implementation docs concise during development; at v1.0 complete install/admin/operator/API/recovery manuals.

## Stage 8 onward

Use this section to plan and execute the specific stage the owner requests. The subdivision below is engineering guidance. It grants no new implementation, deployment, external access or production authority. Older stage stops below are historical once superseded. Read [the handoff](DEVELOPMENT.md#current-development-handoff), [decisions](DECISIONS.md), [scope](PRODUCT_SCOPE.md), [design](DESIGN_SYSTEM.md), [roles](modules/ACCOUNTS.md), [business modules](modules/BUSINESS_MODULES.md) and [recovery](SECURITY_RECOVERY.md) alongside the relevant module contract.

For each increment, compare existing behavior with the requirements first. Identify gaps, affected records, permissions, migrations, jobs, screens, failure cases, tests and recovery steps. Write the technical plan in the repo and carry out authorized work without requiring a second planning brief. Keep a checklist mapping each requirement to code, evidence or an explicit unresolved decision. Record provisional choices as such. Never silently drop a carryover or treat a mock result as installed evidence.

### Entry from Stage 7

Preserve the integrated Stage 5 workflow and Stage 6 Service walkthroughs deferred to Stage 7. Check the active branch handoff for pending installed-provider tests. Separate authentication, retrieval, association, reconciliation, workflow effects and delivery evidence. Continue independent synthetic work when authorized. Keep dependent operations blocked wherever live evidence or owner policy is missing.

- Gmail owns correspondence and verified structured website intake. Preserve Prospect routing, deduplication, restricted records and unmatched review. A sender, message body or attachment cannot establish financial or signing authority.
- Inkvoice owns quotes, revisions, acceptance, invoices, payments and balances. DocuSeal owns agreements, signer roles, execution and signed documents. Verify independently through provider APIs using durable account-scoped IDs. Use authenticated events where supported and recover missed changes through reconciliation. Never require pasted share URLs or provider email parsing. Explicit ID linking remains available for reviewed associations.
- Enforce the trusted creation cutoff independently of email history and update dates. Check account, environment, customer, scope, revision and freshness. Require all required signatures and applicable payment and acceptance evidence. Hold ambiguous or changed evidence for review. Preserve prior decisions and completed history. Keep provider writes separately gated.
- Demonstrate both arrival orders, duplicates, downtime, missing signatures, partial payment, reversal, revised scope, wrong customer and pre-cutoff updates. A valid case releases once. No other case may authorize work prematurely. Keep percentages, freshness intervals, manual payment exceptions and deadline anchors provisional until confirmed.

### Stage 8 · Operations

[Final source and qualification boundaries](STAGE-8-FINAL.md) · 0.8.0-dev.17. Includes dev.15 remediation and dev.16 owner revisions. The owner closed Stage 8 and authorized Stage 9.

#### 8.1 Business settings and workflow actions

Technical plan: [Stage 8.1 plan](STAGE-8.1.md).

Separate Business Settings from platform Administration and personal preferences. Support business identity, branding, timezone, hours, USD, service and pricing defaults, deposits, terms, quote expiry, display numbering, categories, tags and basic typed fields. Preserve immutable IDs, existing references, accepted terms and external authority. Validate dependencies and uniqueness. Version, preview, audit and restore settings as new revisions. Allow a validated portable configuration without records, credentials, mappings, development identifiers or activation state. Test invalid imports, concurrent edits and unchanged historical records.

Extend [the existing workflow engine](modules/WORKFLOWS.md) and scheduler. Use numbered editable cards with trigger, conditions, outcomes, dependencies, priority, waiting party, deadlines and escalation. Support simulation and reviewed application of revisions. Surface manual and automatic tasks together with source, next action, original and current deadline, history and dependent effects. Require reasons for overrides. Never let a reason substitute for provider authority.

Prove parallel domain and hosting actions only when applicable, with an independent preview target under the selected policy. Test a service request with multiple orders, mixed coverage, billing review and an outstanding balance after ticket closure. Exercise business hours, daylight-saving changes, retries, competing workers, hold/resume and stale edits. Verify exactly one obligation per qualifying outcome.

#### 8.2 Action center, notifications and field work

Technical plan: [Stage 8.2 plan](STAGE-8.2.md).

Order the overview around urgent and overdue items, opportunities, active project work, upcoming commitments and secondary health. Separate actionable work from waiting and blocked items. Deep-link to the next permitted action. Keep urgent banners until verified resolution or a permitted reasoned override. Support widget position, visibility, density, landing page and favorites without hiding required alerts.

Build a searchable notification center and per-user, multi-device Web Push management. Apply Critical, High, Standard and Informational priorities, configurable reminders, quiet hours, privacy and escalation. Minimize payloads. Distinguish queued, sent, failed, read and resolved. Test denied permission, revoked subscriptions, duplicates, offline retries, logout and role changes. Reading or dismissing a notification cannot complete work.

Exercise installed iPhone PWA, iPad and desktop navigation, badges, links, quick service notes, camera uploads, externally supplied QR lookup and assignment, sharing and printing. Show draft and sync state. Require conflict resolution on stale drafts. Keep secrets and protected downloads out of offline caches. Record physical tests separately from browser emulation.

#### 8.3 Discovery, reporting and portability

Technical plan: [Stage 8.3 plan](STAGE-8.3.md). Chunk 1 (reporting center and the confirmed initial metric catalog) is implemented on source as `0.8.0-dev.7`. Chunk 2 (discovery and search: filters, saved searches, recent items, bookmarks and the full Search screen) is implemented on source as `0.8.0-dev.8`. Chunk 3 (date-range historical views and internal report print layouts) is implemented on source as `0.8.0-dev.9`. Chunk 4 (scoped internal PDF/CSV/JSON/ZIP exports, customer handover archives, previews and metadata-only export audit) is implemented on source as `0.8.0-dev.10`. Chunk 5 (hardening and closeout: cache and secret exclusion checks, early rejection header hardening, full regression and accessibility checks) is closed on source as `0.8.0-dev.11`. The owner confirmed the provisional Stage 8.3 choices on 2026-12-25. Stage 8.3 is source-complete and installed on the development VM as `0.8.0-dev.11` from `fb5e8ed9c107a7a651277adc8179bf156dc7bf89` (verified 2026-12-25 with bounded checks); physical print/PDF and physical-device checks, live qualification and trusted HTTPS remain open, and Stage 8.4 is not started.

Extend PostgreSQL search across eligible linked records. Support exact references, fuzzy names, filters, saved searches, recent items, bookmarks and keyboard and touch access. Check permissions before results, counts, suggestions and previews. Search file metadata only. Test merges, archival, revoked access and stale bookmarks.

Deliver a reporting center with contextual printing and historical views for customers, pipeline, projects, service, warranties, obligations, financial records and integration health. Define each metric's source, unit, date basis, timezone, exclusions, denominator and freshness. Show unavailable data distinctly from zero. The initial metric catalog and measurement rules are owner-confirmed (O08, 2026-12-25); see [decisions](DECISIONS.md#o08-remaining-confirmations--2026-12-25). Reconcile exact USD totals against eligible Inkvoice fixtures including partial payments and reversals. Prevent double counting across linked projects and orders.

Produce branded searchable PDFs, usable spreadsheets, machine-readable exports and organized ZIP packages with manifests. Keep customer handover, authorized internal export and recovery backup separate. Preview scope, enforce permissions again at download, audit exports and exclude secrets. Preserve the ban on customer-facing service and installation reports. Test page breaks, long names, mobile sharing, spreadsheet formula injection, missing files and round-trip relationships.

#### 8.4 Credential vault

Technical plan and closeout: [Stage 8.4 plan](STAGE-8.4.md). Stage 8.4 is implemented on source as `0.8.0-dev.14`: encrypted customer credential vault backend with flexible fields, masked billing references, ownership checks, masked reads, audited reveal/copy and key-recovery tests; the `/vault` screen with unlock, auto-lock, masked cards, forms, reveal/copy, archive/restore and responsive/accessibility checks; and expiry reminders through the shared notification pass with resolution on archive, expiry change and customer restriction. Source checks are recorded in the [development handoff](DEVELOPMENT.md#current-development-handoff) and [Stage 8.4 closeout](STAGE-8.4.md#6-closeout-verification). Installation remains the owner's separate step. The [final vault policy](STAGE-8-FINAL.md) supersedes the original provisional choices.

Keep customer credentials separate from equipment configuration archives and provider setup. Link to customer, site, project and asset with ownership checks. Use established authenticated encryption, protected versioned keys, recent reauthentication, masking, auto-lock, controlled reveal/copy and expiry reminders. Permit masked billing references only. Apply existing secret access restrictions. Audit actions without values. Test denied access, session expiry, cross-customer links, key recovery and absence from logs, search, events, notifications, exports and browser caches using synthetic values.

### Stage 9 · Administration and recovery

[Authorized plan](STAGE-9.md) · [Source checks, feedback and owner recovery](STAGE-9-TRACKING.md). Installation and independent recovery remain separate. Stage 10 qualification is authorized. See the [qualification ledger](STAGE-10.md).

1. **Navigation and diagnostics.** Track open feedback JO-F001 through JO-F003. Group forward links to Integrations and System details at upper right and return to Admin at upper left. Show observed build, worker and scheduler state, database and migration health, storage by category, integrity, integration queues, last successful checks and stale or unknown results. Provide redacted diagnostics and a global Administrator audit explorer with filters and record links. Retain contextual business history for both roles.
2. **Guided recovery.** Separate read-only checks from approved corrective actions. Explain impact and recovery before confirmation. Restrict operations to predefined authorized services, record outcomes and prevent duplicate execution. Never expose a shell. Surface stable dependency and security updates separately from Jasper One versions. Keep automatic installation and unapproved repairs disabled. Test unavailable services, insufficient storage, failed checks and Power User denial.
3. **Backup and restore.** Display independent encrypted Restic destination health, schedule, retention, size, verification and overdue failures. Coordinate database, file versions, settings, encrypted material, mappings, activation cutoffs, audit, jobs and build manifest. Keep recovery keys separately protected. Rehearse an isolated restore with outbound actions paused. Verify links, hashes, synthetic decryption, history and reconciliation before owner-controlled resume. Test missing keys, corrupt objects and interrupted backup without damaging the last good copy. O08 confirmed the defaults (2026-12-25): daily backup at 02:00 business time, manual pre-upgrade backup on request, 7 daily/4 weekly/6 monthly copies, weekly integrity verification, no automatic live-data purge, and 30-day capped redacted logs; see [decisions](DECISIONS.md#o08-remaining-confirmations--2026-12-25). This qualification exercise adds no routine development backup gate.
4. **Development Center and releases.** Distinguish branch, finalized source, installed build, verification, owner acceptance and known issues. Show changelog, evidence, pending migrations and recovery steps. Verify compatible artifacts, preflight, repeatable install, upgrade and interruption recovery. Never infer running version from GitHub or offer an unattended production pull. Demonstrate a newer published version alongside an older healthy installation.

### Stage 10 · Qualification

Build a traceable release checklist across all earlier stages. Include deferred physical checks, provider qualification, website platform and preview boundaries, public-only website checks, agreements and coverage, configuration portability, audit integrity and recovery. Resolve remaining decision-register items with the owner where they affect release. Record explicit deferrals and impact.

- Run a fictional business day from verified inquiry through opportunity, provider evidence, project kickoff, independent deadlines, service follow-up, billing reconciliation, reporting and archival. Replay after outage and restore. Compare expected IDs, links, state, amounts, actions and audit events. Verify zero duplicate obligations, cross-customer leakage or unauthorized releases.
- Exercise both roles, revoked sessions, conflicting edits, access to protected files, missing dependencies and interrupted upgrades. Measure representative search, queue and dashboard latency and resource use on the VM profile. Record workload, percentiles, errors and baseline regressions. Account for every input in volume tests.
- Rehearse clean installation, idempotent rerun, upgrade and isolated recovery. Verify desktop, tablet and physical phone workflows in both themes with keyboard and touch, including empty, loading, error and offline states. Document outstanding failures and owner visual review. No critical failures may remain.
- Publish operator, installation, administration, API, recovery and troubleshooting guides with the candidate. Record reproducible commands, tested SHA, environment, results and remaining risks. A candidate awaiting owner review remains a candidate.

### v1.0 · Owner-controlled production

Prepare a clean installation from the verified release. No development database, accounts, fixtures, provider links, test subscriptions, secrets, jobs or history transfer. Import only reviewed portable business configuration. Verify the sole Administrator, recovery access, protected keys and disabled outbound jobs in Setup Mode. Check independent backup status. If no current transfer is confirmed, show one red warning and allow audited Administrator risk acceptance. Require explicit owner activation. Persist the immutable UTC production cutoff before ingestion. Reject historical backfill and preserve the cutoff on restore. Verify eligible new records and reconciliation only within approved access. Hand over the runbooks and confirm owner revocation of Codex access. No automated production deployment or activation.

After v1.0, keep new ideas in a provisional backlog until separately approved. All [scope exclusions](PRODUCT_SCOPE.md) continue to apply.

## First Codex task

Start with Stage 0 and Stage 1 only. Verify the assigned VM identity and authorization without inspecting unrelated services; confirm baseline backup before modifications. Document actual dependency compatibility, establish idempotent native installer and minimal application skeleton, then demonstrate working authentication, real persistence, polished responsive shell/themes, clearly labeled synthetic dashboard, version/health. Do not configure production integrations or contact Twenty. Stop at owner review for material decisions and report blockers rather than silently changing stack. No production deployment authorization is granted by this document.

## Stage 4 authorization · 2026-12-16

Owner authorized 0.4.0-dev.1 only. Track the implementation and acceptance checklist in modules/EQUIPMENT.md. Keep the Stage 3 physical-device gate open. A later stage requires separate authorization.

## Foundation refinement · 2026-12-17

Stage 4 functionally accepted. Owner authorized 0.4.0-dev.2, the initial command center, live overview, shared workspaces, integrity and recovery. Preserve outstanding Stage 3 physical checks. Full Audit Explorer, notifications, customizable reporting and business automation remain deferred. Stop before Stage 5.

0.4.0-dev.3 covers JO-15 through JO-22 and stops for owner acceptance. Stage 3 physical-device checks remain outstanding. Stage 5 requires separate authorization.

0.4.0-dev.4 covers visual and usability refinements JO-23–28. Stop for owner acceptance. Stage 3 device checks remain open.

## Stage 5 · 0.5.0-dev.1
The owner accepted dev.4. Website and infrastructure projects plus JO-29 are authorized for development. Stop for Stage 5 owner review. Live preview provisioning awaits separate approval. Carry forward Stage 3 and 4 physical-device checks. Stage 6 is not authorized.

## Stage 5 · 0.5.0-dev.2

Owner accepted dev.1. Core workflow configuration, scheduling and project actions now belong to Stage 5. Future Business Workflows & Automations extends this single engine. Keep physical acceptance gates open and await separate authorization for Stage 6.

## Stage 6 · 0.6.0-dev.1

The December 19 owner decision authorizes [Service implementation](modules/SERVICE.md) using synthetic requests. The first increment stops at ticket handling, isolated intake review and draft orders pending external authorization. Verify the actual website schema before relying on it. Keep physical acceptance and real integration checks open. Coverage, execution, completion and billing review remain release gates for the broader stage. Stage 7 requires separate authorization.

## Stage 6 · 0.6.0-dev.2

This increment adds synthetic Prospect routing, itemized coverage proposals, scoped links, Service workflow definitions and evidence-gated execution and billing review. Review [the walkthrough](modules/SERVICE.md) on the VM. Real evidence remains disconnected. Owner acceptance, physical devices, verified intake and external contract checks remain open. [Stage 7 planning](STAGE-7.md) covers synthetic comparisons and controlled integration qualification. Stage 7 implementation awaits owner authorization.

## Stage 7 · 0.7.0-dev.1

The owner waived standalone Stage 6 review and deferred full usability testing to Stage 7. [Integration setup](modules/INTEGRATION-SETUP.md) is the first local development increment. Retain external authorization, verified production cutoff, durable inbox and outbox, recovery, replay, provider contract and integrated usability gates. See the [qualification plan](STAGE-7.md).
