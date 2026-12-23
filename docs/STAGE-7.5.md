# Stage 7.5 · Interface Refinement & Usability

## Restart point

Passes A baseline, B1/B2 selected opportunity readiness, C workflow builder and deadline editor, D review, directory and project, E shared accessibility and responsive checks and F regression, publication review and owner walkthrough are recorded through dev.22. The owner directive is preserved locally in `STAGE-7.5-OWNER-DIRECTIVE.md` and is not committed. Read the [current checkpoint](DEVELOPMENT.md#current-development-handoff) before resuming. Capture the same synthetic fixture before and after. Stage 7.5 source is complete and published; the full WebKit suite passes all 63 tests on the published source. Installation succeeded on the VM (`0.7.0-dev.22` from `main` commit `36f61da`); version, file parity, health, workflow timer and data preservation were verified. Physical device checks and owner acceptance remain pending, and the paused dev.17 owner testing resumes with the owner walkthrough.

## Control map

| Existing surface and source | Destination |
| --- | --- |
| Customers opportunity card, ProviderLinks lazy panel, provider_sync stored observations and workflow decision | Selected opportunity readiness, distinct sales stage, direct requirement details |
| Provider payment history, signature and archive details | Billing and Agreements, separate scope and acceptance |
| Candidate matching, purpose, type, refresh, unlink, diagnostics | Manage links with existing access, reason and version checks |
| Workflows builder and registry | Basics, Trigger, Actions, Review with one draft |
| Outcome identity, timing, dependency, condition and completion | Compact cards and contextual action editor with ordered prerequisites |
| Simulation, save and revision review | Separate preview and explicit save with stale revision handling |
| Workflow definitions, tasks and kickoff_board | Workflows, Active work and Testing inside the existing workspace |
| Projects summary, WorkPanel, execution summary and provider links | Ready and waiting groups, closeout evidence, secondary test controls |

Keep BusinessAccess and BusinessConfiguration distinct. Preserve restricted and archived guards. Project and service provider panels remain contextual. Never infer a deposit from a quote or balance. Cover absent, unchecked, paused, overdue, invalid, conflicting and changed evidence. Preserve server decisions and avoid requests per directory row.

## Sequence

A baseline → B selected opportunity → C builder and timing → D review, directory and project → E shared accessibility and responsive checks → F regression, publication review and owner walkthrough. Save each checkpoint. Leave dev.17 owner testing paused throughout.

## Pass A captured

On the development VM, ran `REFINEMENT_CAPTURE="$PWD/logs/stage75/before" PGPORT=55446 bash logs/stage75/run.sh`. The local wrapper built a staged archive with `npm --prefix frontend run build` then ran `pg_virtualenv -v 18 bash scripts/browser.sh refinement.spec.ts` on port 18445. Both Chromium touch scenarios passed. The build retained the existing bundle size warning. Eight viewport captures remain local in `logs/stage75/before/{390,1440}` with names opportunity, deposit, workflow and deadline. The isolated operator opened the synthetic site opportunity. The GET fixture supplies a USD 400 accepted quote, signed scope and USD 75 applied to a USD 200 deposit. The editable website example has two independent purchases and a 72-hour preview changed to 84 without saving.

| Task after reaching workspace | Clicks | 390 × 844 | 1440 × 900 |
| --- | --- | --- | --- |
| Expand Billing & agreements and reveal deposit amount | 1 | 1045 px | 744 px |
| New workflow and focus preview Interval | 2 | 3195 px | 1129 px |

Distances are vertical browser scroll deltas to reveal the target, excluding login and navigation. The current opportunity hides the blocker and requires mental subtraction. The builder labels timing as Interval and Event and exposes unrelated purchase forms. Repeat the same fixture after the redesign, updating only navigation, selectors and the stored status projection.

**Next** · Pass B. Customers links identify an opportunity by fragment. Select that row or the sole visible one. Keep lists lazy. The provider panel currently requests candidates and histories together every 30 seconds while expanded. Reuse the existing server decision and restrict a lightweight read separately. Keep project navigation available even when the current observations fail validation. Review the integration browser tests and core.test_provider_sync alongside the new fixture.

### B1 · Stored readiness projection

GET the existing opportunity provider-links route with `?view=readiness`. This omits candidate discovery, history, provider IDs, documents and activation tokens. It preserves the existing gate result, returns current USD cents only for checked records and independently finds a unique active project for the same customer and origin. Restricted workspaces return 403. No schema or runtime changes required for this source checkpoint. The previous full panel still works.

`source .venv/bin/activate` then `PGPORT=55453 pg_virtualenv -v 18 bash logs/stage75/api.sh` passed Django checks, migration drift checks and two isolated tests (Monitoring.test_stored_readiness and Monitoring.test_project_execution in core.test_provider_sync). Verified USD 0, 75 and 200 against 200, stale suppression, no external call, no candidate or history read, restricted access and project navigation. Ruff check and format passed on provider_sync.py and test_provider_sync.py.

**Next** · B2 selected opportunity UI and one-tap detail views. Preserve independent cache keys, existing management operations and context. Extend the capture fixture for both response shapes. No installation or owner acceptance yet.

### B2 · Selected opportunity readiness

The opportunity card now renders a Project readiness section directly beneath identity and sales stage, above the
sales history and management controls. It reads only the stored `?view=readiness` projection with its own
`['readiness', id]` cache key and refreshes every 30 seconds. When one opportunity is visible, or the link targets
it by fragment, the section renders on the card; other opportunity rows link to `?tab=opportunities#<id>` and keep
the list lazy. The section shows the operational answer (Project created, missing Quote, Service agreement or
Deposit, review, verification or pause warning, deposit remaining), the next step, requirement rows and closeout
rows when present, an Open project action and Billing and Agreements buttons. Manage links opens the existing
scoped provider panel; a change in that panel invalidates the readiness query. Restricted and archived cards omit
the section.

One-tap details open a modal dialog that fetches the full opportunity links only when opened, filters to the
selected requirement or the Billing or Agreements scope, and keeps loading, error with Retry, empty, payment and
verification history states. Escape or Close returns focus to the button that opened it. For opportunities the
existing disclosure is labelled Manage links · Billing & agreements. No backend, schema, provider or workflow
changes; the previous full panel still works.

Source verification on the VM, 2026-12-21: `logs/stage75/both.sh` built a staged archive with `git write-tree`,
ran `npm --prefix frontend run build`, then ran
`CAPTURE=1 pg_virtualenv -v 18 bash scripts/browser.sh refinement.spec.ts integrations.spec.ts` in Chromium on
port 18445. 11 tests passed with 31 verified audit entries: eight integration tests and three refinement tests.
The refinement fixture matched Pass A: deposit scroll delta fell from 1045 px to 73 px at 390 × 844 and from
744 px to 63 px at 1440 × 900. Clicking the Deposit requirement opens the detail dialog and Escape restores
focus. The workflow deadline baseline stays 3195 px at 390 and 1129 px at 1440 for Pass C. Eight after captures
are in `logs/stage75/after/{390,1440}`. The supplemental WebKit run (`logs/stage75/wk.sh`, port 18444) passed
3 refinement tests with 9 verified audit entries; its eight captures are in `logs/stage75/webkit/{390,1440}`.

The new test "Readiness never promotes missing or uncertain evidence" checks missing quote, agreement and deposit
links, pending signature, stale, paused and duplicate deposit evidence, suppresses dollar amounts before a
deposit is linked, follows the existing project link during review, and shows Project readiness unavailable with
no readiness region on 403. The build retains the existing bundle size warning. Physical device and owner
acceptance are not done.

**Next** · Pass C workflow builder and timing. Keep the baseline workflow fixture and measure the preview
Interval task change after the redesign. No installation or owner acceptance yet.
### C · Workflow builder and deadline editor

The builder now keeps one in-memory draft across four directly navigable sections with a visible current position: 1 · Basics, 2 · Trigger, 3 · Actions and 4 · Review. It shows an Unsaved changes indicator and warns before discarding edits or replacing a populated draft when Module, Applies to or the trigger changes. Module is locked on revisions. New workflows offer Start blank and Load editable example; trigger-specific fields and an explanatory trigger sentence stay in Trigger. Business holidays appear only when an outcome uses Business days timing, with a date picker, readable list, duplicate and invalid date checks; holidays remain stored per workflow revision.

Actions appears as compact numbered cards with the schedule sentence, condition, dependencies, priority cue and responsible party or completion criteria where meaningful. Cards support Edit, Duplicate, Remove and move up/down buttons; a drag handle is present for pointer reordering. Moving across a prerequisite is blocked with a message naming both outcomes and how to fix the order. Removing an outcome lists its dependents and requires explicit confirmation that clears the dependent prerequisite. Duplicating assigns a new key and never redirects existing dependents. The action editor opens as a desktop side panel and a full-screen phone view, traps focus, closes on Escape or Cancel and restores focus. It groups What happens, When it happens and What it depends on, with Apply changes for the draft action and Save revision for the whole workflow. Condition and prerequisite controls stay behind Add condition and Require another action controls, with active summaries; prerequisites use a searchable picker of earlier outcomes with removable selections. Action and event semantics are preserved: events hide action-only controls, Website release keeps manual completion, and internal workflows hide unsupported controls. Completion criteria, responsible choices and preference-only notification text are explained.

The deadline editor starts with When is this due? and offers Immediately, After a period of time, On a specific date and No deadline (disabled for events). Period timing combines Amount, Unit (Hours, Calendar days, Business days or Weeks) and Starting point (Workflow trigger, Action becomes available or a named prerequisite) on one line and retains the server limits. Fixed timing shows local Eastern date and time. A live sentence summarizes the resulting deadline, and warnings appear when a fixed, trigger-anchored or named-prerequisite deadline could arrive while another prerequisite is incomplete. Changing mode clears incompatible values without touching unrelated edits. Business holidays and all timing still validate through the existing server rules.

Review shows a compact summary of basics, trigger and outcomes with edit links, revision changes with before → after values and future version effect, and separate Simulation · test only facts and results. Simulation results clear after draft edits and always say No actions saved. Enable for future events, reason, acknowledgement and explicit Save revision stay separate from simulation. Save validates the whole draft, lists the first issue per affected section with jump links, keeps the draft on server errors, and on a version conflict explains that the saved workflow changed and offers Reload latest without overwriting. No backend, schema, provider or runtime changes were made.

Verification on the development VM, 2026-12-23: `npm --prefix frontend run build` passed (`tsc --noEmit` then Vite; existing bundle size warning retained). `refinement.spec.ts` baseline capture ran through `logs/stage75/passc.sh` on port 18447 with `REFINEMENT_CAPTURE="$PWD/logs/stage75/passc"`; 4 tests passed with 10 verified audit entries. The workflow fixture now selects 3 · Actions, opens Edit Produce first customer design preview and changes Amount 72 → 84. The deadline scroll delta fell from 3195 px to 820 px at 390 × 844 (scrolling the third card into view; the editor itself opens without window scrolling) and from 1129 px to 0 px at 1440 × 900. Deposit deltas re-measured unchanged at 73 px and 63 px. Eight after captures are in `logs/stage75/passc/{390,1440}`. A second focused run passed 22 Chromium tests with 107 verified audit entries across refinement, integrations, projects, service and accounts. The new test "Existing workflow round-trips through the builder with equivalent definitions and dependencies" checks locked module on revision, five outcomes, conditional and dependent rows, blocked prerequisite move message, all three timing modes, prerequisite warning, business holiday duplicate validation, review revision changes, and saved payload equivalence for keys, conditions, dependencies, anchors, base, notification, fixed date, holidays and enabled state. The same test checks builder width 320–1440 px has no horizontal overflow.

Known limits: shared business calendar storage remains proposed; per-workflow holidays were retained. Version-conflict reload was implemented but is not browser-tested. Physical device checks, installation and owner acceptance are not done.

**Next** · Pass D workflow directory, active work/testing and project workspace. Keep the builder round-trip fixture and baseline captures. No installation or owner acceptance yet.
### D · Workflow directory, active work and testing, and project workspace

Business now separates the workflow workspace into Workflows, Active work and Testing through local navigation that keeps deep links, filters, current selection and browser back behavior. Workflows lists configured rules with a readable name, enabled state, scope, trigger sentence, outcome count, version and active instance statistics, plus search and state or type filters. Each card offers Edit workflow, Test, History and a More menu. Revision history keeps older revisions and execution history stays on the linked project; kickoff templates are labelled separately from configured workflows.

The new read-only Active work action uses BusinessConfiguration and existing provider data without per-row requests. It returns overdue, ready, waiting, hold and upcoming lanes, failed event attempts, workflow usage and summary counts, excluding archived projects and archived or Do Not Engage customers. Overdue work appears first even when held or blocked. Cards lead with the next available action or waiting reason, show the workflow version, responsible party, linked project and opportunity and outstanding evidence, and distinguish manual holds from automatic evidence holds. Resume guidance preserves the existing review and reason requirements. Failed test events stay visible with a Test only · Synthetic label.

Testing is clearly labelled Test only · Synthetic and keeps scenario simulation, enrollments and diagnostics together. Synthetic scenarios select a saved workflow, explain its trigger and simulate the current version without saving or creating actions. Test enrollments retain held-task review and resume with a reason. Diagnostics list failed test event attempts with project links and test labels; non-test failures stay in Active work.

The project workspace header answers where the project stands with name, customer link, lifecycle state, health, test label when applicable, location or domain and one primary action. Project actions now lead with the next action: overdue work first, then ready work, upcoming deadlines and a separate blocked or waiting group with reasons and responsible parties. The summary repeats urgent blocked work without duplicate controls. Closed outcomes and workflow activity are collapsed by default, project milestones and checklist are expandable, and the scope card stays available. Direct Manage controls keep status, priority, responsible party and deadline changes with their consequences, reason requirement and dependent outcomes before confirmation. Existing project controls remain for projects never enrolled in execution, and test execution controls stay visually distinct and secondary below the work groups.

The Billing & closeout card shows final payment and signed project acceptance as separate requirements using the existing readiness status vocabulary. A scope agreement is not counted as signed project acceptance; the card notes when a scope signature is linked separately, and the existing provider links panel remains inside the card. Restricted and archived guards, server decisions and the existing opportunity status vocabulary are preserved. No schema migration, provider write or automatic progression change was made.

Verification on the development VM, 2026-12-23: `python backend/manage.py check`, migration drift checks and all 6 workflow tests passed, including `test_active_work_summary` for overdue, upcoming, manual and automatic holds, failed signal, workflow statistics and Do Not Engage exclusion. The staged archive build passed `tsc --noEmit` and Vite with the existing bundle size warning. `logs/stage75/passd.sh` ran `refinement.spec.ts`, `integrations.spec.ts`, `projects.spec.ts`, `service.spec.ts` and `accounts.spec.ts` on port 18448 with `REFINEMENT_CAPTURE="$PWD/logs/stage75/passd"`; 24 Chromium tests passed with 112 verified audit entries. The new tests check workflow directory filters and deep links, revision history, active work lanes, hold distinctions, evidence and opportunity links, test failure visibility, simulation without saving, diagnostics, mobile navigation and back navigation; and project header, one primary action, grouped work, hold reasons, closed and plan disclosure, closeout separation, dependent form consequences, never-enrolled behavior and 320–1440 px width with no horizontal overflow. Eight workspace captures (directory, active, testing and project at 390 and 1440) are in `logs/stage75/passd` alongside the baseline captures. The existing account, integration, project, service and refinement tests passed. Physical device checks, installation and owner acceptance are not done.

**Next** · Pass E shared accessibility and responsive checks.

### E · Shared accessibility and responsive checks

The shared accessibility layer is imported after all module styles. It gives links, buttons, summaries, inputs, selects, textareas and field containers a visible 3 px focus ring, sets 44 px minimum targets on shared controls across the shell and modules, adds a skip link as the first keyboard stop when signed in, reduces animation for reduced-motion users, adds forced-colors outlines, limits dialogs to the viewport, pads the offline banner for safe areas and wraps long content. The narrow layout keeps the right-side theme control clear of Sign out. The mobile menu closes on Escape and returns focus to its toggle, and the workflow kickoff row uses the defined edge token instead of an undefined line variable.

Readable shared status names are used by readiness, provider progress, item state and history. Sent or pending scope agreements show Waiting for signature, while project acceptance pending keeps Pending. System details and Integrations both provide an Admin return link. The existing charcoal, slate, blue and Inter visual language and both themes are retained without adding nested boxes or badges.

The new `shared.spec.ts` checks the shared shell, skip link focus, keyboard sign-in and activation, mobile menu Escape close and focus return, both Admin return links, target sizes, no document or content overflow and module layouts for Overview, Customers, Opportunities, Projects, Workflows, Service, Equipment, Files, Admin, Integrations and System details at 320, 390, 768, 1024 and 1440 px in light and dark themes. It also checks 200% zoom layouts, ten long workflow actions across widths and themes, keyboard action editing with modal focus containment and focus restore to the edit button, reduced motion, long customer and project names, large quote and deposit amounts, and dialog scroll and focus restore. Existing refinement, integration, project, service, account and workspace suites ran against the staged archive.

Verification on the development VM, 2026-12-23: `npm --prefix frontend run build` passed (`tsc --noEmit` then Vite; existing bundle warning retained). `logs/stage75/passe.sh` on port 18449 ran `shared.spec.ts` and `refinement.spec.ts` with `PASSE_CAPTURE="$PWD/logs/stage75/passe"` and `REFINEMENT_CAPTURE="$PWD/logs/stage75/passe/refinement"`; 9 Chromium tests passed with 27 verified audit entries and 72 captures. The earlier combined run passed 32 of 37 Chromium tests, including all account, integration, project, service and refinement tests; after fixing narrow-width aside padding and theme setup, the focused rerun passed the remaining 5 shared and workspace tests with 40 verified audit entries. The equipment, files, foundation, policies, qa and review suites then passed 26 Chromium tests with 302 verified audit entries. WebKit passed all 3 `shared.spec.ts` tests with 18 verified audit entries and captures in `logs/stage75/passe-webkit`. Existing captures in `logs/stage75/{before,passc,passd}` were not changed. Physical device checks, installation and owner acceptance are not done.

### F · Regression, publication review and owner walkthrough

The final pass ran the repository checks against the staged dev.22 source and reviewed the complete outgoing history. No runtime, schema, provider or workflow behavior changed after Pass E.

**Regression checks** on the development VM, 2026-12-23:

- Backend: `source .venv/bin/activate && PGPORT=55455 pg_virtualenv -v 18 bash scripts/test.sh` ran Django checks, migration drift checks, the full suite across core, customers, files, equipment, foundation, projects, workflows and service, and `bash -n install.sh`; 198 tests passed in 226 s. `ruff check` and `ruff format --check` passed on `backend/core/provider_sync.py` and `backend/core/test_provider_sync.py`. `backend/workflows/api.py` and `backend/workflows/tests.py` keep the existing compact style findings (24 and 6; 20 before Pass D additions across the two files) and were not reformatted in this pass. `bash -n` and `shellcheck` passed on `scripts/deploy-refinement.sh` and `install.sh`.
- Build and Chromium: `logs/stage75/passe.sh` on port 18449 built the staged archive with `tsc --noEmit` and Vite (existing bundle-size warning retained) and ran all 13 `frontend/tests/*.spec.ts` files with `PASSE_CAPTURE="$PWD/logs/stage75/passf"` and `REFINEMENT_CAPTURE="$PWD/logs/stage75/passf/refinement"`. 63 tests passed in 4.5 minutes with 493 verified audit entries. 72 new captures are in `logs/stage75/passf`, including the 8 refinement baseline captures. Test counts by file: accounts 1, equipment 4, files 7, foundation 5, integrations 8, policies 2, projects 2, qa 6, refinement 6, review 2, service 7, shared 3 and workspace 10.
- WebKit: `logs/stage75/passe-wk.sh` on port 18446 ran all 13 suites with captures in `logs/stage75/passf-webkit`; 61 tests passed and 2 failed in 8.8 minutes. The two failures are the existing `files.spec.ts` file workspace tests at 390 and 320 px: they timed out in the capture helper's `.fmArt img` decode wait after the application steps passed, and the same test also fails on the paused dev.17 baseline in WebKit. Chromium passed all 7 files tests. The other 61 WebKit tests passed, including shared, refinement, integrations, projects, service, accounts and workspace. Follow-up after Pass F: the `files.spec.ts` capture helper now waits for loaded thumbnails with a 2-second decode limit and only when capturing, and `files.spec.ts` passed all 7 tests in WebKit and all 7 in Chromium with 142 verified audit entries. The full WebKit suite then reran on the published `0e2f807116818f201c1d3f1a9c557f38d6556268` source: `logs/stage75/passe-wk.sh` on port 18446 ran all 13 suites, passed all 63 tests in 5.9 minutes, verified 496 audit entries and produced 72 new captures in `logs/stage75/passf-webkit-rerun` (including 16 refinement captures). Existing captures in `logs/stage75/{before,after,passc,passd,passe,passe-webkit,passf,passf-webkit}` were not changed (312 files, identical combined SHA-256 manifest before and after).
- **Installation verified** on the development VM, 2026-12-23: `bash scripts/deploy-refinement.sh --development 192.168.0.140 36f61da7125ae59487614ae90810b2d331d59338` completed with `COMPLETE 36f61da7125ae59487614ae90810b2d331d59338`. `/opt/jasper-one/VERSION` reads `0.7.0-dev.22`, and `VERSION`, `frontend/dist` and backend files match `main`. `/healthz` returned HTTP 200 `{"ready": true}`, `jasper-one` was active, and `jasper-workflows.timer` was active and enabled. Deploy checks confirmed the protected Administrator identity, password verifier and business record counts were preserved, and verified 257 audit entries, migrations, keys and configuration. Physical device checks and owner walkthrough acceptance remain pending.
- Publication review: The Pass F commit was pushed to `codex/stage-7-integrations` and merged with current `origin/main`; the combined tree matches the tested branch tree because main's two newer documentation commits were already equivalent to branch commits (`AGENTS.md` matched and the branch kept its Stage 7 roadmap entry). The combined result was published to `origin/main` and the remote SHAs were verified.  `git diff --cached --check` and `python3 logs/stage7/scan.py` passed (local links and secret patterns). The outgoing branch diff contains only tracked source, test, documentation and script files; `docs/fixtures/JO7-01.pdf` is the existing synthetic fixture. The untracked local `STAGE-7.5-OWNER-DIRECTIVE.md` and all captures remain uncommitted. The branch includes the preceding Stage 7 source commits (dev.2–dev.17) already recorded in the handoff; dev.17 installation, physical/provider qualification and owner acceptance stay paused and are not claimed by publication. Main's two newer documentation commits (`AGENTS.md` publication rule and Stage 8 roadmap guidance) were merged and preserved; the Stage 7 roadmap entry from the branch was kept.
- Existing captures in `logs/stage75/{before,after,passc,passd,passe,passe-webkit}` and the installed VM at `0.7.0-dev.17` were not changed.

**Known limitations**: Installation and its direct checks are done; physical-device checks and owner acceptance are not done. Browser checks use Chromium and WebKit with synthetic fixtures. Version-conflict reload in the workflow builder is implemented but not browser-tested. Shared business calendar storage remains proposed; per-workflow holidays are retained. The Vite bundle-size warning remains. Stage 7 provider qualification and live contract checks remain open and paused.

**Relocated controls**:

| Task | Where to find it |
| --- | --- |
| Opportunity answer and blocker | Customers → open an opportunity; Project readiness sits under identity and sales stage |
| Requirement evidence | Readiness row → one-tap details dialog; Close or Escape returns focus |
| Provider management | Manage links · Billing & agreements or Billing and Agreements buttons |
| Workflow timing and action edit | Workflows → New workflow or Edit → 3 · Actions → Edit; side panel on desktop, full-screen on phone; Apply changes saves the draft, Save revision saves the workflow |
| Simulation | Builder Review or Workflows → Testing; results clear after edits and say No actions saved |
| Workflow directory, active work, testing | Workflows → Workflows / Active work / Testing |
| Project next action and blockers | Projects → project header and next action; blocked or waiting work is grouped below with reasons |
| Closeout requirements | Project → Billing & closeout card; final payment and signed project acceptance stay separate |
| System details / Integrations | Admin return link at the top of each page |
| Shared keyboard and touch help | Skip to main content link; 44 px targets; visible focus; Escape closes menu and dialogs and returns focus |

**Owner walkthrough** (prepared on the installed `0.7.0-dev.22` VM; not performed yet):

Open `https://192.168.0.140:8443` on the same LAN, or `https://one.jasperitfl.com`. Accept the local certificate if the browser asks. Sign in with the owner account. Use synthetic records only. Do not send provider mail, share signing links or charge a card. Check both light and dark themes. Record the device, OS and browser, orientation and result for each step.

**Phone · iPhone Safari** (portrait, plus one landscape check):

1. **Shell and version.** Confirm `Admin → System details` shows `0.7.0-dev.22`, then use `Admin` to return. Open `Menu`, open `Customers`, rotate to landscape and back. Expect no horizontal scroll, clipped text or overlapping controls.
2. **Opportunity readiness.** Open `Customers` → a synthetic partially paid opportunity whose `Project readiness` shows `Deposit` and a nonzero `remaining` amount. Confirm the `Project readiness` headline and next step show the remaining deposit and next action before the management controls. Tap `Deposit`, check the detail shows the supporting invoice and payments, then tap `Close`. Confirm the `Deposit` row gets focus. Open `Billing` and `Agreements`; each dialog has the correct title and `Close` returns focus. Expect no clipped amounts or labels.
3. **Builder and deadline.** Open `Workflows` → `Edit workflow` for a workflow with several actions. If none is available, use `New workflow` with the editable example. Open `3 · Actions`, read which outcomes can start together and their prerequisites, then tap `Edit` for the design preview action. On the phone the editor must open full-screen. Change `Amount` from `72` to `84`; confirm the live deadline sentence says `due 84 hours after the workflow trigger`; tap `Apply changes`. Confirm only that action changed and `Unsaved changes` is visible.
4. **Simulation and save.** Open `4 · Review` → `Run simulation` under `Simulation · test only`. Expect `Simulation · No actions saved` and the expected change. Change an earlier value and confirm the stale result clears. Enter `Reason for configuration`, tick `I reviewed the workflow and its effects`, and tap `Save revision`. Use reason `Stage 7.5 phone walkthrough`. Confirm the new revision saves and the builder states that enrolled opportunities keep this revision. Save only on the phone.
5. **Return state.** Open `Customers`, then return to the opportunity or workflow. Confirm the selected record and scroll position are usable, unsaved input is kept or warns before discard, and no revision was saved by accident.

**Tablet · iPad Safari** (portrait and landscape):

1. **Version, layout and zoom.** Confirm `Admin → System details` shows `0.7.0-dev.23` after the fix is installed. Check Overview, Customers, Workflows, Projects and Files in both themes and both orientations. Use Safari page zoom at 200% on Overview and Workflows. Expect no horizontal scroll, clipped text or overlapping controls.
2. **Project blocked work.** Open `Projects` → a synthetic project with blocked or waiting work. Confirm the header shows where the project stands and one primary action. Expected work group order: `Overdue`, `Ready work`, `Upcoming deadlines`, `Blocked or waiting`. In `Blocked or waiting`, each card shows its reason and responsible party, such as `Marked Waiting`, `Manual hold` or automatic hold.
3. **Closeout and cancel.** On the same project, open `Billing & closeout` / `Project closeout`. Confirm `Final payment` and `Signed project acceptance` are separate rows and a linked scope agreement does not mark acceptance as signed. Tap `Manage` in `Ready work` (or `Edit project`), change nothing, and tap `Cancel`. Confirm the form closes and focus returns to `Manage`. Do not send, pay or alter provider records.
4. **Builder side panel.** Open `Workflows` → `Edit workflow` → `3 · Actions` → `Edit` on an action. On the tablet the editor must open as a side panel, not full-screen. If a keyboard is attached, tab through the dialog and press `Escape`; the dialog must close and focus must return to the `Edit` button. Otherwise tap `Cancel` and confirm focus returns. Discard the draft.
5. **Directory and return state.** Use `Workflows` / `Active work` / `Testing` links; confirm the active tab, deep link and browser back work. Make a draft change in the builder without saving, then leave; confirm a warning appears before discarding or the draft remains. Reopen the workflow and confirm the tablet saved no revision.

**Report back**: installed version, device and OS/browser, theme and orientation, pass/fail for each step, and any confusing label, hidden warning, clipped text, overlap or horizontal scroll. If a required synthetic record is missing, report it and do not replace or delete records.

**Follow-up fix · 2026-12-23** · The tablet check found that project action `Manage` → `Cancel` closed the form but left focus on `BODY`. `WorkPanel` now restores focus to the action's `Manage` button after the edit form closes. The isolated WebKit refinement suite passed all 6 tests with 15 verified audit entries, including the 768 px focus-return assertion, on `0.7.0-dev.23`. A separate synthetic opportunity with a partially paid deposit is prepared on the installed VM for the remaining-deposit phone check; existing opportunities and provider records are unchanged.

**Owner phone check · 2026-12-23** · On a physical phone, the owner confirmed the installed `0.7.0-dev.22` build shows the synthetic partially paid opportunity with the `Deposit outstanding` headline, the `Agreement signed. The deposit invoice has $100.00 remaining.` next step, and the `$100.00 of $200.00 received · $100.00 remaining` Deposit row. Other phone and tablet steps were replaced by synthetic checks under the owner direction below.

**Owner direction and Pass G · 2026-12-23** · The owner directed that synthetic browser checks cover layout, scroll, zoom and focus instead of a manual phone and tablet walkthrough, and will report any UI bugs directly. The full isolated WebKit suite passed 57 tests with 6 skipped because refinement tests require `REFINEMENT_CAPTURE`; the focused WebKit refinement run passed all 6 tests and verified 15 audit entries. The full run verified 483 audit entries, including the 320–1440 both-theme shell sweep, 200% zoom, builder keyboard and touch, return focus and 768 px Manage/Cancel focus return. `0.7.0-dev.23` was installed on the VM from `main` commit `75baf59` and verified (`VERSION`, build SHA, health, app service and workflow timer). Manual device checks and owner acceptance remain open.

**Closeout · 2026-12-23** · The owner authorized finishing Stage 7. The paused dev.17 checkpoint was resumed and closed with isolated synthetic checks; see [the current handoff](DEVELOPMENT.md#current-development-handoff) and [Stage 7 verification](STAGE-7-WORKFLOWS.md#verification-and-closeout--2026-12-23). The owner will report UI bugs directly. Preserve existing data and the local owner directive.
