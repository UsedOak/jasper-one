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
