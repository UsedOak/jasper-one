# Development VM runbook

## Current development handoff

**Stage 7.5 · Interface Refinement & Usability · 2026-12-23** · Owner authorized execution in chunks. [Pass log, owner walkthrough and restart point](STAGE-7.5.md). Passes A–F are recorded through `0.7.0-dev.22` on `main`; the full WebKit suite rerun passed all 63 tests with 496 verified audit entries. `0.7.0-dev.22` is installed on the VM from `main` commit `36f61da`; version, file parity, health, workflow timer and data preservation were verified. The project action `Manage` → `Cancel` focus-return fix and tablet-width regression check are in `0.7.0-dev.23`; the focused WebKit refinement suite passed all 6 tests. The owner directed that synthetic browser checks replace the manual phone and tablet walkthrough for layout, scroll, zoom and focus checks, and will report any UI bugs directly. Physical-device checks and owner acceptance remain pending. Preserve the local owner directive and all existing data.

**0.7.0-dev.23 · 2026-12-23 · Installed** · Closing a project action edit form with `Cancel` now restores focus to that action's `Manage` button, including at tablet width. `refinement.spec.ts` asserts focus return at desktop and 768 px. The isolated WebKit refinement suite passed all 6 tests with 15 verified audit entries. Published to `origin/main` before any reinstall. The VM remains installed at `0.7.0-dev.22` and preserves its existing data. A separate synthetic partially paid opportunity was prepared on the installed VM for the remaining-deposit phone check without changing JO7-02, JO7-16 or provider records. Installed on the VM from `main` commit `75baf59`; installed `VERSION` reads `0.7.0-dev.23`, `/healthz` returned HTTP 200 `{"ready": true}`, `jasper-one` and `jasper-workflows.timer` were active, and the installer completed with `COMPLETE 75baf59288d6db722cd79a02096c1b73d828c117`. The full isolated WebKit suite passed 57 tests with 6 skipped (refinement tests require `REFINEMENT_CAPTURE`); the focused WebKit refinement run passed all 6 tests with 15 verified audit entries. The full run verified 483 audit entries.

**0.7.0-dev.22 · 2026-12-23 · Installed** · Stage 7.5 closeout: the full backend suite (198 tests), staged build, all 13 Chromium suites (63 tests, 493 verified audit entries, 72 captures in `logs/stage75/passf`) and WebKit (61 of 63 tests; the existing `files.spec.ts` file workspace tests at 390 and 320 px timed out in the thumbnail decode wait, and the same test also fails on dev.17 in WebKit) passed. The outgoing and combined main histories were reviewed; the untracked owner directive and captures are not committed. Published to `origin/main`. Installed on the VM from `main` commit `36f61da`: `deploy-refinement.sh` completed with `COMPLETE 36f61da7125ae59487614ae90810b2d331d59338`; installed `VERSION`, `frontend/dist` and backend match `main`, `/healthz` returned HTTP 200 `{"ready": true}`, `jasper-one` was active, `jasper-workflows.timer` was active and enabled, and checks preserved the protected Administrator identity, password verifier and business record counts with 257 verified audit entries. Physical device checks and owner acceptance remain pending. Stage 7 source is on `main`; dev.17 owner testing resumes with the owner walkthrough. Follow-up after Pass F: bounded the `files.spec.ts` thumbnail decode wait to loaded images and capture mode; `files.spec.ts` passed 7 of 7 tests in WebKit and 7 of 7 in Chromium with 142 verified audit entries. The full WebKit suite reran on the published `0e2f807` source and passed all 63 tests in 5.9 minutes with 496 verified audit entries and 72 new captures in `logs/stage75/passf-webkit-rerun`; existing captures were unchanged. Preserve the earlier paused dev.17 checkpoint below.

**0.7.0-dev.21 · 2026-12-23 · Source verification, installation pending** · Shared accessibility CSS now adds 3 px focus rings, 44 px touch targets, a skip link, mobile menu Escape close with focus return, reduced-motion and forced-colors rules, dialog viewport limits, safe-area offline padding and long-content wrapping. System details and Integrations both return to Admin. Shared status names show Waiting for signature for sent or pending scope agreements while project acceptance keeps Pending. The workflow kickoff row uses the defined edge token. The staged build passed `tsc --noEmit` and Vite with the existing bundle warning. Chromium checks passed `shared.spec.ts` (3 tests) and `refinement.spec.ts` (6 tests) with 27 verified audit entries and 72 captures in `logs/stage75/passe`, including 8 refinement baseline captures in `logs/stage75/passe/refinement`. The combined shared, refinement, integration, project, service, account and workspace suites covered 37 Chromium tests across the full run and the 5-test focused rerun after correcting narrow-width aside padding and theme setup; the focused rerun verified 40 audit entries. WebKit passed all 3 `shared.spec.ts` tests with 18 verified audit entries and captures in `logs/stage75/passe-webkit`. The remaining equipment, files, foundation, policies, qa and review suites passed 26 Chromium tests with 302 verified audit entries. The VM remains installed at `0.7.0-dev.17`; installation, physical device checks and owner acceptance are pending. Preserve the earlier paused dev.17 checkpoint below.

**0.7.0-dev.20 · 2026-12-23 · Source verification, installation pending** · Workflows now separates configured rules, active work and synthetic testing with local navigation, deep links, filters and revision history. Active work leads with overdue, ready, waiting, manual or automatic hold, upcoming and failed groups with project, opportunity, evidence and test labels; Testing shows scenarios, enrollments and diagnostics. The project workspace leads with a header for customer, stage, health and test status, one primary action, grouped next work and blocked or held reasons, collapsed closed outcomes and project plan, and separate final payment and signed project acceptance closeout requirements using readiness vocabulary. A read-only active work action and project board annotations serve the UI without per-row requests; no schema, provider or automatic progression changes. Django checks, migration drift checks and all 6 workflow tests passed, including `test_active_work_summary`. The isolated Chromium run passed 24 browser tests with 112 verified audit entries across refinement, integrations, projects, service and accounts; the 8 new workspace captures are in `logs/stage75/passd` with the refinement baseline. The VM remains installed at `0.7.0-dev.17`; installation, physical device checks and owner acceptance are pending. Preserve the earlier paused dev.17 checkpoint below.

**0.7.0-dev.19 · 2026-12-23 · Source verification, installation pending** · The workflow builder now uses four sections over one draft, compact outcome cards, side-panel or full-screen action editing, sentence-based deadline modes, prerequisite warnings, business-day holidays and separate review, simulation and save. Existing workflows round-trip with equivalent keys, dependencies, anchors and holidays. No backend, schema or provider changes. Isolated Chromium checks passed 22 browser tests with 107 verified audit entries across refinement, integrations, projects, service and accounts. The workflow deadline scroll delta fell from 3195 px to 820 px at 390 × 844 and from 1129 px to 0 px at 1440 × 900; captures are in `logs/stage75/passc/{390,1440}`. The VM remains installed at `0.7.0-dev.17`; installation, physical device checks and owner acceptance are pending. Preserve the earlier paused dev.17 checkpoint below.

**0.7.0-dev.18 · 2026-12-23 · Source verification, installation pending** · Opportunity cards now show Project readiness with one-tap Billing, Agreements, requirement and closeout details. No backend, schema, provider or workflow changes. The isolated Chromium run passed 11 browser tests (31 audit entries); the supplemental WebKit refinement run passed 3 tests (9 audit entries). The VM remains installed at `0.7.0-dev.17`; installation, physical device checks and owner acceptance are pending. Preserve the earlier paused dev.17 checkpoint below.

**Previous paused dev.17 checkpoint** · Local and fetched codex/stage-7-integrations matched [5d5a582](https://github.com/UsedOak/jasper-one/commit/5d5a582848d85fab7df85387be4848ecc317f58c). Remote main was a0739e72bc76f82df06c1d2205ca25c905d4d452 (0.6.0-dev.2). Only the local owner directive was untracked. The checkout and installed VERSION read 0.7.0-dev.17 at that checkpoint. Installed file parity, health, timer verification and owner acceptance were outstanding. After Stage 7.5 only, verify installation, then resume the owner walkthrough on JO7-16 from the confirmed dev.16 kickoff and automatic refresh. Still pending are explicit execution enrollment, independent holds, task and milestone progression, partial and full balance, separate signed acceptance, single completion and evidence-change review. No owner result for these steps yet. Keep JO7-02 and JO7-16 unchanged. Retain the source checks and recovery instructions below.

**0.7.0-dev.17 · 2026-12-21 · Original source handoff** · [Synthetic project execution](STAGE-7-WORKFLOWS.md#synthetic-project-execution) extends the shared scheduler. Stage 7 remains open. The owner confirmed the dev.16 JO7-16 synthetic rehearsal through kickoff and automatic page refresh. Preserve JO7-02 and JO7-16. Only test new execution behavior after explicit project enrollment. No new provider writes, schema changes or automatic enrollment.

**Install and recovery** · Run the verified export's `bash scripts/deploy-refinement.sh --development 192.168.0.140 <verified-sha>` and verify COMPLETE, file parity, readiness and timer state. Before enrollment, pause publishing if recovery is needed and run `bash install.sh --development 192.168.0.140 3117aaed39b14d10a4b4616f69ef18b78335b6fb` from `/home/jarrett/jo7-dev16.niavOF1J`. After enrollment, pause the workflow timer, preserve the database, objects and keys and roll forward with a corrected dev.17 build. Older workers do not enforce execution gates.

**Source checks** · With `source .venv/bin/activate`, `PGPORT=55452 pg_virtualenv -v 18 bash scripts/test-stage7-workflows.sh` passed 28 scenarios and `PGPORT=55454 pg_virtualenv -v 18 bash scripts/verify-access.sh "$PWD" "$PWD/.venv/bin/python"` passed runtime access checks. After adding project API milestone edits and pending acceptance discovery, `PGPORT=55453 pg_virtualenv -v 18 bash logs/dev17/quick.sh` passed the expanded test. The VM wrapper runs Django checks, migration drift detection and `python backend/manage.py test core.test_provider_sync.Monitoring.test_project_execution --noinput` in an isolated database.

`PGPORT=55446 bash logs/stage7f/chrome.sh` and `PGPORT=55447 bash logs/stage7f/webkit.sh` built staged exports, passed eight integration browser tests and verified 28 audit entries per engine. The new UI scenario uses simulated execution responses, keyboard interaction, both themes and widths from 320 to 1440 pixels. The existing bundle size warning remains. Physical devices and live synthetic provider closeout remain unverified.

`PGPORT=55450 pg_virtualenv -v 18 bash logs/dev16/regression.sh` passed 108 tests across mail, provider synchronization, discovery, kickoff, billing, integrations, connections, customers, workflows and projects with four forked workers. Django detected no migration changes. `ruff check backend/core/{execution,kickoff_board,evidence_trial,provider_sync,synthetic_kickoff,test_provider_sync}.py` and the corresponding `ruff format --check` passed. The three edited project and workflow API/engine files retain 32 existing lint findings. `shellcheck scripts/{deploy-refinement,test-stage7-workflows}.sh`, `git diff --cached --check` and `python3 logs/stage7/scan.py` passed.

### Previous dev.16 handoff

**0.7.0-dev.16 · 2026-12-21 · Installed, fresh synthetic rehearsal pending** · [Reusable synthetic kickoff](STAGE-7-WORKFLOWS.md#reusable-synthetic-kickoff) uses versioned workflow definitions, existing encrypted gate bindings, the shared scheduler and original evidence. New enrollments use reserved @example.test identities and an explicit deposit invoice. No migration, automatic enrollment, provider write or operational qualification. Stage 7 remains open. Preserve JO7-02 and all previous evidence.

**Installed checks** · Owner reported completion. All 140 tracked backend and VERSION files matched [3117aae](https://github.com/UsedOak/jasper-one/commit/3117aaed39b14d10a4b4616f69ef18b78335b6fb) byte for byte. `diff -qr` matched the installed frontend to the installer build. Both LAN and public `/healthz` returned ready. `systemctl is-active jasper-one jasper-workflows.timer` reported both active. `systemctl show jasper-workflows.service` reported success and exit code 0 at 15:07:26 UTC. Next, verify the JO7-16 draft checkpoint with new synthetic fixtures. No installed business records or provider data were modified during these checks.

**Install and recover** · Run the verified export's `bash scripts/deploy-refinement.sh --development 192.168.0.140 <verified-sha>` and check COMPLETE, deployed files, readiness and the workflow timer. Before saving new templates or resuming work, the previously verified export is `/home/jarrett/jo7-dev15.KcA2hFaJ`. If necessary, pause publishing and run `bash install.sh --development 192.168.0.140 4ff847ec55e0f8beb72e3c45b1a0ac91c986570a` from that export. Once dev.16 has written new plans or recoveries, pause the workflow timer and preserve the database, objects and keys for a corrected dev.16 installation. Older workers cannot interpret the new plans safely.

**Source checks** · After `source .venv/bin/activate`, `PGPORT=55452 pg_virtualenv -v 18 bash scripts/test-stage7-workflows.sh` passed 27 tests. `PGPORT=55454 pg_virtualenv -v 18 bash scripts/verify-access.sh "$PWD" "$PWD/.venv/bin/python"` passed runtime access checks. `PGPORT=55453 pg_virtualenv -v 18 bash logs/dev16/quick.sh` passed the infrastructure, website and legacy kickoff cases with stale review, restricted access, protected manual holds and replay assertions. The first broad run exposed a workflow approval mismatch for sub-millisecond timestamps. Reproduced with a 999-microsecond review anchor and normalized the anchor to serialized precision. The standalone parallel runner needed an explicit fork start method on this VM.

`PGPORT=55446 bash logs/stage7f/chrome.sh` and `PGPORT=55447 bash logs/stage7f/webkit.sh` built staged archives, passed seven Playwright tests per engine and verified 24 audit entries each. These VM wrappers run `npm --prefix frontend run build` and `pg_virtualenv -v 18 bash scripts/browser.sh integrations.spec.ts` with separate ports and browser configurations. The tests cover real template saves, refresh, keyboard access, touch layouts from 320 to 1440 pixels, theme switching, mocked opportunity activation and mocked recovery. The large bundle warning remains. Physical devices and new provider fixtures are unverified.

`ruff check backend/core/{evidence_trial,kickoff,kickoff_board,provider_sync,synthetic_kickoff,test_provider_sync,website_workflow}.py` and the corresponding `ruff format --check` passed. Ruff reports the same 33 existing findings by code and message across the five changed workflows files as on a892cc8. `shellcheck scripts/{deploy-refinement,test-stage7-workflows}.sh`, `git diff --cached --check` and `python3 logs/stage7/scan.py` check shell scripts, whitespace, local documentation links and common secret patterns.

Final `PGPORT=55450 pg_virtualenv -v 18 bash logs/dev16/regression.sh` passed 107 tests with no migration drift. The test selection is `core.test_mail_sync core.test_provider_sync core.test_kickoff core.test_provider_discovery core.test_billing_sync core.test_integrations core.test_connections customers workflows projects` in an isolated PostgreSQL 18 cluster with development settings. Use the serial Django test runner for the same selection without the local parallel wrapper.

**0.7.0-dev.15 · 2026-12-21 · Installed, owner confirmed [synthetic kickoff](STAGE-7-WORKFLOWS.md#synthetic-kickoff-on-the-installed-vm)** · Preserve the JO7-02 evidence and resulting workflow. Do not repeat activation. Stage 7, physical device checks and production authority remain open.

All 139 tracked backend and VERSION files matched 4ff847ec55e0f8beb72e3c45b1a0ac91c986570a byte for byte. `diff -qr` matched the installed frontend to the installer build. LAN and public readiness checks passed. `systemctl is-active jasper-one jasper-workflows.timer` reported both active. `systemctl show jasper-workflows.service` reported success and exit code 0 at 08:45:55 UTC. The UI result is owner-confirmed. No independent database count of installed projects or tasks was performed.

**Install and recover** · Use `bash scripts/deploy-refinement.sh --development 192.168.0.140 <verified-sha>` in the reviewed export on the VM. No migration or automatic enrollment. Before enabling, recover by running `bash install.sh --development 192.168.0.140 110666b85ef1afd6dd106c034a2dbf28f7736417` from the verified dev.14 export with publishing paused. After enabling, preserve the dev.15 scheduler and task checks. If recovery is needed pause the workflow timer, retain all evidence and install a corrected dev.15 build before resuming. Dev.14 cannot safely interpret synthetic gate bindings or enforce their task holds. Verify the installed files, app readiness and workflow timer.

**Source checks** · With `source .venv/bin/activate` the disposable database runs used `PGPORT=55450 pg_virtualenv -v 18 bash logs/dev13/full.sh` (104 passed, no migration drift, dev.13 regression selection below), `PGPORT=55452 pg_virtualenv -v 18 bash scripts/test-stage7-workflows.sh` (24 passed) and `PGPORT=55454 pg_virtualenv -v 18 bash scripts/verify-access.sh "$PWD" "$PWD/.venv/bin/python"` (runtime access passed). Tested activation from drafts and from the completed rehearsal, failed creation rollback, replay, stale input, explicit invoice purpose, changed payment, task restrictions and retained completions. `PGPORT=55446 bash logs/stage7f/chrome.sh` and `PGPORT=55447 bash logs/stage7f/webkit.sh` built staged exports and passed six integration tests per engine with responsive checks. The bundle warning persists.

`ruff check backend/core/{discovery_jobs,evidence_trial,kickoff,provider_sync,synthetic_kickoff,test_provider_discovery,test_provider_sync,website_workflow}.py` passed. `ruff check backend/{projects/api,workflows/engine}.py --statistics` retains the same 18 findings as the base revision. After sorting local imports, `PGPORT=55452 pg_virtualenv -v 18 bash logs/dev15/quick.sh` passed the three new workflow and billing tests. `shellcheck scripts/{deploy-refinement,test-stage7-workflows}.sh`, `git diff --cached --check` and `python3 logs/stage7/scan.py` verify shell syntax, whitespace, local links and common secret patterns.

**0.7.0-dev.14 · 2026-12-21 UTC · Installed, owner reported JO7-02 passed** · The [single-use rehearsal](STAGE-7-WORKFLOWS.md#jo7-02-live-provider-rehearsal) reached the final checkpoint with synthetic records on the installed providers. Preserve the fixtures. Operator acceptance and deposit designation remain simulated. Work authorization remains blocked.

All 138 tracked backend and VERSION files matched 110666b85ef1afd6dd106c034a2dbf28f7736417 byte for byte. `diff -qr` matched the installed frontend to the installer build. Public and LAN health checks returned ready. `systemctl is-active` confirmed the app and timer. `systemctl show jasper-workflows.service` reported success with exit code 0. The owner confirmed the result in the UI. This check did not independently decrypt stored evidence.

**Installation and recovery** · No schema change. Customer relationship work remains paused. Use a verified git archive and run `bash scripts/deploy-refinement.sh --development 192.168.0.140 <verified-sha>` from that export. To recover, pause customer publishing and run `bash install.sh --development 192.168.0.140 646907d0edcfe354144f1324ed9750dc9450c22e` from the dev.13 export. Check health and the installed version before resuming. Preserve encrypted history. Reverting code leaves provider actions intact.

With `source .venv/bin/activate`, `PGPORT=55450 pg_virtualenv -v 18 bash logs/dev13/full.sh` passed 101 tests using the dev.13 selection below and detected no migration drift. `PGPORT=55452 pg_virtualenv -v 18 bash scripts/test-stage7-workflows.sh` passed all 21 scenarios with mock providers. `PGPORT=55454 pg_virtualenv -v 18 bash scripts/verify-access.sh "$PWD" "$PWD/.venv/bin/python"` passed. `PGPORT=55446 bash logs/stage7f/chrome.sh` and `PGPORT=55447 bash logs/stage7f/webkit.sh` built the frontend and passed six integration tests each, including widths 320, 768, 1024 and 1440. Existing bundle size warning remains. `ruff check backend/core/{evidence_trial,provider_sync,test_provider_sync}.py`, `ruff format --check backend/core/{evidence_trial,provider_sync,test_provider_sync}.py`, `shellcheck scripts/{test-stage7-workflows,deploy-refinement}.sh`, `git diff --cached --check` and `python3 logs/stage7/scan.py` passed. Physical devices, actual provider responses and Stage 7 acceptance remain open.

**0.7.0-dev.13 · 2026-12-21 · Installed** · Verified backend and VERSION against 646907d0edcfe354144f1324ed9750dc9450c22e and frontend assets against the installer export. LAN and public readiness checks passed. The app and workflow timer were active and a post-install workflow run succeeded.

**Original dev.13 notes** · [Website workflow scenarios and authority boundary](STAGE-7-WORKFLOWS.md). No schema changes, enrollment or synthetic writes to installed records. Customer relationship work remains paused. Install from the verified export with `bash scripts/deploy-refinement.sh --development 192.168.0.140 <verified-sha>`. To recover, pause customer publishing, export 01ccbd74bfe3639678c792ca6971f0da5eab749e and use `bash install.sh --development 192.168.0.140 01ccbd74bfe3639678c792ca6971f0da5eab749e` there. Verify version and health before resuming. No changes to the installed Gmail schedule. Live qualification, device verification and owner acceptance remain open.

Source checks with `source .venv/bin/activate` used `PGPORT=55449 pg_virtualenv -v 18 bash logs/dev13/full.sh` (scripts/test.sh selecting core.test_mail_sync, core.test_provider_sync, core.test_kickoff, core.test_provider_discovery, core.test_billing_sync, core.test_integrations, core.test_connections, customers, workflows and projects). 98 passed with no migration drift. `PGPORT=55450 pg_virtualenv -v 18 bash scripts/verify-access.sh "$PWD" "$PWD/.venv/bin/python"` passed isolated runtime checks. `PGPORT=55446 bash logs/stage7f/chrome.sh` and `PGPORT=55447 bash logs/stage7f/webkit.sh` built frontend exports and passed six integrations.spec.ts tests each including responsive checks. Existing bundle warning remains. After refining unchanged verification timestamps and adding the replaced-payment case, `PGPORT=55451 pg_virtualenv -v 18 bash scripts/test-stage7-workflows.sh` passed all 19 scenarios. `ruff check backend/core/{kickoff,website_workflow,provider_sync,test_kickoff,test_provider_sync,test_mail_sync}.py backend/workflows/management/commands/process_workflows.py`, `shellcheck scripts/{test-stage7-workflows,deploy-refinement}.sh`, `git diff --cached --check` and `python3 logs/stage7/scan.py` passed.

**0.7.0-dev.12 · 2026-12-21 · Installed** · JO7-02 automatically linked to one pending agreement, classified Scope of work. JO7-01 remains in review. Literal title comparison used different capitalization.

**Original dev.12 notes** · DocuSeal now compares the full opportunity name and complete job codes without regard to capitalization. Preserve both synthetic cases. Allow scheduled discovery to reconsider the existing JO7-02 submission. Verify one automatic link and Scope of work classification. JO7-01 should stay in review. No schema change. For installation export the verified commit with git archive and run `bash scripts/deploy-refinement.sh --development 192.168.0.140 <verified-sha>` inside the export. For recovery pause customer publishing and run `bash install.sh --development 192.168.0.140 b421f9114d464ab73d8b249fe3e769ec385f4be1` from that previous commit's export. Check health and review existing assignments before resuming. Rolling back code preserves links.

With `source .venv/bin/activate`, `PGPORT=55438 pg_virtualenv -v 18 bash logs/dev11/full.sh` passed 74 tests with no migration drift. After expanding the regex flag alias, `PGPORT=55440 pg_virtualenv -v 18 bash logs/dev12/focused.sh` passed the JO7-02 regression. `PGPORT=55439 bash logs/stage7f/chrome.sh` and `PGPORT=55441 bash logs/stage7f/webkit.sh` passed six integrations.spec.ts tests each with synthetic providers. Existing bundle size warning remains. `ruff check backend/core/{discovery_jobs,test_provider_discovery}.py`, `shellcheck scripts/deploy-refinement.sh`, `git diff --cached --check` and `python3 logs/stage7/scan.py` passed. Installed behavior and physical devices pending.

**0.7.0-dev.11 · Installed** · JO7-01 quote recovered with a name warning. Owner confirmed that JO7-02 appeared in Inkvoice and that editing it updated the same customer without duplication. DocuSeal discovered JO7-02 but failed title matching on Static Website versus Static website.

**Original dev.11 installation notes** · [Customer sync and automatic matching](STAGE-7-LINKS.md#customer-sync). Use the verified export and `bash scripts/deploy-refinement.sh --development 192.168.0.140 <verified-sha>` for install or recovery. Additive core.0011, runtime grants, no bulk enrollment. Keep outbound customer writes off for the initial JO7-01 matching check. Expect a quote name warning after a verified match. The original DocuSeal submission has no matching active contact and should remain in review. No fixture changes, live customer writes, submissions or deliveries during development. Admin activation for new synthetic onboarding, provider permissions, actual write verification, live matching, physical devices and owner acceptance remain separate. Pause customer sync before recovery and preserve all queue evidence. Stage 7 remains open.

Using `source .venv/bin/activate`, `PGPORT=55432 pg_virtualenv -v 18 bash logs/dev11/full.sh` (scripts/test.sh with core.test_billing_sync core.test_provider_discovery core.test_provider_sync core.test_kickoff core.test_integrations core.test_connections customers) passed 73 tests with no migration drift. `PGPORT=55435 pg_virtualenv -v 18 bash logs/dev11/quick.sh` passed eight focused tests including the final duplicate guard for existing checked links. `PGPORT=55437 pg_virtualenv -v 18 bash logs/dev11/upgrade.sh` preserved a client across core.0010 to 0011 without enrollment. `PGPORT=55436 pg_virtualenv -v 18 bash scripts/verify-access.sh "$PWD" "$PWD/.venv/bin/python"` passed the runtime grant, workflow, synthetic billing and audit checks. `PGPORT=55433 bash logs/stage7f/chrome.sh` and `PGPORT=55434 bash logs/stage7f/webkit.sh` built the staged frontend and passed six synthetic integration journeys each, including customer controls and responsive recipient preview. `ruff check backend/core/{billing_sync,test_billing_sync,connections,discovery_jobs,integrations,provider_sync,test_provider_sync}.py`, `shellcheck scripts/{deploy-refinement,verify-access}.sh`, `git diff --cached --check` and `python3 logs/stage7/scan.py` passed.

**0.7.0-dev.10 · 2026-12-20 · Installed** · VM revision and LAN health confirmed. Owner-run comparison verified the same Inkvoice identity, exact job and a one-character billing name difference. The synthetic DocuSeal roles were personal names. · [Automatic matching and quote recovery](STAGE-7-LINKS.md#automatic-matching) implemented. Install or recover from the verified branch export with `bash scripts/deploy-refinement.sh --development 192.168.0.140 <verified-sha>`. Preserve both drafts, signer data and streams. No migration or provider writes. Verify the quote result and stale pointer after scheduled discovery and detail reads. Check DocuSeal role, contact and full title evidence if still unmatched. No live match or acceptance claimed. Stage 7 remains open.

With `source .venv/bin/activate`, `PGPORT=55435 pg_virtualenv -v 18 bash logs/dev10/test.sh` (scripts/test.sh restricted to core.test_provider_discovery core.test_provider_sync core.test_kickoff core.test_integrations core.test_connections) passed 49 tests and migration drift checks. `PGPORT=55436 pg_virtualenv -v 18 bash scripts/verify-access.sh "$PWD" "$PWD/.venv/bin/python"` passed. `PGPORT=55433 bash logs/stage7f/chrome.sh` and `PGPORT=55434 bash logs/stage7f/webkit.sh` built the dev.10 frontend and passed six synthetic integration tests each including role editing and review classification. Subsequent backend refinements covered by the 49 tests. `ruff check backend/core/{discovery_jobs,test_provider_discovery,test_provider_sync,integrations,provider_sync,agreement_titles}.py`, `shellcheck scripts/deploy-refinement.sh`, `git diff --cached --check` and `python3 logs/stage7/scan.py` passed.

**0.7.0-dev.9 · 2026-12-20 · Installed** · VM version, frontend and LAN health verified. Owner screenshots showed invoice draft checked, missing quote ID plus a separate discovered quote and unmatched signer role. · Inkvoice public config reported 0.7.1, API level 1. [Sync and recovery](STAGE-7-LINKS.md) covers UTC verification and retries for eligible matching IDs. Keep both drafts and original links. After installation check the next scheduled quote and invoice results, including any missing-ID warning. No manual UTC change needed for this build. Customer Agreements groups linked DocuSeal submissions by type and shows titles and job context. Check the unmatched submission separately. No migration, authenticated provider reads by Codex, provider writes or live proof of recovery. Install or recover from the verified export with `bash scripts/deploy-refinement.sh --development 192.168.0.140 <verified-sha>`.

With `source .venv/bin/activate`, `PGPORT=55432 pg_virtualenv -v 18 bash logs/discovery/test.sh` (scripts/test.sh restricted to core.test_provider_discovery core.test_provider_sync core.test_kickoff) passed 30 tests and the migration check. `PGPORT=55436 pg_virtualenv -v 18 bash scripts/verify-access.sh "$PWD" "$PWD/.venv/bin/python"` passed. `PGPORT=55433 bash logs/stage7f/chrome.sh` and `PGPORT=55434 bash logs/stage7f/webkit.sh` built the staged archive and passed six synthetic integration tests each after correcting the document type selector. `ruff check backend/core/{agreement_titles,discovery_jobs,provider_sync,test_provider_sync,test_provider_discovery}.py` and `shellcheck scripts/{verify-access,deploy-refinement}.sh` passed.

**0.7.0-dev.8 · 2026-12-20 · Installed** · Owner confirmed. VM VERSION and frontend matched dev.8 and LAN health returned ready. [Separate Inkvoice and DocuSeal review](STAGE-7-LINKS.md#provider-ownership) is implemented and tested offline. The prior combined menu omitted the source of the unmatched DocuSeal submission. Invoice payments remain children of their invoice. No migration, provider changes or relinking. Install or recover from the verified export with `bash scripts/deploy-refinement.sh --development 192.168.0.140 <verified-sha>`. Verify each provider group and keep the original drafts. The quote 404, unverified Inkvoice timezone and unmatched submission remain separate live issues.

With `source .venv/bin/activate`, `PGPORT=55434 pg_virtualenv -v 18 bash logs/discovery/test.sh` (scripts/test.sh with core.test_provider_discovery core.test_provider_sync core.test_kickoff) passed 27 tests including rejected cross-provider assignments. `PGPORT=55435 pg_virtualenv -v 18 bash scripts/verify-access.sh "$PWD" "$PWD/.venv/bin/python"` passed. `PGPORT=55432 bash logs/stage7f/chrome.sh` and `PGPORT=55433 bash logs/stage7f/webkit.sh` built the staged source and passed six integration tests each with mocked providers, including both review lists and payment display. `ruff check backend/core/{provider_sync,discovery_jobs,test_provider_sync,test_provider_discovery}.py`, `shellcheck scripts/deploy-refinement.sh`, `git diff --cached --check` and `python3 logs/stage7/scan.py` passed.

**0.7.0-dev.7 · 2026-12-20 · Installation pending** · Owner screenshots show separate quote 404, invoice timezone warning, narrow review panel and unmatched agreement. [Recovery and controls](STAGE-7-LINKS.md). No account changes. Preserve all records. After installation check the agreement explanation and verify Inkvoice edition before confirming UTC. Unknown quote identity remains unresolved. Use an exact exported release and `bash scripts/deploy-refinement.sh --development 192.168.0.140 <verified-sha>`. No migration. Pause sync for recovery if needed. Reinstall from the verified export. No live provider calls in testing.

Checks with the project virtual environment passed. `PGPORT=55434 pg_virtualenv -v 18 bash logs/discovery/test.sh` (scripts/test.sh with core.test_provider_discovery core.test_provider_sync core.test_kickoff) passed 27 tests. After adding protection against a failed account probe, `PGPORT=55435 pg_virtualenv -v 18 bash logs/discovery/focus.sh` reran all 10 discovery tests. `PGPORT=55436 pg_virtualenv -v 18 bash scripts/verify-access.sh "$PWD" "$PWD/.venv/bin/python"` passed. `PGPORT=55432 bash logs/stage7f/chrome.sh` and `PGPORT=55433 bash logs/stage7f/webkit.sh` built and passed six integration tests each (same archive wrappers as dev.6). UI tested with mocks. `ruff check backend/core/{connections,discovery_jobs,integrations,provider_sync,test_provider_discovery}.py`, `shellcheck scripts/deploy-refinement.sh`, diff and secret checks passed.

**Owner screen · Dec 20, 4:45 PM Eastern** · Discovery on for both. DocuSeal returned one unmatched submission. Inkvoice shows two existing links with issues, quote timezone unverified, invoice scheduled. Gmail automatic sync off. The [upstream schema](https://github.com/pigontech/inkvoice/blob/8c184aa3c83bde436901de10492bc9181217cba2/packages/backend/src/database/migrations.ts#L83-L226) defaults to SQLite UTC. Verify installed build and exact linked warnings before changing time interpretation. No edits to provider data. Preserve both drafts and submission. No ID lookup needed.

**0.7.0-dev.6 · 2026-12-20 · Installed** · Owner confirmed installation of [5aef888](https://github.com/UsedOak/jasper-one/commit/5aef8884a95a8a3b837c4869c05675b95bb1927d) from codex/stage-7-integrations. All 131 tracked backend files and VERSION matched the checkout. Installed frontend matched the release export. Certificate-verified LAN index matched. LAN and public /healthz returned ready. Anonymous integration access returned 403. PostgreSQL, application and workflow timer active. Latest scheduler run succeeded. The installer runs migrations before restarting. Interactive sudo and Administrator access were unavailable for independent migration and scan checks. No provider access by Codex.

Next use [Discovery setup, limits and recovery](STAGE-7-LINKS.md). Preserve both drafts. On synthetic accounts check Admin → Integrations for each provider. Start discovery if off after reviewing quote expiry. Resume from scan status, review count and redacted warnings. No ID entry or new documents required. Production, provider writes, customer export and automatic work release remain disabled. Live response formats and JO7-01 results are unverified. Stage 7 remains open.

Verification from the checkout with `source .venv/bin/activate` passed:

- `pg_virtualenv -v 18 bash logs/discovery/test.sh` (local copy of scripts/test.sh with `python backend/manage.py test core.test_provider_discovery core.test_provider_sync core.test_kickoff --noinput`). 24 passed and no migration drift.
- `pg_virtualenv -v 18 bash scripts/test-service-upgrade.sh` and `PGPORT=55438 pg_virtualenv -v 18 bash scripts/verify-access.sh "$PWD" "$PWD/.venv/bin/python"`. Populated upgrade and runtime permissions passed including synthetic discovery and review. The alternate temporary port avoids a concurrent test cluster collision.
- `bash logs/stage7f/chrome.sh` and `bash logs/stage7f/webkit.sh` (local staged archives with `npm --prefix frontend run build` and `CAPTURE=1 pg_virtualenv -v 18 bash scripts/browser.sh integrations.spec.ts` using separate loopback ports and WebKit configuration). Six passed per browser including 320–1440px checks. Provider responses mocked. Bundle size warning persists.
- `ruff check backend/core/{discovery_jobs,integrations,provider_sync,test_provider_discovery}.py`, `shellcheck scripts/{deploy-refinement,verify-access}.sh`, `git diff --cached --check` and `python3 logs/stage7/scan.py` (local secret and link check).

**Automatic discovery · 2026-12-20** · Supersedes manual JO7-01 steps below. No owner action pending. Keep both drafts. [Owner direction and safeguards](DECISIONS.md#stage-7--automatic-provider-association--2026-12-20). Offline page decoder and candidate matching only. Synthetic tests pass matches into existing link storage. No live transport, request issuer, scheduler wiring or exception UI for discovery yet. Next implement durable association evidence and review for provider-originated records without references, qualify safe listing and revalidate scope before saving. No deployment or schema change. Installed dev.5 remains unchanged.

Verification ran `source .venv/bin/activate`, `ruff check backend/core/*provider_discovery.py` and `pg_virtualenv -v 18 bash logs/discovery/test.sh` (local isolated wrapper equivalent to scripts/test.sh with `python backend/manage.py test core.test_provider_discovery core.test_provider_sync core.test_kickoff --noinput`). All 21 passed, no migration drift. Recovery needs no VM action.

**JO7-01 checkpoint · 2026-12-20** · Owner created both Inkvoice drafts. Preserve them. DocuSeal upload blocked by GitHub file access. Verified the one-page [PDF](fixtures/JO7-01.pdf) on the Stage 7 branch at 6bbe845 with pypdfium2 and matching Git blob IDs. It is absent from main. Resume at step 4 below via the [owner checklist](STAGE-7-LINKS.md#jo7-01--first-installed-read). Await displayed states or a redacted blocker. [Single-entry onboarding](DECISIONS.md#stage-7--enter-customer-details-once--2026-12-20) is required for Stage 7. No runtime change, provider calls or install.

**Paused for JO7-01 baseline · 2026-12-20 UTC** · [Owner checklist and PDF](STAGE-7-LINKS.md#jo7-01--first-installed-read). No runtime change or install. The isolated linked-record and kickoff suites passed 17 tests with `source .venv/bin/activate` and `pg_virtualenv -v 18 bash logs/stage7g/test.sh` (local wrapper for scripts/test.sh with labels core.test_provider_sync and core.test_kickoff). Both orderings produced one release and three tasks, then held work on payment reduction. Ruff passed on backend/core/test_provider_sync.py. No provider access by Codex. Resume from the owner's reported states or blocker. Preserve the existing records. Follow the standing stop rule in AGENTS.md.

**Installed and verified · 2026-12-20 UTC** · [0.7.0-dev.5 direct provider links](STAGE-7-LINKS.md) from [813491f](https://github.com/UsedOak/jasper-one/commit/813491f6dfbcfd27d130c5dc9015cec2bc429baa) on `codex/stage-7-integrations`. The owner confirmed installation. All 127 tracked backend files, frontend distribution and three systemd units matched the release. Certificate-verified LAN HTTPS served matching HTML, CSS and JavaScript and reported ready. Anonymous inbox, integration setup and provider link requests returned 403. The application and PostgreSQL were active. The workflow timer was active and a post-install run succeeded at 07:37:41 UTC. No provider calls or settings changes were made by Codex. Installed-provider qualification and owner review remain open. Enable each development provider before creating eligible fictional records. Production ingestion, external writes and automatic authorization remain disabled.

**Installed and verified · 2026-12-20 UTC** · [0.7.0-dev.4](STAGE-7-DIRECT.md) from [ac47f4e](https://github.com/UsedOak/jasper-one/commit/ac47f4e98494e5f2239de21eb394b0bba8765a56) on `codex/stage-7-integrations`. The owner confirmed manual installation. All 124 tracked backend files, the compiled frontend and the scheduler unit matched the release. Certificate-verified LAN HTTPS served matching HTML and returned ready. Anonymous inbox and integration setup requests returned 403. Application and workflow timer were active and the last job reported success. No live provider tests were performed. Owner acceptance and installed-provider qualification remain open. Use only an isolated mailbox for scheduling. Production ingestion and external business writes remain disabled.

**Development release handoff** · Push each tested development release to the private branch and verify the remote SHA before providing its manual installation command, as directed in [AGENTS.md](../AGENTS.md). Keep the installed SHA separate from subsequent documentation commits. To recreate a release export after an interrupted session, fetch the development branch, verify the recorded release SHA belongs to its history, then use `git archive` on that exact SHA in a fresh directory. Follow the routine VM procedure below.

### Resume on the VM

Work directly as `jarrett` on `jasper-one`. Start in the permanent full-history checkout. A previous Codex session may still open in `/home/jarrett/jo3`.

```bash
cd /home/jarrett/jasper-one
git status --short --branch
git branch -vv
git log -1 --oneline
git ls-remote origin refs/heads/main
cat VERSION /opt/jasper-one/VERSION
```

The private remote is [UsedOak/jasper-one](https://github.com/UsedOak/jasper-one). Local `main` tracks `origin/main`. Check for local work before switching branches. The previous `jo3` comparison repository has 47 staged paths from the Stage 5 project release and two untracked test helpers. Preserve it, the earlier Stage 3 Files edits and the historical release and QA directories. No unfinished feature was carried into this checkout.

### Previous deployment

- **2026-12-18 UTC** · `0.5.5-dev.1` · [c11d56580bc85c6a7cf5bc2c55ecb04fbfbb159c](https://github.com/UsedOak/jasper-one/commit/c11d56580bc85c6a7cf5bc2c55ecb04fbfbb159c). This was also GitHub main at reconciliation. Documentation commits do not change the installed build.
- **Deployment evidence** · The installer applied `core.0003_accounts`. Its pending-migration, sole Administrator, identity preservation, object integrity, audit ledger and isolated role checks passed. These are installation-time results. No privileged account or schema queries were repeated during reconciliation.
- **Direct verification** · All 176 tracked files at that commit matched the deployment archive. Installed backend, version, systemd units and all current frontend outputs matched. The live HTML, JavaScript and CSS matched the build. HTTPS `/healthz` returned ready with a database read. PostgreSQL 18, `jasper-one.service` and `jasper-workflows.timer` were active. The scheduled one-shot service last succeeded.

### Isolated regression on 2026-12-19 UTC

The direct checkout at [3474100](https://github.com/UsedOak/jasper-one/commit/3474100e10056ba91e1969c5d0ecb4cc5fae5217) differed from the deployed release only in documentation. The [release retry](https://github.com/UsedOak/jasper-one/actions/runs/50377806233) passed after the earlier checkout failure. The [handoff branch run](https://github.com/UsedOak/jasper-one/actions/runs/50440601043) also passed.

- PostgreSQL 18 · 91/91 backend tests passed. Django found no migration drift. The separate runtime role check passed, including forced password change, workflow access, restricted administration, retirement and audit. Both clean application install passes succeeded. All five disposable clusters were removed.
- Frontend · TypeScript and the production build passed. Chromium passed all 39 tests and verified 539 audit entries. Supplemental WebKit passed 6 account and dashboard tests and verified 30 entries. All 198 synthetic PNG captures passed file integrity checks. Physical device and owner acceptance remain open.
- Tooling · Activate the VM checkout with `source .venv/bin/activate`. The local report at `logs/baseline-3474100/README.md` records commands, tool versions and the project-local WebKit launcher. Ruff reported 267 findings and flagged 55 files for formatting. ShellCheck reported eight warnings and four notes. No fixes were applied.

### Last verified deployment

**2026-12-19 UTC · 0.5.5-dev.2 · `448afbd383a056970755d648b9d5e478a96b488e`.** Stage 5.5 operational closeout preceded Stage 6 on the development VM. Owner acceptance remains open. On December 19, GitHub `main` fast-forwarded to the published `codex/stage-5-5-closeout` tip [084afff](https://github.com/UsedOak/jasper-one/commit/084affff733de79eab36fe34a4ed2219a0d8e659). Only the changelog and handoff differ from the installed commit. No redeployment was needed. Both hosted checks passed ([run 50456143827](https://github.com/UsedOak/jasper-one/actions/runs/50456143827) and [run 50456156206](https://github.com/UsedOak/jasper-one/actions/runs/50456156206)).

- The owner-run deployment wrapper completed with no migrations to apply. It verified the protected Administrator and business record counts, key and host continuity, five objects with zero orphans, 12 audit entries and isolated runtime role checks.
- Direct checks at 05:44 UTC matched the release export, installed backend, service units and frontend. The live HTML and all ten assets matched byte for byte. The superseded dev.1 JavaScript URL returned 404. The previous build was retained under a root-only directory.
- HTTPS health returned 200 over the LAN both with the LAN address and with the approved hostname supplied locally. Public routing was not tested. A synthetic invalid host returned 400 with one redacted warning and no raw hostname or traceback. Gunicorn started with the control socket disabled, zero control errors and zero automatic restarts. PostgreSQL 18 and the workflow timer were active. The last scheduled run succeeded.

### Stage 5.5 closeout details

- Gunicorn 27 attempted to create a control socket under the service user's inaccessible home. The service and browser harness now use `--no-control-socket`. No additional write access is needed.
- The old recursive copy left 30 extra bundles under the served directory. A sampled old asset returned HTTP 200. The installer now checks the staged build and exchanges directories on the same filesystem with Ubuntu 26.04's `mv -T --exchange`. The previous tree stays under a private `/opt/jasper-one/frontend/.release.*/dist` directory outside WhiteNoise's root. These copies consume space and have no automatic deletion policy.
- The application journal showed 131 rejected Host headers since the dev.1 restart at 20:07 UTC on December 18, each with a traceback. The rejected values fell outside the configured hosts. Their origin is unverified. Keep exact host validation and log a single redacted warning per rejection.
- Shell setup now propagates failures generating temporary credentials, reading the recovery secret or creating isolated storage. ShellCheck reported no warnings and four informational notes. Ruff still reports 267 findings. The Stage 4 snapshot reader sets column and identity state on the preceding COPY header. A synthetic comparison exercised both paths successfully.

Isolated verification passed 92 backend tests, 39 Chromium tests, 6 supplemental WebKit tests, the separate role check and two clean application installs. The browser ledgers verified 538 and 30 entries respectively. A synthetic reinstall retained the old file outside the served tree. Current assets matched byte for byte, the obsolete URL returned 404 and an invalid host returned 400. The local command report is at `logs/closeout/README.md`.

### Owner review and remaining work

| Area | Recorded status and next check |
|---|---|
| Stages 1–4 | Foundation, customers, files, equipment and shared record controls are installed. Stage 4 and its dev.4 refinements have recorded acceptance. Carry forward physical iPhone and iPad file, camera, touch, keyboard and theme checks. |
| Stage 5 | Owner accepted the initial project release. Confirm review of [workflow refinements](modules/WORKFLOWS.md), including independent deadlines, conditions, prerequisites, overrides and revision previews. Preview provisioning remains disconnected. |
| Stage 5.5 | [Account administration](modules/ACCOUNTS.md) is deployed. Owner acceptance remains open. Use separate browser profiles to check Power User business and workflow access, Admin isolation, session revocation, retirement and historical attribution. |
| Operations | Closeout checks passed on the VM. No Jasper One backup timer was listed. Independent backup scheduling remains unverified. |

### Stage 7 development · 0.7.0-dev.3

The owner confirmed all three connections and a successful manual Gmail import and customer link on dev.2. The owner reported installing dev.3 (`1e43595`) and completing the Gmail renewal steps with the Google project marked In production. On December 20 the installed backend and frontend matched the verified export. Certificate-verified LAN HTTPS returned ready and served matching HTML, CSS, JS and callback script. The OAuth return page returned 200. Anonymous Admin, setup API and inbox access returned 403. Application, PostgreSQL and timer were active. The workflow job succeeded at 03:11:14 UTC after restart. Privileged renewal audit metadata was unavailable without interactive authentication. Provider access and grant lifetime were not independently verified. Preserve the existing grant and cursor. No migrations or historical writes. Read [consent renewal](modules/INTEGRATION-SETUP.md) before any Google client change. The owner controls publishing status and consent. No provider requests were made during implementation. Owner review of the already-linked message and button contrast remains open.

The customer timeline projects current correspondence links from the protected inbox without returning sender, subject, body or reason. Current links follow corrections and merges. Detailed historical decisions remain in the inbox. The timestamp is the link time. Header styling preserves primary button text in both themes.

December 20 validation passed 137 backend tests, the frontend build, two overlapping Chromium runs (13 and 6 checks), three supplemental WebKit checks, ledger verification, Ruff and ShellCheck. Logs are in logs/stage7d. Use the existing WebKit wrapper with the focused test filters below. The production build still reports dependency directive and bundle size warnings.

```bash
source .venv/bin/activate
pg_virtualenv -v 18 bash scripts/test.sh
npm --prefix frontend run build
pg_virtualenv -v 18 bash scripts/browser.sh integrations.spec.ts workspace.spec.ts
CAPTURE=1 QR_SAMPLE="$VIRTUAL_ENV/qa/qr.png" pg_virtualenv -v 18 bash scripts/browser.sh integrations.spec.ts policies.spec.ts
# WebKit launcher selection in a disposable export
pg_virtualenv -v 18 bash scripts/browser.sh integrations.spec.ts workspace.spec.ts -g 'Gmail|message without|customer lifecycle at 390'
ruff check backend/core/{connections,inbox,integrations,test_connections}.py
shellcheck scripts/deploy-refinement.sh
```

### Stage 7 development · 0.7.0-dev.2

Local implementation `80242c7` adds the [connection and review workflow](modules/INTEGRATION-SETUP.md). The installer accepts dev.1 and dev.2. Core migration 0006 adds the protected inbox and does not initiate connections. The owner installed `6223c13c37020c89861007231e9fddfa6663be0a` on December 20. All 219 tracked files matched the deployment export. The installed backend and frontend matched the export. Certificate-verified LAN HTTPS returned ready, served matching HTML, JS, CSS and callback script, returned 200 for the Google return page and rejected anonymous access to the integration page, setup API and inbox with 403. Application, PostgreSQL 18 and workflow timer were active. The workflow job succeeded at 02:07:41 UTC after the application restart. These checks did not repeat privileged installer checks, inspect saved credentials, test the external tunnel or contact providers. Never use actual customer data, request credentials or run provider checks on behalf of the owner.

The owner will initiate Google consent and the two development account checks in Admin. No provider access occurred during implementation. Keep live website parsing and approval disabled. Next verify installed API versions, scoped evidence provenance and coverage with owner-authorized synthetic examples. Complete durable recovery, thread and attachment workflows and end-to-end owner review before considering activation.

### Stage 7 development · 0.7.0-dev.1

The owner waived the separate Stage 6 walkthrough and deferred full usability testing until the dependent integrations are available. The published Stage 6 branch and GitHub main were verified at [3f4d513](https://github.com/UsedOak/jasper-one/commit/3f4d513fc0412d31495c4544185bcb98bf952fd0). Both [branch](https://github.com/UsedOak/jasper-one/actions/runs/50520493020) and [main](https://github.com/UsedOak/jasper-one/actions/runs/50520494871) verification passed. Changes since the installed dev.2 export on that branch are documentation only.

The owner confirmed Gmail, Inkvoice and DocuSeal. The local branch `codex/stage-7-integrations` adds [Administrator setup](modules/INTEGRATION-SETUP.md) and [offline contract preparation](STAGE-7.md). No credential request, external adapter activation, live data, production writes or automatic approval. The owner will enter values later in the application. Do not use genuine credentials for VM tests. Migration core.0004 adds encrypted settings and core.0005 protects the separate change history. The deployment wrapper accepts Stage 6 dev.2 and Stage 7 dev.1. The owner confirmed installation of `0f9aa11`. Installed backend and frontend matched the export. HTTPS readiness returned 200 and anonymous integration access returned 403. Application, workflow timer and PostgreSQL 18 were active and the previous workflow job succeeded. These bounded checks did not repeat privileged installation verification.

December 20 offline qualification ran 10,000 synthetic deliveries per policy and 126 backend tests. The comparison and fictional day tests are local test code only. Continue with an offline application inbox, review and correction workflow, transport failure handling and durable provider reconciliation. Keep the provisional schema and external approval blocks. No new installation is needed for these experiments.

### Stage 6 development · 0.6.0-dev.2

Local implementation `8970f69` on `codex/stage-6-service` extends the [Service workspace](modules/SERVICE.md) and [workflow editor](modules/WORKFLOWS.md). The owner amended D07 to allow automated Prospect creation for verified, qualifying website submissions. Reassignment to Client is manual. The owner authorized [Stage 7 preparation](STAGE-7.md). No real mailbox, website, Inkvoice or DocuSeal changes are authorized. O05, O07 and O09 remain open.

**Installed December 19 · `c8e073c16ccd2e49447ec4f1854d409e845faacb`.** The owner confirmed installation. All 198 tracked files matched the pinned export. Installed backend, version, frontend and three systemd units matched. Certificate-verified local HTTPS returned ready for the LAN address and configured Host header. Service, New ticket, Workflows and ten served assets matched the export. Anonymous Service access returned 403 and an unknown Host returned 400. The application and PostgreSQL 18 were active, the workflow timer was active and its last run succeeded. No automatic application restarts or startup errors were observed.

The installed runtime passed `pg_virtualenv -v 18 bash scripts/verify-access.sh` with disposable accounts and data, including coverage, action completion, stale review, retries, blocked approval, retirement and ledger verification. The disposable cluster was removed. The installer checks the build variable, migrations, object integrity, preserved data and ledger with elevated access. These privileged results were not independently observed. Public routing was not tested.

Do not ingest fixtures into installed storage. Verify Service queues, link selection, coverage proposals, workflow dependencies, role separation and physical-device behavior with the owner. Approval-dependent controls remain blocked on this VM. The owner waived separate Stage 6 review and authorized publication and merge. Carry usability testing forward to Stage 7.

Reproduce the isolated checks from the checkout with the activated local environment. The clean application rehearsal runs only in a disposable export. Local logs and launcher commands are in `logs/stage6b/README.md`.

```bash
source .venv/bin/activate
pg_virtualenv -v 18 bash scripts/test.sh
pg_virtualenv -v 18 bash scripts/test-service-upgrade.sh
pg_virtualenv -v 18 bash scripts/verify-access.sh "$PWD" "$PWD/.venv/bin/python"
pg_virtualenv -v 18 bash scripts/test-service-routing.sh
npm --prefix frontend run build
CAPTURE=1 QR_SAMPLE="$PWD/.venv/qa/qr.png" pg_virtualenv -v 18 bash scripts/browser.sh
```

December 19 verification passed 113 backend tests, Django system and migration drift checks, populated upgrades from Stage 5.5 and Stage 6 dev.1, runtime access checks and two clean application install passes. The frontend built with directive and size warnings. All 46 Chromium tests passed with 585 verified audit entries. All seven focused Service tests passed in both Chromium and WebKit with 46 verified entries per run. The full browser and WebKit runs began before the final archive guard. The backend, runtime role, clean install and supplemental focused Chromium checks include that guard. Physical devices and live integration behavior remain unverified.

The routing exercise submitted 96 synthetic requests through 192 delivery IDs and 288 attempts. It produced 12 Prospects, 24 opportunities, 12 tickets and 12 ticket follow-ups. The expected 60 requests stayed in review. No additional profiles, orders or duplicate commitments were created. All 204 journal entries verified. These deliberately selected cases measure correctness, not expected real-world review volume.

### Stage 6 development · 0.6.0-dev.1

The first increment on `codex/stage-6-service` includes manual tickets, isolated request review, ticket-linked draft orders and shared follow-up actions. See the [operator walkthrough](modules/SERVICE.md#operator-walkthrough) and [decisions](DECISIONS.md). External authority remains unavailable. Verify the actual website format from authorized material before enabling any integration. O05 and O07 remain open.

Local results on December 19 include 102 backend tests, 44 Chromium tests and 570 verified browser ledger entries. Final queue and display refinements passed five focused Service tests each in Chromium and WebKit. The upgrade, runtime role checks and two isolated install passes succeeded. The local command report is `logs/stage6/README.md`. Publication, physical device verification and owner acceptance of this increment are pending.

**Installed December 19 · `f40029de282f28fe6434d7537811f9c758a594e9`.** The owner confirmed installation. All tracked files matched the pinned export. Installed backend, frontend, VERSION and three systemd units matched. Local certificate-verified HTTPS returned ready for the LAN address and configured hostname. Both Service pages and all ten served assets matched the export. Anonymous Service API access returned 403 and an unknown Host returned 400. PostgreSQL 18, the application and workflow timer were active. The last scheduled run succeeded. Public routing and privileged installer checks (build variable, live migration state, grants, preservation and ledger) were not independently rechecked.

Run `pg_virtualenv -v 18 bash scripts/verify-access.sh` from this checkout to exercise installed code with a disposable database. The expanded check passed with synthetic accounts. Replaying intake, conversion and draft creation preserved identity. A second operator's stale conversion returned 409. Both roles received 403 on attempted approval. Completing a follow-up preserved the customer wait. Retirement revoked access while retaining attribution. The isolated ledger verified. No fixtures were loaded into the installed database.

Run `pg_virtualenv -v 18 bash scripts/test-service-upgrade.sh` alongside the existing backend and browser suites. The upgrade test populates the previous workflow schema in isolation and checks project signals and tasks after migrating. The browser harness uses only synthetic data. Run the two-pass clean application check in an isolated export. Install the reviewed export using `bash scripts/deploy-refinement.sh --development <assigned-ipv4> <verified-sha>`. The wrapper checks the prior dev.2 installation or a reinstall, compares service record counts and tests both roles on a disposable database. Record the actual installed build separately.

Use [AGENTS.md](../AGENTS.md) for permissions, [decisions](DECISIONS.md) for approved scope, [architecture](ARCHITECTURE.md) for shared contracts and the [roadmap](ROADMAP.md) for gates. Historical stage procedures below reflect their original release. The current routine VM policy supersedes earlier backup confirmation and rehearsal instructions. Preserve data, history, keys and host configuration. Use the release-specific deployment wrapper only for an authorized deployment. Never run first-use owner setup on the existing installation.

Update this section after releases, owner decisions or interrupted work. Record the deployed SHA separately from the current branch, dated verification and gaps, preserved changes, acceptance evidence and next authorized scope. Keep detailed changes in the [changelog](../CHANGELOG.md) and unresolved product decisions in the decision register.

## Installation prerequisites

Use only the dedicated jasper-one development VM. Use a clean Ubuntu Server 26.04.1 LTS amd64 host with working Ubuntu repositories, Git, sudo, an assigned LAN IPv4 address and no conflicting roles, paths or services. The installer uses Ubuntu security updates within the supported series. It checks Python 3.14, Node 22.12+ within 22.x and PostgreSQL 18. Python dependencies and npm packages are pinned. Installation needs network access to Ubuntu, PyPI and npm.

## Fresh development installation

Check out the private repository at the reviewed revision using owner-authorized access or transfer its verified clean tree. Never place access tokens in URLs. From that tree run as an ordinary sudo user, replacing the placeholders locally.

```bash
git status --porcelain
git rev-parse HEAD
bash install.sh --development <assigned-ipv4>
```

For an exact exported tree without .git supply the full verified commit SHA as third argument. Never label an edited tree as a commit. Internal test archives use candidate- followed by the first twelve SHA256 hex digits. Re-run the same revision with the same address. The script installs OS dependencies, builds as the calling user, provisions local peer roles and a database, migrates, grants runtime rights, prepares development TLS and enables systemd. The web process cannot create owners or modify historical audit rows. Local database owners and root are trusted. Build files in /opt/jasper-one, configuration and TLS keys in /etc/jasper-one, reserved file storage in /var/lib/jasper-one and database in the native 18/main cluster. No external live storage.

## First use on a fresh installation

```bash
sudo /opt/jasper-one/manage owner jarrett
openssl x509 -in /etc/jasper-one/tls.crt -noout -fingerprint -sha256
systemctl is-active jasper-one
curl --cacert /etc/jasper-one/tls.crt https://<assigned-ipv4>:8443/healthz
```

Username lookup, recovery and uniqueness ignore case using PostgreSQL ICU comparison. Existing spelling is preserved. If migration 0002 reports a collision, stop for owner review without merging or renaming accounts. Use a new development-only password at the private terminal prompt (14–1024 characters). Compare the self-signed certificate fingerprint out of band before trusting the development site at that HTTPS address. Certificate lifetime is one year. No external routing. For local recovery use the same owner command with --reset and the existing username. Reset invalidates password-bound sessions on next use. No password defaults or automatic account creation. Failed logins have a ten-minute window with five failures per account or twenty per source. Sessions end at browser close or after eight hours. Do not use production data.

## Verification

In an isolated source checkout on the development host after installing dependencies, run the following. Browser libraries are test-only. The PostgreSQL harness checks for a disposable 18/regress data directory before provisioning fixtures.

```bash
python3.14 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
(cd frontend && npm ci --ignore-scripts && npm run build && npm audit --omit=dev)
sudo apt-get install -y --no-install-recommends libatk1.0-0t64 libatk-bridge2.0-0t64 libxcomposite1 libxdamage1 libxfixes3 libxrandr2 libgbm1 libasound2t64 libatspi2.0-0t64 fonts-liberation
(cd frontend && npx playwright install chromium --only-shell)
pg_virtualenv -v 18 bash scripts/test.sh
pg_virtualenv -v 18 bash scripts/browser.sh
```

Tests create ephemeral owner credentials. The browser suite delegates database access to the same grants as the installed service. TLS verification bypass is confined to the disposable localhost test server. Set CAPTURE=1 for synthetic dashboard screenshots under frontend/test-results.

## Customer schema

Migration customers/0001 creates six tables and a sequence. The normal installer applies schema and runtime grants. Sequence gaps are expected after aborted transactions. Never reset it on a populated database. Restore the sequence and relations with the same database. Check the sequence high-water mark and audit revisions before resuming writes. No production import or fixture seeding. No automatic rollback of populated tables. The customer activity ledger is append-only for the runtime role, subject to the same privileged-user caveat as the authentication ledger.

## Failure and recovery

Check systemctl status jasper-one and journalctl -u jasper-one locally, redacting private details. Startup readiness can retry while workers initialize. On failure stop, inspect the error, verify database state and backup, and rerun the same reviewed revision if safe. Installation is not an atomic upgrade. Do not downgrade schemas, recreate the database, delete keys or overwrite storage as a repair. Restore only to an isolated environment with owner approval. This build does not manage backups, key rotation, release rollback, external tamper evidence or production upgrades. Changing the IP or renewing the development certificate requires a separately reviewed operation.

## Stage 2 policy update, 0.2.0-dev.3

customers/0002_merge adds the merge ledger with protected foreign keys and an explicit source/target inequality constraint. No existing rows are rewritten or merged during installation. Keep this table in database backups, along with both the retired and surviving profiles, active links, relationship history and sequence. The installer grants the runtime role SELECT and INSERT only on customers_merge. Verify a rerun reports no pending migrations. Never roll back by dropping a populated ledger. Restore only from a consistent owner-approved backup.

The policy browser tests use an isolated 18/regress cluster and fictional profiles. They exercise both explicit cancellation and actual merges there. Never use installed customer records for a destructive test. Compare pre- and post-install fingerprints of customer, contact, person, location, opportunity and activity tables when no concurrent data entry is expected. No Stage 3 file operations or live integrations are involved.

## Stage 3 private objects · 0.3.0-dev.1

See [Files](modules/FILES.md). The additive files/0001 migration creates five tables without seeding or rewriting business records. The installer provisions libseccomp2 and the pinned renderer wheels. Only the service user owns /var/lib/jasper-one/objects (0700). systemd permits writes there and in PrivateTmp. Do not expose either through static serving or logging. Keep the service account distinct from the schema owner.

With writes paused, run the read-only consistency check as the runtime role from /opt/jasper-one using a temporary development secret.

```sh
sudo -u jasperone bash -c 'cd /opt/jasper-one && JASPER_MODE=development JASPER_HOSTS=localhost JASPER_SECRET="$(openssl rand -hex 40)" venv/bin/python backend/manage.py checkobjects'
```

This checks original and thumbnail hashes against PostgreSQL. Untracked blocks can result from a crash between publish and commit. Investigate discrepancies first. Only after confirming the correct database and storage pair and an independent backup, and with owner authorization, use checkobjects --clean to remove abandoned staging files and unreferenced digest objects. Never use cleanup during recovery. No application action purges referenced objects.

For coordinated recovery stop new work, quiesce the service and capture the database including grants, sequences and ledgers, private objects including thumbnails, protected configuration, keys and exact build together. Use independently encrypted storage outside the SSD. Restore to an isolated VM with external writes disabled. Verify ownership, schema, permissions, customer/file associations, hashes, version history, sample downloads, previews and audit continuity before enabling writes. A database dump, delivery ZIP or thumbnail alone cannot recover the application. Independent restoration remains untested.

On a disposable test cluster the browser script generates artwork and PDFs only in a fresh temporary directory. CAPTURE=1 enables synthetic screenshots in frontend/test-results. The test role must not have update, delete or truncate rights on file history. Never run synthetic workflows against installed data.

## Remote development hostname · 0.3.0-dev.2

The owner manages the existing HTTPS tunnel. Use https://one.jasperitfl.com or the original LAN endpoint https://192.168.0.140:8443. The origin must receive HTTPS and the original Host. No public routing, forwarding-header trust, DNS, certificate, bind or production-mode changes are made by the hostname configuration. The LAN certificate remains local. An allowed hostname alone does not restrict who can reach the login page.

The installer regenerates the LAN base (assigned IP, jasper-one and localhost) and sets JASPER_HOSTS_FILE to /etc/jasper-one/extra-hosts. On first installation only, it copies scripts/extra-hosts containing one.jasperitfl.com. Subsequent updates and reinstalls keep the operator file intact. Include that file in the independent configuration backup and restore it on a replacement disk. Do not edit development.env for persistent additions.

To change the list, use sudoedit /etc/jasper-one/extra-hosts. Keep root ownership and mode 0644. Use one exact ASCII hostname per line. Blank lines and whole-line # comments are ignored. No wildcards, leading dots, ports, paths, URLs or shell syntax. An empty file leaves LAN access only. Validate before restart with the following command on this VM.

```sh
python3 /opt/jasper-one/backend/core/hosts.py 192.168.0.140,jasper-one,localhost /etc/jasper-one/extra-hosts
sudo systemctl restart jasper-one
```

Run the restart only if validation succeeds. A missing configured file or invalid entry fails startup. To roll back, restore the last valid file and revalidate. Recheck LAN and remote /api/session, login, authenticated overview and logout. Browser cookies are Secure, HttpOnly, SameSite Strict and host-only. Separate sign-in is expected for each origin. Never share session cookies between origins or broaden CSRF trusted origins to fix a Host error.

Future System Administration should reuse core.hosts.allowed_hosts, display the immutable LAN base separately, and require audited owner review before a narrowly privileged, atomic configuration update with validation, restart, health verification and rollback. The current runtime cannot edit the file. No generic shell or network controls are exposed.

## Stage 4 · 0.4.0-dev.1

Use the installation procedure above. Run pg_virtualenv -v 18 bash scripts/clean-application.sh from a disposable source tree to exercise a fresh Python environment, npm install/build, empty database, migrations, grants, empty object store, vault key continuity and application checks twice. This does not provision a fresh OS. Run the existing full test and browser commands. To exercise image upload and simulated camera supply QR_SAMPLE as the absolute path to externally sourced ZXing core/src/test/resources/blackbox/qrcode-1/1.png, SHA-256 6908e133d3ce9bdbf3f72bd2c881ea993c6c5d388f8420ac3c87673e2b3f7bd4. The suite never follows the payload.

For the initial development upgrade only, pause user activity, verify the independent VM backup and exact clean tree, then run bash scripts/deploy-stage4.sh --backup-confirmed <assigned-ipv4> <full-verified-sha>. The wrapper targets an empty equipment registry, checks preexisting customer and file data fingerprints, verifies a supplemental root-only local dump and archive, runs install.sh twice and checks migration status, keys, hostname configuration, original objects and service readiness. Do not use this wrapper on populated equipment data. Subsequent installations use install.sh. Treat concurrent customer writes or logins as a reason to inspect a mismatch. No automated restore. Preserve the new encryption key independently after installation. See modules/EQUIPMENT.md.

## Foundation and refinement · 0.4.0-dev.2

Use the existing pinned Python and npm environment. PostgreSQL 18 must provide the trusted pg_trgm extension. Use one disposable directory per browser run. Do not rebuild its assets while the server runs. Start temporary clusters sequentially or with distinct ports.

- Run pg_virtualenv -v 18 bash scripts/test.sh for Django regression, identity, role boundaries, concurrency and search.
- Build the frontend and run CAPTURE=1 QR_SAMPLE=/absolute/path/to/verified/sample.png pg_virtualenv -v 18 bash scripts/browser.sh. Verify the chain after browser writes. Screenshots and camera simulation do not establish physical device acceptance.
- Run pg_virtualenv -v 18 bash scripts/clean-application.sh once for two installation passes. This starts with a clean application environment on a compatible existing OS.
- Run pg_virtualenv -v 18 bash scripts/rehearse-refinement.sh /absolute/path/to/verified-dev1-export for upgrade, exact reinstall comparison, isolated two-revision recovery, journal replay and synthetic timing. Use fictional data only.
- Review the independent restore and pause all user activity during deployment. Run bash scripts/deploy-refinement.sh --backup-confirmed <assigned-ipv4> <verified-commit> from the exact verified tree. The first comparison allows new UUID columns, two registered models, eight permissions and three migrations. The second compares the complete installed baseline. Stop for any unexpected change and inspect before recovery. Keep the original backup.
- Verify sudo /opt/jasper-one/manage verifyledger, checkobjects, service state, host rejection and LAN and external HTTPS. Record the external backup location outside Git. No external routing changes.

## Routine VM deployment · 0.4.0-dev.3

The current AGENTS.md development policy supersedes the earlier deployment gates. Use bash scripts/deploy-refinement.sh --development <assigned-ipv4> <verified-sha> in a verified checkout. The wrapper validates VM identity, hostnames, keys, storage, journal, release version, migration status, service state and local health. Verify external HTTPS after installation. The clean-application test covers reinstall in isolation. Human authentication ends the turn until the owner confirms. Do not poll for completion.

0.4.0-dev.4 uses the same routine deployment procedure as dev.3. Run pg_virtualenv -v 18 bash scripts/test.sh, build the frontend, then run CAPTURE=1 pg_virtualenv -v 18 bash scripts/browser.sh. See frontend/test-results/qa-review-* for synthetic theme and layout comparisons.

## Stage 5 release
Use the supported VM and scripts/deploy-refinement.sh --development <assigned-ipv4> <verified-sha> for dev.4 to 0.5.0-dev.1 or reinstallation. Use the AGENTS.md routine development policy. No backup gate. The additive projects migrations create seven tables, protected identities and a permanent sequence. scripts/runtime.sql applies grants. The deployment wrapper verifies the existing host configuration, key continuity, objects, migrations and integrity chain. Verify the installed build and both HTTPS routes once after the owner's command.

Regression commands from an activated build environment include pg_virtualenv -v 18 bash scripts/test.sh, cd frontend && npm run build, then from repository root CAPTURE=1 pg_virtualenv -v 18 bash scripts/browser.sh. Run pg_virtualenv -v 18 bash scripts/clean-application.sh in an isolated checkout for two application installs. Use only synthetic data. Physical device, actual public endpoint testing and preview hosting are separate.

## 0.5.0-dev.2 development update

Run the backend and browser suites with isolated PostgreSQL 18 clusters. Use scripts/deploy-refinement.sh --development <assigned-ipv4> <verified-sha> from the verified dev.2 checkout on the dedicated VM. The installer adds jasper-workflows.timer. Check the service result, migrations, ledger, object checks, version and both HTTPS routes. Preserve previous physical-device checks. No routine backup or restore rehearsal is required.

## 0.5.5-dev.1

Use the verified Git tree and full commit ID with scripts/deploy-refinement.sh. It compares the existing administrator identity and verifier without printing them, checks business counts and validates the protected profile after migration. It then runs scripts/verify-access.sh inside pg_virtualenv using the installed backend and restricted runtime grants. The synthetic accounts never reach the development database. Require a successful exit, verified ledger, active application and workflow timer, authenticated module checks and separate LAN, external and invalid-host checks. See modules/ACCOUNTS.md for owner acceptance.

## Stage 7 verification commands

For `0.7.0-dev.1` use the Stage 6 dev.2 commands above for backend, upgrade, runtime access, build and browser tests. The routing exercise belongs to Stage 6. Run `pg_virtualenv -v 18 bash scripts/clean-application.sh` in a separate disposable export. Supplemental WebKit uses the VM launcher with `integrations.spec.ts`. See the local command record in `logs/stage7/README.md`. The browser and clean install checks cover the setup application. Offline provider helpers are tested by the backend suite.

December 19 isolated results for dev.1 include 124 passing backend tests, Django migration consistency, populated upgrades from Stage 6, role checks, two clean application passes, TypeScript and Vite build, all 47 Chromium tests with 591 verified audit entries and one supplemental WebKit setup test with 12 verified entries. The build retains the dependency directive and bundle size warnings. Both browsers exercised synthetic setup at 320, 820 and 1440 pixels. The offline history exercise uses 10,000 synthetic changes. The initial offline delivery comparison followed on December 20. Physical devices, OAuth consent, verified external access and actual synchronization remain open.


### December 20 dev.2 verification

Run from the checkout in the pinned environment. Browser and install wrappers use disposable exports. The focused browser run used a separate export on localhost port 18445 for the final merge preview changes.

```bash
source .venv/bin/activate
pg_virtualenv -v 18 bash scripts/test.sh
pg_virtualenv -v 18 bash scripts/test-service-upgrade.sh
pg_virtualenv -v 18 bash scripts/verify-access.sh "$PWD" "$PWD/.venv/bin/python"
pg_virtualenv -v 18 bash scripts/test-inbox.sh
npm --prefix frontend run build
CAPTURE=1 QR_SAMPLE="$PWD/.venv/qa/qr.png" pg_virtualenv -v 18 bash scripts/browser.sh
pg_virtualenv -v 18 bash scripts/browser.sh integrations.spec.ts policies.spec.ts
bash logs/stage7/webkit.sh
bash logs/stage7/clean.sh
ruff check backend/core/{connections,inbox,integrations,test_connections,migrations/0006_inbox}.py
ruff format --check backend/core/{connections,inbox,integrations,test_connections,migrations/0006_inbox}.py
shellcheck scripts/{browser,deploy-refinement,verify-access,test-service-upgrade,test-inbox}.sh
git diff --cached --check
```

Passed 136 backend tests, migration consistency, populated upgrade, restricted runtime checks, two clean installation passes, TypeScript and Vite, Ruff and ShellCheck. Vite retains dependency directive and chunk size warnings. The application inbox received 10,000 deliveries across 1,000 unique messages with seed 71219, reconnecting between ten shuffled passes. Verified 200 Prospects, 400 opportunities, 200 tickets, 400 reviews and 4,400 audit entries. Only the disposable fixture loader authorizes automatic routing. No live provider endpoints or physical devices were tested.

All 49 Chromium checks passed with 597 verified entries. The five focused Chromium checks passed with 36 entries and the three supplemental WebKit checks passed with 18 entries. The consent return test intercepts the code exchange and all transport tests use synthetic responses.
