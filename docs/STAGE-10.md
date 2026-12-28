# Stage 10 · Qualification ledger

Owner authorized qualification through a candidate on 2026-12-27. The Stage 9 baseline is [dev.8](https://github.com/UsedOak/jasper-one/commit/da3ac7848209f4ac7f5eea20de1e0fb2c8476a77) on both main and codex/stage9-administration. The owner accepted the visual direction. Installation identity remains a separate observation. No live provider activity, production setup or activation. Freeze new features.

## Requirements and evidence map

The [roadmap](ROADMAP.md), [scope](PRODUCT_SCOPE.md), [decisions](DECISIONS.md) and individual module contracts remain authoritative. These are test targets. Only the execution entries below report results.

| Stage | Required outcome | Automated evidence to run | Remaining boundary |
| --- | --- | --- | --- |
| 0–1 | Native deployment, identity, sessions, audit and branded login | scripts/test.sh, core.test_identity, foundation, accounts and foundation browser tests | Host installation, TLS |
| 2 | Stable references, contact and location ownership, pipeline, merge and archive | customers, foundation.test_acceptance, workspace browser tests | Owner workflow |
| 3 | File versions, relationships, previews, private access, forms | files, files and exports browser tests | Sharing and printing |
| 4 | Equipment, warranties, configuration access, assignment and QR conflict | equipment, projects.tests, equipment browser tests | Physical camera |
| 5 | Conversion, project closure, website checks, workflow versions and deadlines | projects, workflows, core.test_kickoff, refinement browser tests | Review preview provisioning against O06, no publishing |
| 5.5 | Protected owner, operational access, revocation, stale edits | core.test_accounts, accounts, policies and credentials browser tests | Physical sessions |
| 6 | Verified inquiry, ticket, order, coverage, completion and billing review | service, service browser tests | Reconcile historical O03 with later decisions |
| 7 | Cutoffs, association, authority, reconciliation, duplicates and outages | core.test_mail_sync, test_billing_sync, test_provider_contracts, test_provider_discovery, test_provider_sync | Live contract and external delivery |
| 7.5 | Responsive hierarchy, keyboard, touch and error states | review, qa, wide and workspace browser tests | Real devices |
| 8.1 | Settings, portability, branching, deadlines and escalation | configuration, workflows, settings browser tests | Reviewed configuration only |
| 8.2 | Alerts, reminders, quiet hours, read versus completion, offline drafts | notifications, field and notification browser tests | Real OS push and offline camera |
| 8.3 | Search privacy, evidence, reports, exports and handover | foundation, core.test_reports, test_exports, test_stage83_closeout | Printed output |
| 8.4 | Masking, vault grants, expiry and transfers | credentials, credentials browser tests | Owner key custody |
| 9 | Administration, recovery, audit, upgrades and process identity | core.test_platform, release, destination and upgrade scripts | Privileged installation and independent restore |

## Defects and risks

- Q01 medium, corrected. Development Center could report matching builds with missing or inconsistent activation. Require verified matching evidence and reject future worker dates. Show unavailable evidence conservatively. Preserve a separate update notification.
- Q02 medium, corrected. Release evidence rejected candidate versions and ordering only handled development builds. Compare numeric components and prerelease order. Login distinguishes candidates. Production remains disabled.
- Q03 open. Real provider, physical and privileged host checks require separate evidence. Never infer a production pass from mocks or a verified source SHA.
- Q04 owner declined a recovery rehearsal. Independent restoration and replay after restore remain unverified. Destination snapshots and deletion protection remain recommendations. Preserve separate keys and the last known good copy.

## 10.1 · Engineering baseline

Confirmed Q01 with a failing regression before correction. Isolated PostgreSQL 18 core.test_platform passed 16 after correction. python scripts/test_release.py passed 8. npm --prefix frontend run build passed with existing bundle warnings. No schema changes. Scope is a risk-based review of the named controls. It does not certify every source line or operating environment.

## Progress and rollback

The entries below track source qualification. Installed acceptance and production remain separate. Use the development installer only on owner instruction. Preserve all keys, records and installer evidence. Retry an interrupted revision at the identical pin. For source regressions publish a reviewed forward fix, without resetting data or bypassing activation checks.

## 10.2 · Fictional business day

New core.test_kickoff.BusinessDay starts at the verified synthetic email parser. Two deliveries create one prospect and opportunity. Exercise the opportunity and project APIs. A planning record is permitted, while a declined quote, 19,999 cents against 20,000 required, duplicate payment, expired agreement or absent document must create zero tasks. After verified evidence, assert three obligations, a 72-hour preview, stable IDs on replay, service follow-up for the same customer, reporting before and after archival and audit verification. Provider transport must remain unused.

Isolated PostgreSQL 18 with python backend/manage.py test core.test_kickoff service.test_stage81 projects.tests --noinput passed 17. This includes reversal after partial completion, competing polls, infrastructure asset ownership, handover, public website checks with mocks and mixed coverage on two orders. The service billing and infrastructure scenarios use separate fixtures. No live inbox, funds, signature or preview publication. Frontend build passed.

## 10.3 · Resilience and volume

The initial full baseline passed 346 Django tests (pg_virtualenv -v 18 bash scripts/test.sh). Installed manifest observed 0.9.0-dev.8 at da3ac7848209f4ac7f5eea20de1e0fb2c8476a77. No services changed.

Q05 medium, corrected. Overview performed two reads of all open tasks. Alerts and lane grouping could observe different state across a concurrent update. Share one per-request task list and timestamp. Regression checks the single read and resulting actionable, blocked and waiting rows. Alert overrides still reread live conditions. The queue and dashboard remain separate projections.

Run `pg_virtualenv -v 18 bash scripts/test-volume.sh` from a verified source checkout. Requires an empty temporary cluster. Bulk synthetic records bypass user workflows to exercise read paths. Count assertions cover 5,000 customers, 10,000 people and contacts, 5,000 opportunities, 25,000 assets, 2,000 projects and signals, 15,000 tickets, 100,000 tasks (100 ready) and 250,000 audit entries. Verify the full synthetic chain and exact serial search target before accepting results. No files or provider traffic. Transaction rolled back and cluster disposed.

An initial mixed working tree failed during a lazy import. Discarded. Separate runs on the VM with concurrent test activity gave these service-function times in ms over 20 samples each. Each cell gives median / p95. Database size 281,141,775 bytes and Python process peak 88,488 KiB on the revised run.

| Source | Serial search | Workflow queue | Overview |
| --- | --- | --- | --- |
| 4da063c | 123.7 / 127.9 | 101.1 / 112.6 | 250.8 / 264.3 |
| Revised | 123.3 / 125.4 | 136.8 / 161.8 | 257.5 / 299.5 |

No failed samples on either completed run. The unchanged queue also varied. Concurrent load prevents attributing latency differences to this change. No performance gain claimed. Browser rendering, peak concurrent users and a backlog of 100,000 simultaneous open actions are outside this measurement.

Isolated Django targets notifications.test_alerts, core.test_provider_contracts, core.test_provider_sync, core.test_mail_sync, core.test_billing_sync, core.test_accounts and credentials passed 62. Build, release tests (8), ShellCheck and fatal Ruff checks passed.

## 10.4 · Installation, permissions and devices

Q06 high, corrected. The startup probe and request gate checked the build pin but ignored a conflicting activation version. Both now check the same identity and version. Only the local readiness path may respond during activating. Normal requests still require verified state. No change to development working trees or owner control.

- Run `pg_virtualenv -v 18 bash scripts/test-stage9-upgrade.sh MODE` with fresh, stage8 or stage9. All three passed with two application passes each. Stage 8 uses 2d786df and Stage 9 uses da3ac78. The fresh case starts with an empty disposable database and the current schema. Each then seeds synthetic state, applies migrations, verifies role grants, worker identity, encryption, audit, branding, storage and deadline continuity, and compares host fixture hashes. Host service state is simulated. No privileged install or external restore.
- core.test_platform and core.test_identity passed 20. core.test_qualification passed with 76 HTTP 403 responses for anonymous and Power User GET and POST against 19 administration, business settings, reports and export paths. No operations queued or business events emitted. Existing role tests cover valid requests.
- python scripts/test_release.py passed 9. python scripts/test_destination.py passed 5 including local SFTP fixture. ShellCheck passed on the installer, readiness and upgrade scripts. pip check reported no broken requirements.
- Clean tracked frontend build and WebKit owner16.spec.ts, platform.spec.ts and wide.spec.ts passed 12. This covers release labels, route widths, permissions and phone and tablet emulation.

## 10.5 · 1.0.0-rc.1 qualification evidence

Development candidate only. See the [field guide](CANDIDATE-GUIDE.md) for operator, installation, API, recovery and troubleshooting procedures. Tested on the development VM with Python 3.14.4, PostgreSQL 18.7, Node 22.22.1, synthetic fixtures and disposable databases. The SHA for the candidate is the commit introducing this entry. Resolve it with `git log -1 --format=%H -S '1.0.0-rc.1' -- VERSION`. The four prior published qualification revisions are ef68e09, 4da063c, 9e3ee45 and 03446f0. Never install an abbreviated pin.

### Regression

- `pg_virtualenv -v 18 bash scripts/test.sh` passed 349 tests, application checks, migration consistency and installer syntax. The earlier baseline and focused suites overlap this count. Do not sum them.
- `npm --prefix frontend run build` passed on clean tracked copies. TypeScript completed and Vite retained the existing module directive and large chunk warnings. Chromium with REFINEMENT_CAPTURE enabled passed 60 cases in the accounts through projects group and 47 cases in the qa through workspace group. No skips. Both groups used `pg_virtualenv -v 18 bash scripts/browser.sh` with independent temporary source copies, local ports and databases. The final ledger checks verified 424 and 208 events respectively.
- `pg_virtualenv -v 18 bash scripts/test-integration-deliveries.sh current 2` accounted for 40 synthetic inputs across 200 attempts. Six routed, two linked, 14 needed review, 12 were suppressed, two were unmatched, two malformed and two were thread events. The fixture verified 38 ledger entries. This is local replay evidence.
- Focused WebKit passed 20 cases across owner16, platform, wide, search, reports and credentials using emulated devices. Physical device verification remains open.
- Candidate fresh, stage8 and stage9 upgrade harnesses passed twice per path under the restricted role. One temporary PostgreSQL port collision occurred before the stage8 run. A fresh cluster succeeded. Release tests passed 9, destination tests passed 5. No live changes.
- In a fresh migrated database Django found 0 pending migrations and 0 conflicting dependencies. All 30 pinned Python requirements matched installed distributions. All 16 direct frontend dependencies matched the lockfile. No new dependencies. This verifies consistency only. It does not establish an absence of upstream advisories.
- `python backend/manage.py check --deploy` emitted security.W004. HSTS is explicitly disabled for self-signed LAN development. Resolve trusted certificate and transport policy before production. Do not switch this development build to a production environment.

### Engineering review

| Boundary | Evidence and residual risk |
| --- | --- |
| Application identity | Session generation, account provisioning and protected Administrator policy are distinct from staff membership. The global API default is Administration. Review new routes against the explicit operational, configuration, personal and vault policies. The route inventory counted 64 API patterns. The negative matrix directly exercises the 19 restricted patterns described above. |
| Transaction and data integrity | The service layer uses the existing database, domain locks, version checks and history writers. Replay, concurrent polls, service conflicts, ledger verification, linked file ownership and migration tests are stronger evidence than model counts. No migration or change to historical authority was required. |
| Provider truth | Separate automatic mail, discovery, customer sync and website evidence tests cover retries, missing associations and payment-first versus signature-first delivery. Tests use fixtures and do not attest to current provider contracts. No manual status, stale poll or successful connection check should unlock work. |
| Operations | Overview shares one open task read. Aggregate costs still depend on the open backlog. Measure with representative real data only under subsequent authorization. Keep current architecture until measurements justify changing search or queue storage. |
| Release | Candidate comparison and both readiness paths now validate identity. The development installer remains owner-run and the runtime refuses production mode. Restricted database exercises cannot prove systemd, first host provisioning or independent recovery. |

### Decision and remaining checks

The candidate is ready for owner evaluation on the disposable development VM. Keep Stage 10 open and retain main at the Stage 9 baseline pending resolution or explicit deferral of qualification gaps. No stable release, production ingestion or public distribution.

1. Owner review on the target desktop, iPhone and iPad with trusted HTTPS, camera, sharing, print/PDF, offline recovery and OS push. Check the newly installed SHA, scheduler and storage. No developer deployment.
2. Verify the privileged clean VM install and reinstall on a separately authorized disposable host. Record host permissions, service state and interruption recovery.
3. With separate authorization qualify the actual intake producer and external contracts using controlled test accounts. Confirm association, signers, agreement coverage, payment and settlement evidence. No live traffic was generated by this qualification.
4. Confirm any remaining provisional project and service lifecycle terms and whether blocked preview provisioning stays deferred. The operator guide keeps existing behavior. This candidate does not implement a preview host.
5. Independent recovery and post-restore replay remain unverified by owner decision. Preserve recovery materials separately. No rehearsal is part of this handoff.

## 10.6–10.9 · Private packaging and presentation · 1.0.0-rc.2

The owner accepts the existing functional testing as sufficient for this phase. Keep the repository private. Use one package with separate installation profiles. Do not promote the existing development VM. See [installation](INSTALLATION.md), [daily use](USER-GUIDE.md), [operations](OPERATIONS.md) and [maintainer guidance](MAINTAINERS.md). Historical qualification material remains under docs. The project uses the owner-approved PNG. The runtime derives a square PNG from the active sign-in logo and falls back to the application icon. OS home-screen and push artwork are separate.

- During implementation, `pg_virtualenv -v 18 bash scripts/test.sh` passed 350 tests at the favicon step, before all profile changes. The final focused Django run of `core.test_setup configuration.test_branding` passed 7 after retrying a temporary PostgreSQL port collision. `pg_virtualenv -v 18 bash scripts/test-setup.sh` passed against a stripped backend with a fresh schema. Verified zero users, customers, projects, vault entries and tasks. Verified the initial settings revision and blocked customer access.
- `python scripts/test_release.py` passed 10. `npm --prefix frontend run build` passed with existing bundler warnings. `pg_virtualenv -v 18 bash scripts/browser.sh --browser=webkit owner16.spec.ts` passed 7 after correcting the relative icon URL. The Chromium run with `owner16.spec.ts platform.spec.ts settings.spec.ts` matched 17 tests including notification settings and passed all 17.
- A separate isolated Chromium setup walkthrough signed in, uploaded the project logo and opened setup, recovery, system and business settings at 1440 and 390 CSS pixels. Synthetic operational screenshots were captured separately. No physical-device claim.
- Current private package includes source for the development profile. Production setup serves the compiled shared client and omits backend tests from the installed runtime. Setup does not authorize operational traffic. Live provider policies, production activation and cutoff, trusted HTTPS policy, privileged fresh-host and reinstall evidence and stable release remain open. No owner-host installation, recovery rehearsal or live provider action.

## 1.0.0-rc.3 · Visible one-time activation

The owner requested an Administrator-only action on the first Admin screen that disappears after confirmation. See [activation and recovery](OPERATIONS.md#one-time-activation). RC.2 upgrades retain their original installation profile. Migration 0017 makes the append-only production activation unique. No live instance was activated.

- The initial serial suite exposed an HTTP status regression for Development Center during setup. A focused run also caught a changed provider diagnostic. Restored both contracts. Default parallel startup failed during worker initialization on Python 3.14. The final isolated PostgreSQL 18 run passed all 353 tests using the same app labels as scripts/test.sh with four workers and explicit fork startup. No migration drift. Release tests passed 10.
- Frontend build passed. The platform.spec.ts suite passed 5 Chromium and 5 WebKit cases using scripts/browser.sh. Separate production-profile walkthroughs on both engines used isolated databases, the restricted runtime role and simulated destination evidence. Checked 320, 390, 768 and 1440 CSS pixels, cancellation, missing transfer, success, reload and audit verification. No physical device or live transfer claim.
- Fresh stripped runtime checks passed. The upgrade harness with RC.2 as baseline passed twice under the runtime role. Installer and release checks remain distinct from a privileged installation, live provider qualification or recovery rehearsal.

## 1.0.0 · Private stable publication

The owner authorized the stable release, superseding the earlier candidate hold. Publication does not activate a host. If no current independent transfer is confirmed, Admin shows one red warning with Cancel and Accept risk and activate. The server rechecks the backup state and records explicit acceptance alongside the permanent activation. No migration since RC.3.

- In an isolated PostgreSQL 18 cluster with the development test environment from scripts/test.sh, ran `python -c 'import multiprocessing,runpy; multiprocessing.set_start_method("fork"); runpy.run_path("manage.py",run_name="__main__")' test core customers files equipment foundation projects workflows service configuration notifications credentials --noinput --parallel 2` from backend. All 355 passed.
- `pg_virtualenv -v 18 bash scripts/test-setup.sh` passed with the stripped production runtime and no accounts, customers, projects, credentials or tasks. Ran the stage9 case of scripts/test-stage9-upgrade.sh with the baseline substituted by RC.3 (7d55dc2538ebdba5a9bf564554439b7d855bc447). Both role and upgrade checks passed.
- `python scripts/test_release.py` passed 10 tests. `npm --prefix frontend run build` and `shellcheck -x install.sh scripts/{package,ready,test-setup,test-stage9-upgrade,test-volume}.sh` passed.
- Isolated production walkthroughs exercised cancellation, activation and persistence at 320, 390, 768 and 1440 CSS pixels. Chromium accepted the risk with no independent backup and verified three audit entries. WebKit used simulated transfer evidence and verified two. No physical device, privileged clean Ubuntu installation, external provider, off-host transfer or recovery rehearsal was verified in this run.
- For an interrupted upgrade preserve the instance and rerun the same verified package with the same profile. See [Operations](OPERATIONS.md) for recovery. Never import the disposable database into a new production installation.
- Full Chromium regression passed 109 of 109 across 27 specs. Ran scripts/browser.sh with separate PostgreSQL 18 clusters and ports for the two alphabetical spec groups (accounts through projects, qa through workspace), one worker each with REFINEMENT_CAPTURE enabled.
