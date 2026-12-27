# Jasper One | Stage 9 · Administration and recovery

**Codex handoff · Planning complete · Implementation awaits explicit owner authorization**

The owner closed Stage 8. Verified source baseline on main is 2d786dfcc822bf64568b047258aa79cafcbac4bb (0.8.0-dev.17). The last written handoff confirmed dev.16 installed and left dev.17 installation pending. Treat runtime state as unverified until observed. Do not reinstall to reconcile a documentation difference.

**Outcome** — The Administrator can answer four questions from Admin. What is running? What needs attention? What can I safely do about it? Which recovery point has actually been tested? The decisive demonstration is restoring a complete fictional business into isolation and proving that no old external action escapes.

## Instructions for the receiving Codex session

1. Read AGENTS.md, docs/DEVELOPMENT.md (current entry), STAGE-8-FINAL.md, ROADMAP.md, DECISIONS.md (especially O08), PRODUCT_SCOPE.md, DESIGN_SYSTEM.md, SECURITY_RECOVERY.md and the accounts, business, workflow, credential, notification and integration contracts under docs. Check for newer instructions. Preserve existing owner files and local work. Start from verified integrated main and carry this document into the stage branch. Do not replace a newer checkout with the baseline.
2. The brief covers 9.1 through 9.4. Once authorized, privately plan the whole pass before editing. Inspect existing routes, models, management commands, service units, scheduler, installer and test harness once. Map JO-F001 through JO-F003 to current behavior. Record only actionable gaps in a compact tracking table alongside this plan. Include requirement ID, existing implementation, affected paths, permission, migration or job, test, evidence and status. Reuse functioning features. Add a regression test where a requirement is already satisfied.
3. Follow the authorized scope continuously. Use focused tests per change and full checks on integrated checkpoints. Reuse fixtures and browser builds where valid. Avoid repeated full audits and installation loops. Resolve ordinary engineering choices locally. Record assumptions. Pause only affected work for a material decision or required owner action. When authorized for the whole stage, increment boundaries are checkpoints.
4. Keep this development synthetic. Use disposable PostgreSQL, temporary directories, fixture repositories, fake providers, fake clocks and isolated services. No real credentials, live Vault access, Twenty, unrelated host changes, customer systems, actual provider calls, remote backup writes, real service restarts, production activation or deployment under this brief. No Stage 10 execution. A planned control is not permission to exercise it on the owner's VM.

## Shared contract

- **Access** — Apply foundation.policy Administration server-side to every platform page, query, command, job status, download and composite projection. Recheck current authority at execution and retrieval. Reject stale sessions, forged roles and bare staff accounts. Keep exactly one protected Administrator. Apply existing reason defaults only where allowed. Require actual confirmation and fresh authentication for sensitive actions. Retain actor, time, action, target, outcome and safe changes.
- **Business continuity** — Both business roles retain contextual history and approved workflows. Reporting Center remains Administrator-only. An individual vault grant never confers platform access. Preserve individual grants, masked reads, reauthentication, scoped expiry alerts, holds, original deadlines, pinned rules, provider authority, activation cutoffs and audit continuity. No backfill or automatic business changes from diagnostics.
- **Operational data** — Prefer existing records. Where missing, model observed check results, operation runs, recovery points and release evidence separately. Use immutable IDs, UTC instants and business-time display. Keep latest attempt and last success separately. Persist bounded reason codes and allowlisted summaries. Index due work, status and time. Keep detailed logs out of business search and exports. Document migration compatibility and behavior for existing installations with no observations.
- **Execution** — Use the common scheduler for due work and existing job infrastructure for long tasks. Keep privileged operations behind a narrow, fixed interface. Never grant the web process general sudo, unrestricted systemd, arbitrary command, SQL, URL, package, path or restore-target input. Use timeouts, deduplication, exclusive locks for conflicting work, bounded retries for safe reads and explicit reconciliation for uncertain mutations. An expired lease alone cannot prove a previous operation stopped.
- **Design** — Preserve the existing shell, business logo, build footer, themes and touch controls. Keep daily business work prominent. Show a compact Administrator-only exception with a link when attention is required. Group details by task and reveal technical evidence on demand. Every failure explains its effect, last reliable observation and next safe step. Provide loading, empty, partial, stale, unavailable, denied and recovery states. Never invent a green result.

## 9.1 · Navigation, diagnostics and audit

### 9.1-A | Find the right control

Keep User Management as the Admin landing view. Group Integrations and System details at upper right. Put Back to Admin at upper left in both destinations. Preserve browser Back, focus, filters and scroll. On narrow screens wrap controls in reading order. Add Backup & Recovery, maintenance, global audit and Development Center as working destinations become available. Avoid empty placeholders and another top-level navigation row.

### 9.1-B | Read system health

Lead with exceptions, installed and running build, last successful backup and next action. Below, show compact rows with status, observed time, freshness and drill-down. Define and document a freshness window per check based on its cadence. Opening a page reads cached evidence. A deliberate refresh queues bounded checks and reports progress.

| Area | Evidence and failure behavior |
| --- | --- |
| Runtime | Distinguish installed manifest, running web process and worker build. Show service state, scheduler heartbeat, last completed cycle, next expected run and queue age. Flag mismatches and stalled work even if a process is active. |
| PostgreSQL | Bound connection and read probes. Report latency, migration consistency, pending changes and last integrity evidence. Explain when the application cannot serve a page because its own database is down. Provide an independent local read-only diagnostic procedure for that case. |
| Storage | Show capacity, used and available bytes plus measured categories for database, file revisions, configuration archives, generated assets and logs. Separate logical totals from disk usage, avoid double counting and label unmeasured space. Show missing objects, orphan findings, hash coverage and scan time. Never clean automatically. |
| Integrations | Show per-provider last success, backlog, oldest pending item, failures, held work and reconciliation needs. Distinguish unconfigured, paused, stale and failed. Read local evidence only. Refreshing cannot send, replay or acknowledge events. |
| Integrity | Show audit chain verification through a named checkpoint, object verification coverage and last independent recovery evidence. Distinguish incomplete checks from verified failures. |

### 9.1-C | Investigate safely

Provide an Administrator-only, read-only global audit explorer. Filter by business date range, actor, area, action, outcome, record reference and operation ID. Use stable server pagination with a tie-breaker. Preserve filters on return. Link only to currently authorized records and provide a safe archived or unavailable state. Separate operational logs from append-only audit. No mutation controls.

Build a previewable redacted diagnostic summary with build, times, safe counts, check codes and correlation IDs. Use allowlisted fields throughout. Exclude raw errors, request bodies, customer content, private locations, headers, tokens, credentials, environment dumps, key material and stack traces. Audit diagnostic generation without storing its payload. Keep redacted logs for 30 days with size limits, including the confirmed 512 MiB journal default. Respect dedicated-host boundaries. Never age out business or audit history with logs.

**Exit evidence** — Test both roles, a vault-granted Power User, revoked sessions and direct URLs/APIs. Seed stalled scheduler, stale worker, inaccessible DB, pending migration, low space, partial scan, broken object and mixed provider states. Verify accurate display, bounded refresh, pagination across equal timestamps, redaction with sentinel values and no outbound calls.

## 9.2 · Guided recovery and updates

### 9.2-A | Separate checks from repairs

Offer check again, refresh evidence and inspect guidance as safe defaults. For each proposed corrective operation document fixed target, prerequisite, privilege boundary, effect, interruption risk, duration estimate if known, validation and recovery. Implement the operation framework and prove it with disposable targets. Only expose real corrective actions already approved for that target. Otherwise show instructions and the missing authorization.

Treat the database reset request as a recovery decision. Provide connection retest and diagnostics. A connection refresh, service restart, database restore and data wipe have different consequences. Never implement a generic Reset DB button, drop, truncate, reseed, silent migration or unattended repair. Keep owner account recovery in the existing interactive local command.

**Flow** — Select remedy → show current evidence and impact → reauthenticate and confirm exact target → recheck authority, freshness and lock → execute once → independently verify → record result and recovery guidance. Persist a unique request ID, actor and target before dispatch. Reject duplicate clicks and competing operations. After interruption display uncertain status until reconciled. If durable audit cannot be established, fail closed for web mutations. Supply owner-run offline guidance for outages.

### 9.2-B | Separate dependency advisories from app releases

Inventory actual supported runtime, pinned Python and frontend dependencies, database and relevant operating-system packages. Distinguish installed versions from source pins. Show stable compatible candidates, security advisories, severity when known, upstream evidence, compatibility constraints and last successful check. Exclude prereleases by default. Respect distribution security backports. Mark unverifiable packages unknown. Group results by action and hide routine detail until expanded.

Use approved metadata sources only, with timeouts, caching and offline fixtures. Never upload private manifests, customer data or secrets. When a feed fails retain dated evidence and show incomplete coverage. No update installation, package manager writes, automated pull or automatic restart.

**Exit evidence** — Exercise double submission, revoked authority after preview, stale confirmation, target unavailable, lock contention, timeout after dispatch, failed post-check, failed audit recording, unsupported package, prerelease-only result, offline feed and cached result. Demonstrate the interface cannot select arbitrary targets.

## 9.3 · Independent backup and proven recovery

### 9.3-A | Policy and visibility

Implement the confirmed O08 settings. Keep the independent encrypted Restic repository outside the VM and its SSD. Keep the repository recovery passphrase independently recoverable and outside the bundle. All live application storage stays in the VM. Reuse the existing recovery helper where sound. Document the difference between its manual bundle and a scheduled, independently retained repository. Never silently create a replacement repository when a mount, key or destination is missing.

| Policy | Required behavior |
| --- | --- |
| Schedule | Daily at 02:00 business time. Offer manual pre-upgrade backup on request. Weekly integrity verification. Show next run in business time. |
| Retention | Keep 7 daily, 4 weekly and 6 monthly recovery points. Preview retention on a fixture calendar. Protect the last known good copy even when retention would remove it. Never purge live records. |
| Recovery view | Show destination identity safely, independence evidence, availability, last attempt, last successful transfer, size, latest verified snapshot, last restore rehearsal, next due time, retention and overdue failures. Distinguish local staging from independent success. |
| Proposed scheduling details | Use the first valid local instant after a skipped 02:00, once per business date on clock repeats, and one bounded catch-up after downtime. Persist the due date and test timezone changes. Document the chosen weekly window and overdue threshold as provisional. |

### 9.3-B | Capture a recoverable set

1. Verify configured repository identity, available space, access, expected independent destination and lock state before capture. A disconnected mount must never redirect a backup onto the VM disk. Block conflicting upgrade, backup, prune and restore operations.
2. Establish a consistent cutoff across PostgreSQL and object storage. Pause new writes and dispatch, drain in-flight jobs with a timeout and preserve prior service states. Record cutoff, schema, build, audit head and expected counts. Use a consistent dump with a matching immutable object set or keep writes paused until the set is safe. Restore only previously running services after safe capture or failure. Report any stuck maintenance state.
3. Cover database, identities, role grants, customer links, every file and configuration revision, encrypted credentials, settings history, branding, provider mappings and activation floors, workflow versions, deadlines, holds, jobs, reconciliation, notification state, audit and journals. Include required application secret, vault.key, push.key, TLS, protected runtime configuration, deployment tree, units and compatible release manifest per recovery contract. Restrict temporary staging, protect it against disclosure and clean up safely after interruption.
4. Record manifest format, versions, hashes, counts and snapshot ID. Preserve independent evidence of the chain head and time. Verify remote snapshot readability and expected contents before marking transfer complete. Track repository integrity and successful restore as separate evidence. Never claim recoverability from a successful write.
5. Run weekly verification with explicit data coverage. Derive retention from successful eligible snapshots. Protect known-good snapshots and holds. Skip destructive maintenance on partial, failed, uncertain or unverified runs. Test retention and pruning only in disposable repositories. Report failures through existing Administrator-only notifications with deduplication and a recovery transition.

### 9.3-C | Rehearse restoration without side effects

- Build a deterministic fixture with two customers, both roles, one revoked grant, multiple file and configuration versions, a credential revision, synthetic push subscription, pinned workflow, held and overdue actions, queued delivery, provider mapping, excluded historical event and audit checkpoint. Save expected IDs, counts, hashes, amounts and deadlines independently.
- Restore from the returned encrypted copy to an empty isolated target. Verify repository, trusted manifest, build compatibility, capacity, keys and safe archive paths before extraction. Keep networking to external targets blocked and timers, workers, inbound processing, website checks, sends and write paths paused before first boot. Do not overwrite a running installation.
- Restore matching runtime, configuration, permissions, database and objects. Validate exactly one protected Administrator, grants and revocations, all references, file hashes, audit continuity, settings revisions, historical links, activation floors and job state. Authenticate nonempty synthetic configuration and credential revisions and check push seal/unseal without sending. Missing keys fail closed. Never generate replacement keys over existing data.
- Expire or cancel stale queued deliveries per recovery policy. Preserve business obligations. Quarantine uncertain provider outcomes for reconciliation. Compare restored state to the independent fixture. Replay identical mock events twice and verify zero duplicate obligations, messages, financial records or unauthorized releases. Prove zero outbound traffic. Leave the target paused until an owner-controlled resume. Exercise resume only in isolation with fakes.
- Produce a recovery runbook with preconditions, owner steps, stop conditions, fallback to a previous verified point, reconciliation checklist and measured recovery duration and data gap. Record synthetic and real independent recovery evidence separately. No automatic failover or one-click live restore.

**Exit evidence** — Inject missing and wrong keys, corrupt object, invalid dump, broken chain, wrong repository, disconnected destination, full disk, interrupted capture or transfer, concurrent jobs, failed verification, interrupted restore and no usable recovery point. For each prove the last good copy survives, failure is visible and unsafe work stays blocked. A local rehearsal does not close the independent off-VM gate. No new routine development backup gate.

## 9.4 · Development Center and release tooling

### 9.4-A | Show the truth about each build

Present installed and running versions first. Display branch and source SHA, finalized main SHA, published build, installed manifest, running process identity, verification scope, owner acceptance and known issues independently. Each has provenance and observation time. Unknown or offline evidence stays unknown. Present changelog, migration plan, test evidence, recovery instructions and pending owner checks behind details. Never infer acceptance from a merge, successful test or installation.

Demonstrate a fixture with published dev.17 and healthy installed dev.16, then a staged newer installation with an old worker still running. Show update available in the first case and incomplete restart in the second. Preserve the actual installed login footer and business branding. Keep private development detail off unauthenticated surfaces.

### 9.4-B | Reproducible install, upgrade and recovery

1. Identify the exact trusted source revision or artifact and verify integrity against trusted release evidence. Check OS and runtime compatibility, schema path, disk space, dependencies, configuration, permissions, key continuity, active operations and recovery prerequisites. Reject mismatched or unsupported input before mutation.
2. Exercise clean install, same-build reinstall and upgrade from the Stage 8 baseline using isolated fixtures. Verify existing settings, users, grants, hostnames, TLS, keys, object hashes, journals and workflow commitments survive. Ensure old frontend assets are not actively served. No installation from the browser or unattended production pull.
3. Inject interruption before migration, after migration and during activation. Record durable progress. Retry only safe steps. Validate web and worker identity, scheduler, database, migrations, audit and storage before declaring success. On failure preserve evidence and prevent mixed-version writes.
4. Document which prior binaries can safely run with the resulting schema. Revert application code only when compatible. Otherwise keep writes paused and guide the owner through a coordinated restore or tested forward correction. Never reset the database or assume reverse migrations are safe.

**Exit evidence** — Show results for offline source, mismatched artifact, insufficient space, interrupted upgrade, repeat install, incompatible rollback and healthy older installation. Link the exact tested build to its evidence and owner-run steps.

## Integrated acceptance and delivery

| Walkthrough | Required result |
| --- | --- |
| Administrator on desktop, tablet and narrow phone | Reach System details and return, identify a stale check, refresh, investigate a redacted failure, find related audit evidence and locate the latest tested recovery point. No clipping, nested horizontal page scrolling or hidden confirmations. |
| Power User with and without vault grant | Business history and permitted actions still work. No administration, reporting, diagnostics, release, backup, global audit or privileged job leakage through UI, APIs, search, notifications or downloads. |
| Outage and recovery | Last successful evidence remains dated. A failed backup cannot replace the last good recovery point. An isolated restore preserves the fictional business and emits zero external actions. |
| Release mismatch | A newer source never changes runtime identity. Failed activation remains visible with a safe recovery path. |

Use the repository's current scripts. Run isolated PostgreSQL backend tests, migration consistency, frontend build and type checks, installer syntax, relevant lint and ShellCheck, Chromium regression and focused WebKit coverage including iPhone Pro Max and iPad layouts, keyboard and both themes. Include Stage 8 service layout, branding, vault access, reporting denial and notification regressions. Inspect screenshots with realistic long values. Record commands, tested SHA, counts, failures, fixes and outstanding checks. Keep physical-device results distinct from emulation.

At each completed increment update VERSION and changelog per repository conventions, the current development handoff, decision and feedback registers, recovery instructions and requirement checklist. Inspect outgoing history for secrets and unrelated changes. Push verified increments to the private stage branch and verify the remote SHA. Follow AGENTS.md for finalized integration and publication to main. Verify combined changes and remote ancestry. Report blocked checks honestly. Source publication grants no deployment authority.

**Final report** — Summarize each increment, exact source and main revisions, observed installed state, test evidence, restore result, limitations, recovery steps and short owner walkthrough. Carry forward physical phone, tablet, desktop, print/PDF, sharing, trusted HTTPS, real OS push, live Gmail/Inkvoice/DocuSeal and independent recovery checks until evidenced. Keep unresolved scope gaps open unless explicitly deferred by the owner. Stop before Stage 10 and production activation.
