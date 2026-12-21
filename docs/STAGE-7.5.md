# Stage 7.5 · Interface Refinement & Usability

## Restart point

Pass A completed on dev.17. The owner directive is preserved locally in `STAGE-7.5-OWNER-DIRECTIVE.md`. Read the [pause checkpoint](DEVELOPMENT.md#current-development-handoff) before resuming. Capture the same synthetic fixture before and after. No shared screens have changed.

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
