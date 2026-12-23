# Stage 7.5 · Interface Refinement & Usability

## Restart point

Pass A baseline and Pass B2 selected opportunity readiness are recorded on dev.18. The owner directive is preserved locally in `STAGE-7.5-OWNER-DIRECTIVE.md` and is not committed. Read the [current checkpoint](DEVELOPMENT.md#current-development-handoff) before resuming. Capture the same synthetic fixture before and after. Installation, physical device checks and owner acceptance remain pending; Pass C is next.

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
