# Visual Identity & Interaction · 1.4.0

Implementation branch codex/1.4 from verified 40623b7, no intervening main changes. Specification 2b76d77 on codex/plan-1.4 stays separate. Local evidence in logs/14, synthetic only.

1. A — inspect all nine scenes, match a built 390 × 844 and 1440 × 900 baseline and reproduce invisible pending and stale confirmation. Offline Chromium played the study and inspected 15 stills including six scrubs. Style ownership flows from style and module imports through layout, refinement, accessibility, field, adaptive and experience. Retire overrides for the affected controls. Preserve the 1.3 fixture. See the 1.3 route inventory for existing suites.
2. B, C, D1 — shared destination identities, landscape covers, mobile dock, spring and still modes. Reuse personal search history, a bounded count, transactional checklist-only changes and real save feedback. Review the complete study journey before expanding.
3. D2–6 — Overview, command/search, transfers and gallery, compatible count comparison, appearance. Keep upload, financial evidence, grants, server ordering, versioned preferences and session boundaries intact.
4. E–G — module pass, original artwork and controls, keyboard, reduced motion, contrast and responsive review. Keep Motion, Lucide, Radix Slot and dnd kit. Avoid a second ingestion, theme, search or animation owner.
5. H–I — rerun isolated PG18 and both browser engines, explicit optional checks, compare builds and capture actual video. Review and publish tested main and package, check installation, migrations, assets, services and audit independently. Keep device review separate.

A–C and D1 first review. Built tsc/Vite. PG18 scripts/test.sh with projects.tests and core.test_accounts passed, six account checks rerun after isolation and invalid enum cases. Chromium identity, trust, experience and roots passed 9 in 53.5s. Inspected phone stills and adjusted heading width, ring and cover travel. No DB change. Recovery with matching 1.3 static, worker and server together. Next expand D2–6.

## Integrated candidate after 014e933

D2–6 and E. The dashboard now includes a five-row project projection, distribution links, dated work, shortcut tiles and a draft preview. The command dialog keeps native links and input focus. The Files collector still owns native entries, worker limits and revisions. A native dialog uses current scoped image URLs or existing device blobs. Appearance lives in the existing versioned per-account layout, never in branding or a second client store. The report compares current pipeline counts only. Stage membership and exclusions follow the existing server metrics. Open includes accepted. No historical extrapolation or financial arithmetic.

The initial desktop review exposed Escape being consumed by a populated search field, selected icons expanding under a positional selector, receipt collapse timing and a portrait preview URL being revoked on every photo addition. Fixed these and replaced the old 52px placeholder style on illustrated project cards. Initial 21-route screenshots per width in both 390 and 1440 inspected. The Playwright Fetch interception used for the first transfer trial suppressed real XHR progress, so Chromium uses a temporary 1300 ms network delay via CDP for that segment. The upload and verification are real and run in a throwaway database.

Verification so far with the application virtual environment on PATH, each in its own PostgreSQL 18 cluster using pg_virtualenv -v 18. bash scripts/test.sh passed 423 with no model drift. bash scripts/test-stage9-upgrade.sh previous, the fresh variant and bash scripts/test-setup.sh passed including role checks. npm --prefix frontend run build passed. Isolated Chromium dashboard, reports, accounts and search passed 9, both recorded paths passed individually and axe on project, viewer, chart and profile returned no violations. Full browser suites were interrupted before completion. Restarted as persistent isolated test runs, with the optional comparison, trust and demonstration tests separate. Next inspect integrated evidence, resolve regressions, finish measurements and qualify before main.

Reran the personal checklist and core.test_accounts subset in an isolated scripts/test.sh harness after refining customer restrictions and layout-only saves. Seven passed. python3 scripts/test_release.py passed 10 and node frontend/tests/push-worker.mjs passed. No activation, subscription change or integration required.

## Review after fb3b3b9

Frame review caught the cover appearing in two places while the detail read was in flight. The loading view now participates in travel using only artwork geometry and the project seed. Ring travel stays local to avoid crossing text. Completing the last open row now leaves the end of the list visible. Added coverage for aborted appearance persistence, conflicting quick edits, immediate and delayed responses, rapid repeats, real re-completion, empty installations and accessible upload progress. The optional CLEAN_START fixture omits customer, inbox, schedule and work data.

The phone sweep uncovered an old rule hiding the new Administration icons, a wrapping Service heading and extra accessible text on the appearance radio. Corrected all three. Updated two expectations for the new dark heading token and seven decorative Admin icons. The customer contrast test assumed light text on a dark button and could miss an actual theme change after a personal preference was saved. It now checks both polarities at 4.5:1 and selects the theme explicitly. That exposed transient low contrast during background interpolation. Text and backgrounds now change together. The palette reveal stays separate. WebKit also surfaced an in-memory file drop with a FileSystemEntry that could not be reopened. The shared collector reads the dropped Files synchronously while still walking nested directory batches. A separate regression covers mixed input, empty folders, skipped folders and unavailable files.

Browser reproduction uses the compiled assets, the application virtual environment on PATH, and a fresh disposable cluster per command. Replace ENGINE with chromium or webkit. OUT is an absolute writable directory outside the tracked tree. Run the two measurement commands on an otherwise quiet host using chromium. Use a disposable copy for the worker replacement test.

```sh
npm --prefix frontend run build
pg_virtualenv -v 18 bash scripts/browser.sh --browser=ENGINE
EXPERIENCE="$OUT" IDENTITY=1 pg_virtualenv -v 18 bash scripts/browser.sh --browser=ENGINE identity.spec.ts trust.spec.ts
EXPERIENCE="$OUT" CLEAN_START=1 pg_virtualenv -v 18 bash scripts/browser.sh --browser=ENGINE roots.spec.ts -g 'First sign-in'
EXPERIENCE="$OUT" MEASURE=1 pg_virtualenv -v 18 bash scripts/browser.sh --browser=chromium experience.spec.ts
EXPERIENCE="$OUT" IDENTITY=1 MEASURE=1 pg_virtualenv -v 18 bash scripts/browser.sh --browser=chromium identity.spec.ts -g 'Real pointer'
```

The original study remains a separately labeled design reference. The product retains the configured brand, project number, customer, milestones and health, permission-aware actions and links, and localized text. The 390px screen scrolls for the task. Completion confirms the project write and leaves the Planning lifecycle in place. The review media is local and separate from the distribution.

## Release qualification · b46183e

The production build passed. Chromium initially passed 112 with 6 failures and 8 opt-in skips. WebKit initially passed 110 with 7 failures and 9 skips. Focused reruns resolved all failures across both engines, including Admin and notification style assertions, the five-width customer lifecycle in each engine and WebKit 390px legacy phone data (wait for the intercepted read at teardown). Counts across runs are 118 Chromium and 117 WebKit eligible original cases, not two clean single passes. The two-tab cache replacement is Chromium only and passed. Both module galleries, both filmed paths, opt-in experience and trust checks ran separately on both engines. A fresh account with no business records passed the light and dark Work and Overview check on Chromium. The normal fixture and clean-start fixture remain separate.

Final focused evidence includes 4 Chromium trust tests, WebKit delayed-save and conflict checks, the file collector mixed input test (npm --prefix frontend test -- --browser=chromium drop.spec.js), active transfer accessibility, genuine file writes and image inspection. Axe reported no violations on the sampled Work, command, project, upload, gallery dialog, chart and appearance views. No physical device, screen reader or owner acceptance is inferred.

The final 25 fps H.264 recordings are 390 × 844 for 10.52 s and 1440 × 900 for 21.76 s. Inspected the sequences and intermediate frames around travel, draft, confirmation, return and theme. Local synthetic archive Jasper-One-1.4-Review.zip includes the labeled study, same-fixture comparisons, clean start and the two real-time recordings. No evidence media in the package.

## Matched production bundles

Chromium on the same VM using the same isolated experience fixture, HTTPS, worker policy and compiled Vite configuration. Times are nearest-rank p50 / p75 / p95 in ms. Five fresh browser contexts per width with a second warm visit and offline reload. Five samples make the upper percentiles descriptive only. Actions have 20 measured repetitions after two warmups. These are browser timings including automation overhead. Ready includes data and the next frame. Request is the save network interval. afterResponse measures the remainder after seeing the response. They do not time a decorative spring to completion.

- 1.3.0 worker manifest contains 18 local files totaling 1,679,759 bytes (658,342 bytes if gzip compressed separately).
- 1.4.0 worker manifest contains 18 local files totaling 1,733,470 bytes (673,811 bytes if gzip compressed separately).

### Chromium 160.0.8195.19 · 390px

|Task|1.3.0|1.4.0|
|---|---|---|
|cold|261 / 278 / 279|215 / 216 / 231|
|coldReady|323 / 327 / 342|280 / 284 / 300|
|coldUpdate|334 / 336 / 366|288 / 292 / 318|
|warm|154 / 158 / 164|150 / 151 / 152|
|warmReady|159 / 163 / 169|154 / 154 / 156|
|warmUpdate|167 / 170 / 178|162 / 162 / 162|
|offline|60 / 60 / 64|59 / 61 / 71|
|loginToAction|637 / 647 / 650|253 / 256 / 260|
|firstLayout|63 / 64 / 69|87 / 91 / 92|
|modal|47 / 50 / 56|53 / 61 / 74|
|close|26 / 39 / 40|41 / 51 / 53|
|resume|25 / 26 / 27|25 / 36 / 40|
|menu|52 / 54 / 55|64 / 66 / 69|
|move|43 / 44 / 59|43 / 44 / 44|
|pickup|34 / 35 / 36|32 / 34 / 36|
|drop|38 / 39 / 54|25 / 38 / 39|
|typing|28 / 43 / 44|27 / 28 / 29|
|search|43 / 44 / 44|28 / 42 / 43|
|searchReady|235 / 235 / 236|235 / 236 / 251|
|section|58 / 59 / 60|57 / 60 / 62|
|save|43 / 48 / 56|38 / 40 / 47|
|request|56 / 61 / 75|51 / 53 / 58|
|saveReady|131 / 137 / 168|131 / 137 / 149|
|afterResponse|32 / 37 / 51|37 / 46 / 54|
|finance|27 / 27 / 28|27 / 28 / 43|
|scroll|27 / 28 / 28|27 / 28 / 28|

- 1.3.0 observed long tasks during 0 of 286 sampling windows, including warmups.
- 1.4.0 observed long tasks during 0 of 286 sampling windows, including warmups.

### Chromium 160.0.8195.19 · 1440px

|Task|1.3.0|1.4.0|
|---|---|---|
|cold|283 / 284 / 286|218 / 225 / 271|
|coldReady|343 / 408 / 408|295 / 297 / 300|
|coldUpdate|351 / 417 / 420|303 / 306 / 308|
|warm|159 / 161 / 162|155 / 158 / 182|
|warmReady|165 / 166 / 167|159 / 163 / 186|
|warmUpdate|174 / 179 / 183|170 / 172 / 195|
|offline|76 / 76 / 86|60 / 66 / 71|
|loginToAction|613 / 620 / 632|254 / 254 / 278|
|firstLayout|66 / 70 / 75|77 / 83 / 84|
|modal|40 / 42 / 51|43 / 56 / 59|
|close|28 / 39 / 43|34 / 39 / 41|
|resume|25 / 27 / 37|27 / 28 / 28|
|move|44 / 59 / 59|43 / 44 / 44|
|pickup|35 / 35 / 36|35 / 35 / 36|
|drop|25 / 40 / 52|25 / 39 / 40|
|typing|43 / 44 / 44|28 / 43 / 43|
|search|43 / 43 / 44|27 / 43 / 44|
|searchReady|235 / 251 / 251|60 / 75 / 75|
|section|59 / 72 / 88|59 / 60 / 60|
|save|48 / 56 / 67|39 / 41 / 46|
|request|72 / 80 / 112|52 / 53 / 58|
|saveReady|165 / 178 / 207|135 / 139 / 162|
|afterResponse|45 / 47 / 57|45 / 49 / 53|
|finance|27 / 28 / 29|27 / 27 / 28|
|scroll|27 / 28 / 28|27 / 27 / 28|

- 1.3.0 observed long tasks during 0 of 264 sampling windows, including warmups.
- 1.4.0 observed long tasks during 0 of 264 sampling windows, including warmups.

### 1.4 pointer and keyboard pass at 1440px

First column starts at the capturing input event, second includes Playwright positioning and waiting for a stable target. Both end at the sampled frame after the task, including the round trip for Work, project detail and theme, image decoding for gallery, or the insertion marker for drag. These steps are new in this harness. Two warmups then 20 measurements. CPU throttling and latency each run five opens separately.

|Task|Input through sampled frame|Including driver|
|---|---|---|
|work|107 / 108 / 110|145 / 147 / 148|
|return|121 / 127 / 131|157 / 165 / 169|
|draft|11 / 12 / 12|407 / 409 / 413|
|theme|45 / 61 / 65|87 / 103 / 107|
|drag|191 / 192 / 192|193 / 194 / 194|
|gallery|85 / 85 / 90|152 / 202 / 220|
|inspect|12 / 12 / 12|14 / 14 / 14|
|cpu4Open|63 / 65 / 91|65 / 68 / 95|
|delay400Open|19 / 20 / 35|21 / 22 / 37|

Frame spacing 17 / 17 / 17 ms. 52 of 1599 gaps exceeded 50 ms including garbage collection checks. 0 long tasks, longest 0 ms.
Heap after forced collections in MiB (before, after 22 returns, after 22 viewers, after constrained runs) 5.0, 7.3, 8.6, 8.8.
One document, zero open dialogs at every checkpoint. Different routes retain different module caches. This is a bounded test, not a lifetime memory guarantee.

The added worker assets cost about 15 KiB compressed. The phone command and layout editor take slightly longer. The full search has a 150 ms debounce and the search-ready probe waits for a matching visible row, which may already be present on alternating queries. Do not interpret the low desktop number as a guaranteed server improvement. The real draft click took 11 ms median after input. Driver time includes waiting for positioning and scrolling to the checkbox after route change. Keyboard drag includes waiting for the insertion marker. The 390 ms artwork motion and palette reveal are interruptible and do not gate data requests. Keep the richer artwork and local feedback. Physical device frame pacing still needs review.
