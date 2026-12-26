# Stage 8 owner revision · 0.8.0-dev.16

Base `2f3e72c7b2bec793d643bbc437568c5e522f5c2f` contains main `624c4db1fa8faca6aa9b6f08216507d34dd49e95`. The installed VERSION read 0.8.0-dev.15. Stage 9 remains on hold.

## Incident review · JO-10

The Jasper One service journal for December 26, 16:46 through 16:57 UTC, contained five invalid Host rejections and five TLS or protocol rejections. No correlated session, Overview or workflow failure or service restart could be established. No matching proxy access trace was available. None of these entries identifies the reported phone. The historical cause remains unknown.

The previous shell could replace every module after an Overview fetch error, including a background poll at 60 seconds. The reproducible failure path is now local to Overview and System Details. Cached data carries a warning on transient failure. Session access loss clears cached queries and requires a fresh session check. The browser fixture exercises rejected Overview reads, recovery, a slow session and denied access during a ticket draft.

## Acceptance map

| Item | Behavior and verification |
|---|---|
| JO-01 | Shared server fallback for Administrator justification. Preserve custom reasons, duplicate and destructive confirmations, authentication, evidence and permission checks. Exercise alert, customer, equipment, provider, settings and workflow changes. |
| JO-02 | Required alerts show a count, critical count and lead condition. Administrator bulk overrides use the individual fingerprint and audit endpoint for each row. Partial results identify incomplete work. Personal dismissals remain separate. |
| JO-03 | Service separates creation from search and lays out the queues and field drafts at phone widths. Exercise ticket and workflow paths from 320 through 1440 CSS pixels including 430. |
| JO-04 | Fixed grant from password verification. Test same-user separate session, 1799 and 1800 seconds, early warning, masking, manual lock and password change. Old grants require verification again. Equipment-specific access is separate. |
| JO-05 | Administrator manages business configuration and logos. Operational users retain service defaults, calendar, personal choices and workflow configuration. Exercise forbidden writes and unchanged revision history. |
| JO-06 | Submit text, select a restrictive filter or open a saved search. Clear cancels results. Customer lookup waits for input. Verify request counts and delayed responses. |
| JO-07 | Keyboard tabs and scoped metric reads. History and export controls load on selection. Inline scope and format choices avoid detached popovers. Check dates, focus, rotation-sized viewports and print. |
| JO-08 | Three exact minute offsets at most. Verify day and hour defaults, equivalent offsets, 30 days, at deadline and reload. No change to scheduling. |
| JO-09 | The former Testing URL returns to Workflows. No manual event generation, synthetic enrollment or execution buttons. Simulation, history, connection checks and warnings remain. |
| JO-11 | Administrator-only Reporting Center, history and downloads including customer archives. Check role-filtered navigation, old links, anonymous and Power User denial. |
| JO-12 | The login and shell use the active logo URL with digest, proportional sizing and fallback. Check invalid uploads, replacement, removal and theme layouts. |
| JO-13 | Public brand projection adds only the installed VERSION to existing display data. Check actual development version, stable fixture and missing metadata fallback. |

## Installation and recovery

Use the verified branch SHA with `bash install.sh --development 192.168.0.140 <verified-sha>` on the dedicated VM. No dependency or database migration is needed. Verify the footer against System Details after installation. For rollback, use a clean checkout of the base SHA above and the same installer with that SHA. Preserve keys, data and history. The older build has broader settings and reporting access and will display the last uploaded logo even after removal. Restrict use during rollback.

## Verification · synthetic fixtures only

- `PGPORT=56916 pg_virtualenv -v 18 bash scripts/test.sh` passed 327 tests, Django checks, migration drift detection and installer syntax. After adding confirmed logo removal, `PGPORT=56918 pg_virtualenv -v 18 bash logs/owner16/run.sh configuration` passed 38 configuration tests including a new removal regression. The local runner substitutes the selected Django labels in scripts/test.sh. These runs overlap.
- `PGPORT=56904 pg_virtualenv -v 18 bash scripts/verify-access.sh "$PWD" "$PWD/.venv/bin/python"` passed. A disposable copy at port 56920 also exercised logo upload, denied and confirmed removal, retained history and ledger verification under runtime grants.
- `npm --prefix frontend run build` passed including TypeScript and the standard PWA build. Bundler warnings for ignored module directives and chunk size remain. A nonstandard output directory omitted the generated service worker in one preliminary check. Standard builds in isolated copies passed the PWA test.
- `REFINEMENT_CAPTURE="$PWD/logs/owner16/shots2" PGPORT=56917 pg_virtualenv -v 18 bash scripts/browser.sh` ran the full Chromium suite with 97 passes and 2 failures. Both tests passed on rerun. The Overview fixture could recover during automatic navigation refetch before the explicit retry. It now waits for initial requests to settle. The touch check measured a 20px radio glyph instead of its clickable label. Both export fieldsets now test the full label target and keyboard focus.
- Affected Chromium reruns on isolated copies passed 21 tests across accounts, exports, notification settings, owner16, reports, settings and stage83-closeout, then all 7 owner16 tests including a new transient session check. WebKit passed 26 focused tests across credentials, notification settings, owner16, policies, reports, search and service. Final WebKit reruns passed 14 tests across exports, owner16, reports and stage83-closeout, then all 7 owner16 tests. Copies used separate localhost ports, disposable PostgreSQL 18 and the VM WebKit executable. Across runs, 101 distinct Chromium and 32 distinct WebKit cases passed. These are cumulative totals. Reproduce with the same spec names and browser runner.
- Preliminary failures included earlier expectations of mandatory Administrator justifications, former access rules, outdated labels and test fixtures. The serial backend run supersedes a failed parallel harness. The complete Chromium run supersedes an interrupted run whose test build was replaced. No live services were exercised.
- `git diff --check`, shell syntax and Ruff E9, F63, F7 and F82 on changed Python files passed. No installation or physical-device test. On the phone verify Service spacing, scrolling and rotating on Exports, and background recovery while editing. Confirm the installed logo and version after upgrade.
