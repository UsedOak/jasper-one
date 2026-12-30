# Historical Actions audit · 30 December 2026

## Evidence boundary

[Attempt ledger](CI-HISTORY.csv) covers the repository-wide Actions API from 16 December through Application core #205 (v1.4.0, 19c0189). Three pages at 100 per page without workflow, status, event or branch filters returned 208 runs on 40 distinct heads. All 205 core runs were pushes, including 14 release tags. Three Dependency Graph runs (d prefix) passed. No PR event was returned. Of 208 final outcomes, 150 passed and 58 failed. Of **212 attempts**, 62 failed across 60 runs. #19 failed twice, #21 passed on attempt three and #160 on attempt two. No other attempts were reported.

For each run ID and each attempt from 1 through run_attempt, queried actions/runs/{id}/attempts/{attempt}/jobs and checked the returned job count and step outcomes. One job per attempt. Downloaded the corresponding /logs archive for every failure and checked all 151 members including runner diagnostics. All 62 had job transcripts. Only #203–205 also supplied separate step files. No failed transcript was inaccessible or expired. Step 2 failed twice, step 5 once and step 7 on 59 attempts (11 before browser execution, 48 browser failures). The ledger links to each job and gives the step, UTC start, head, source VERSION, commit, dependency blob IDs and failure codes. Browser columns record downloads and suite headers from failed logs where present. Later green columns use job start order within the workflow, overall, same ref and same SHA respectively. Blanks indicate missing evidence or inapplicability. A later green run can have different coverage.

77 synthetic QA artifact records were listed, none marked expired. The workflow only uploads qa-*.png after success and retains them for seven days. Earlier missing artifacts cannot be reconstructed. Paths in failure logs such as error-context.md are runner-local. No failed-run Playwright trace, screenshot archive or browser network timeline was available from Actions. There is no complete historical archive of local checkouts, load, environment or test executions. Do not infer a historical fix from those gaps.

## Failure index

24 distinct failure groups, including two with unresolved mechanisms. Counts are affected attempts, so multiple rows may describe one job. Dates are December UTC. The ledger provides the individual revisions, releases and subsequent successes. Each range below is inclusive unless a list is given.

|Code|First–last day|Attempts|Core runs|Finding and disposition|
|---|---|---:|---|---|
|pgdg|16|1|1|Runner package sources lacked PostgreSQL 18. 864108d adds PGDG.|
|cluster|16|1|2|Isolation guard rejected the temporary cluster. b4ab345 checks its data directory.|
|sort|17|1|10|Two file picker cases retained Name instead of Revision. b8b5d73 exercises native keyboard selection.|
|priority|18–19|2|19|Priority select timed out twice. 8303910 targets the named combobox.|
|checkout|18|2|21|GitHub connection failure then HTTP 503 before tests. Same SHA succeeded on attempt 3.|
|link|24|2|83,84|Waiting project row incorrectly expected an actionable Inspect link. 275a48f corrects the assertion.|
|reason|24|2|83,84|Hidden alert and review fields collided. 275a48f removes the ambiguous name.|
|plan|24|3|86–88|Populated upgrade requested conflicting migration directions. 2391774 pins the compatible notifications state.|
|eyebrow|24|2|90,91|Service status locator matched multiple headings. ada0fef scopes it.|
|publish|25–27|2|97,114|Last request lost after remove or blocked preview. bfea97d prevents stale detail overwrite and tests with a deliberately held response.|
|schema|25|2|107,108|Numbering test constructed incompatible historical Customer and Project reference columns. 624c4db includes credentials in the historical graph.|
|retry|27–30|7|124,132,144,174,182,187,198|Reports fixture race reproduced and corrected below.|
|vault|27–30|9|128,131,135,142,143,160,165,178,202|Five still-open dialogs and four missing responses in account grant/withdrawal. Intermittent, see limits below.|
|navigation|29|1|168|Power User navigation to Files waited 9 s for load. Unconfirmed mechanism.|
|reverse|28|5|152–156|Numbering rehearsal crossed irreversible website data migrations. b8da43c guards populated reversals. Finance subsequently joined the graph in 26fdd0d.|
|timer|29|9|171,175–177,179–181,183,185|Immediate Stop could submit zero seconds and leave a running timer after HTTP 400. 306124c guards Stop until elapsed time is positive.|
|dialog|30|1|191|Notification dialog viewport mismatch of 32 px. 1eae43b corrected CSS specificity.|
|footer|30|1|191|Two policy and six QA cases relied on removed footer utility styling. 1eae43b uses submit semantics.|
|keyboard|30|13|192–200,202–205|Pickup raced sensor registration. Reproduced below.|
|drop|30|6|197,199,200,203–205|Touch reorder succeeded but Cancel was swallowed. Reproduced below.|
|token|30|2|200,201|Notification dark foreground expected old RGB 242/246/255. b46183e checks the approved 250/249/255.|
|contrast|30|2|200,201|Four widths each, dark contrast calculation inverted and transition could interpolate through weak contrast. b46183e corrects both.|
|icons|30|1|201|Admin expected no SVGs after seven decorative icons were introduced. b46183e distinguishes decorative and accessible content.|
|spring|30|2|203,204|Builder once and readiness twice measured an animated button at 43 px. Reproduced below.|

These are historical diagnoses from log signatures and corrective diffs. Prior application fixes include stale project state, migration safety, timer validity, dialog geometry and contrast. No repeat of those specific errors appears after the cited fixes through #205. #190 was the last green core run before this investigation. The v1.0.0-rc.2, v1.0.1, v1.2.0–1.2.3, v1.3.0 and v1.4.0 tag checks failed. Their results remain in history.

## Reproduction and scope of corrections

* **frontend/tests/roots.spec.ts** — On isolated 19c0189, forcing ArrowDown as soon as data-moving appeared produced Space at 2142 ms, ArrowDown at 2150 and keyboard listener attachment at 2155. The insertion assertion failed. Wait for the first measured position announcement before ArrowDown or Escape. Verify cancellation releases the grip and leaves no move. Wait for the actual command animation in place of the fixed 210 ms delay. The touch case logged pointerup at 1045, a captured Cancel at 1057 and document click suppression ending at 1096. Wait for propagation to reach the document element with a non-bubbling probe outside the React tree. Click Cancel once, verify closure, reopen and verify the unchanged draft. Retain real Chromium CDP touch events and WebKit pointer fallback. Repeating the clipboard case originally caused three duplicate customer conflicts in four passes. Use a distinct synthetic name and email per repeat.
* **frontend/tests/shared.spec.ts** — Measured theme button layout height 44, painted 42.24 at scale .96 then 42.85, 43.35 and 44 during release. An isolated edge press worked. Await the actual CSS scale transition before checking geometry. Retain the existing 43.5 cutoff and all widths. Combine the builder selector list with a comma so the first selector also runs independently.
* **frontend/tests/reports.spec.ts** — After the error appeared the old mock returned success to any subsequent scope request. A foreground visibility event between the alert and Retry reproduced the missing button. Session draft reconciliation and foreground refresh can invalidate the query. Exercise that event and keep returning 503 until actual Retry activation. Still require the restored business metric.
* **docs/CI-HISTORY.csv** and **docs/CI-AUDIT.md** preserve the inventory and interpretation without raw logs, secrets or test data.

Account evidence has lower confidence. ba567c4 added a response waiter, but #160, #165, #178 and #202 show that it did not eliminate timeouts. The same signature occurs in local nav-chromium.log. The failing GitHub logs do not establish whether submission, network dispatch or response handling stalled. Instrumented local grant and withdrawal both had checked valid forms, submit events and HTTP 200 in 49 and 40 ms. #168 was a different navigation wait. Neither establishes a permissions defect. Preserve the 9 s waits, authorization assertions and application behavior. On recurrence, correlate sanitized submit, request, response and navigation events before changing any timeout.

## Local versus hosted qualification

The current path in [.github/workflows/core.yml](../.github/workflows/core.yml) uses Ubuntu 24.04, Python 3.14 (3.14.10 observed), Node 22.22.1, PostgreSQL 18.7 and Playwright 1.66.0. Local Ubuntu 26.04.1 and Python 3.14.4 differ. Same Node, PostgreSQL and locked browser stack. All 59 available failed setup transcripts reaching browser installation downloaded Chrome Headless Shell 160.0.8195.19 build 1259. No browser upgrade explains the late failures. Host scheduling affects event spacing. No evidence supports attributing a particular historical miss to CPU speed alone.

* Local 1.3 qualification in PROGRESS-1.3.md used split selections and capture modes, with separate empty-state and worker exercises. Local roots.log caught return focus and wk1.log caught undo order. These differ from CI's first insertion failure. #193–199 used 121 tests, one worker with 10 skips.
* Local 1.4 chromeall.sh set REFINEMENT_CAPTURE and ISOLATED_WORKER and passed --browser=chromium. chromeall.log recorded 112 passes, 6 failures and 8 skips. wkall.log had 110 passes, 7 failures and 9 skips. Admin, dark token and workspace failures overlap #201. Subsequent focused paths and contrast reruns in PROGRESS-1.4.md do not establish that the final default suite passed together. Local 124-chromium.log also caught the earlier timer failure.
* Hosted #200 selected 124, #201 128, #202–205 134. On 19c0189, #203 development, #204 main and #205 tag all failed. #205 had 111 passes, 2 failures and 21 existing skips. CAPTURE=1 enables QA screenshots. EXPERIENCE, CLEAN_START, IDENTITY, MEASURE, REFINEMENT_CAPTURE and ISOLATED_WORKER gate separate studies or isolated worker mutations. None of the failed interaction cases was skipped. Default order is Playwright discovery with one worker, Accounts early, Reports before Review and Roots, Shared later. Reproduction used new pg_virtualenv clusters, synthetic identities and the same fixture script. The timing failures can occur outside that order. The clipboard repeat conflict is specific to shared fixture state.

## Verification and recovery

Use the workflow on the exact proposed SHA, then independently on main. In a clean checkout with Python venv active and system dependencies installed run:

```sh
python -m pip install -r backend/requirements.txt
python -m pip check
(cd frontend && npm ci --ignore-scripts && npm run build && npx playwright install --with-deps chromium --only-shell)
pg_virtualenv -v 18 bash scripts/test.sh
pg_virtualenv -v 18 bash scripts/test-service-upgrade.sh
CAPTURE=1 pg_virtualenv -v 18 bash scripts/browser.sh
```

Local rehearsal reused installed system libraries with playwright install chromium --only-shell. Django checks and migration drift passed, 423 tests passed and the populated upgrade preserved workflow, service and notification relationships. All 24 focused Chromium checks passed in four repetitions. Four separate fresh-cluster runs of accounts.spec.ts also passed. Use fresh clusters for each standalone run. For repeated interaction checks append the following to the browser command in a separate cluster:

```sh
--browser=chromium --repeat-each=4 -g 'copy reflects|reporting center shows an error|Work cold entry|large type, reduced motion|workflow builder keeps|long names, large amounts'
```

The complete default run and successful artifact upload remain required. Consult the separate [development](https://github.com/UsedOak/jasper-one/actions/workflows/core.yml?query=branch%3Acodex%2Fci-audit) and [main](https://github.com/UsedOak/jasper-one/actions/workflows/core.yml?query=branch%3Amain) job records for post-snapshot results at the publication SHA. No workflow, dependency, application, permission, animation or deployment change. No application version bump, tag or reinstallation. Revert the test commit through normal Git review if necessary. No database recovery is involved.

## Post-snapshot validation

[Development #206](https://github.com/UsedOak/jasper-one/actions/runs/52831086084) on fb7f46f failed step 7, with 112 passed, 21 existing opt-in skips and one keyboard insertion failure. All 11 archive members were readable. The local full default run reproduced that failure despite 24/24 focused passes in each browser. In contrast, 19c0189 had passed all 113 default local cases. The first fix waited for the measured announcement, which was insufficient. Triggering the arrow at that announcement failed three times out of three. One trace showed ArrowDown at 3712 ms and listener registration at 3720 ms. KeyboardSensor.attach queues registration with a zero-delay timer. The updated pickup helper in roots.spec.ts places both rows in view and queues behind that registration on the same browser task source, avoiding any fixed elapsed-time delay. One press still has to produce the insertion marker. The same readiness applies to Escape.

All 21 opt-in Chromium cases passed separately using fresh temporary clusters and the corresponding fixture modes. These comprised six refinement cases, one clean first sign-in, one isolated worker replacement, seven experience and persistence cases and six identity and measurement cases. Release tooling (10 tests) and built push-worker checks passed. This evidence supplements the default suite. Neither a focused pass nor the opt-in runs qualified fb7f46f for main.

The updated keyboard, cancellation and handle-drop cases passed all 15 Chromium executions with five repetitions. The subsequent hosted checks remain linked above.
