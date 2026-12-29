# Jasper One 1.2.3 | Websites, renewals and operating costs

Implementation handoff · 29 December 2026 · Based on [1.2.2 at 97e433b](https://github.com/UsedOak/jasper-one/tree/97e433b6fd074287a029c297eb9b094753fa9977)

## Release intent

Make it possible to open a customer's website, understand a connection result, review the right deadline, record an actual cost once, and explain every displayed dollar from a phone. A second operator must be able to see what remains to do without access to financial data. Keep Websites independent in navigation, the customer tabs and existing project associations. Preserve customer Service order access, including historical orders. Do not revert 1.2.1 or 1.2.2.

This is an implementation specification when assigned by the owner. Complete the work, including tests, migration, release documentation, review and publication per AGENTS.md. This document grants no machine privileges or external service access. Installation authority comes from the operating session. Keep machine-specific settings outside the repository.

### Read before coding

1. Fetch current main and inspect status, remotes, active branch, applicable AGENTS.md, docs/DEVELOPMENT.md, docs/RELEASE-1.1-1.2.md, docs/modules/FINANCE.md, PROJECTS, WORKFLOWS, ACCOUNTS, security, installation and release instructions. Check for intervening work or a version collision. Reconcile these requirements with the current product. Preserve equivalent improvements and unrelated changes. Use the next available compatible patch if 1.2.3 is already taken and document why.
2. Work from verified integrated history in a dedicated implementation branch or isolated worktree. The planning branch is only a source of instructions. Keep this checklist available across compaction. Record base SHA, dependencies, initial test state, short decisions and remaining IDs in the development handoff. Do not spend a turn just repeating the plan.
3. First reproduce each suspected defect with an executable test on isolated PostgreSQL and sanitized provider fixtures. Use source observations as leads and verify each behavior at runtime. If a newer change fixes one, prove it and retain the regression test. Use the actual app through browser tests as well as API tests.
4. Build in the sequence below. Start the evidence investigation immediately so a provider limitation cannot stall independent work. Make coherent, tested commits and preserve them remotely per repository policy. At the end test the integrated candidate and examine rendered pages. Resolve defects found in this scope before closeout.

| Order | Deliverable | Exit condition |
|---|---|---|
| 1 | F1 evidence audit and R1 deadline semantics | Written evidence mapping, regression fixtures and separate clocks |
| 2 | F2 source matching and F3 allocation | One cost per payment, safe drafts, understandable allocations |
| 3 | F4 reports and labor | Every supported figure traces to its inputs, exclusions and export |
| 4 | W1 HTTPS and W2 navigation | Honest statuses, action links and preserved context on phone and desktop |
| 5 | Q1–Q4 verification and release | Reconciled money, privacy, upgrade, UI, publication and installation evidence |

All sections are required. The existing owner deferral applies only to unsupported cash metrics as defined in F1. No new module, recurring external probe, provider activation, live financial call, backfill, experimental ingestion, payment, automatic email, DNS change or general redesign belongs to this patch.

## F1 · Establish what Inkvoice can prove

**Trace first.** At baseline, backend/core/provider_sync.py validates applied payment IDs and cents against amount_paid. eligible() uses created_at for the activation floor. The paymentTimes persistence path is fixture-specific. backend/finance/calculations.py reads eligible stored observations and applies payment shares. backend/finance/reports.py calls cash.reconcile with an empty default and incomplete coverage. backend/finance/cash.py handles normalized events in tests. Passing the synthetic calculation suite alone cannot qualify a live metric.

- Produce a field-by-field table in docs/modules/FINANCE.md. For each field give its precise source path, contract/version, meaning, verification, freshness, eligible scope, missing/conflict behavior, supported metrics and test. Inspect authorized versioned contracts and sanitized examples available to the project. Investigate both invoice applications and any existing payment/refund detail contract. Do not infer semantics from a field name. Do not contact a live account, enable trial mode, broaden permissions or create a manual revenue override.
- Cover account, invoice, payment/event identity, currency, applied versus collected amount, effective date versus settlement, gross/net basis, tax treatment, processor fees, adjustment identity/type/date and linkage, verification time, stream, activation floor and completeness. Decide whether one payment can fund several invoices. If yes, distinguish payment identity from individual application identity. Conserve the actual receipt once across applications. When ambiguous, queue review.
- If an existing authorized contract establishes the necessary facts, implement a versioned adapter in the existing verified synchronization path. Validate the complete observation before publishing it atomically. Reference immutable encrypted evidence and preserve superseded snapshots. Key by stable provider identities, independent of link recreation and snapshot retries. Handle replacements, removals, partial reads, duplicate identities and out-of-order results. A disappeared application is not proof of a refund. No background conversion of old undated evidence. No report or page load may trigger synchronization.
- Prove the path from representative provider response through the real non-trial parser, encrypted storage, review, project and business summaries and CSV in isolation. Mock transport only for this integration test. Never inject a finished CashFact as proof of ingestion. Verify the same data remains usable after restart. Retain existing as-of invoice reports and labels.
- If the contract is insufficient, leave the unsupported path disabled. Ship the verified applied-amount view, useful expense/labor reports and specific reason codes. Record the exact missing fields, a minimal sanitized contract example needed next, compatibility implications and the tests that must pass to enable each metric. Do not invent endpoint names or claim provider qualification. The December 29 deferral covers this branch. Proceed through all other work.

### Financial display contract

| Available evidence | Required presentation |
|---|---|
| Verified invoice application with no effective date | “Applied to invoices · date unavailable”, amount and verification time. Keep separate from the selected month's receipts. Never add it to dated revenue. |
| Amount and date established but unknown fee, basis, adjustment or tax coverage | Show supported inputs and the missing fact. Hide only derived figures that require it. Do not assume zero. |
| Stale, conflicting, restricted or partially allocated evidence | Identify scope, included and excluded counts, oldest verification and next review destination. No definitive affected totals. Preserve unrelated verified amounts. |
| Complete dated, tax-resolved USD gross facts | Show verified period collections once, less eligible adjustments. Deduct actual separately posted fees once. |
| Net-only payout | Label net explicitly. Do not deduct a fee again or manufacture a gross margin. |
| Verified complete empty period | Show zero with its basis. A disconnected provider or unreviewed period is never a verified zero. |

Maintain a per-metric availability decision on the server. Separate data coverage from precision. Show known subtotals as partial. Preserve undated applications when the same source later becomes dated without double counting either display. Use the existing fresh-link and eligible customer, purpose and subject checks. Scope reasons and counts to the relevant project, period or business. One unrelated project's allocation problem must not invalidate an otherwise proven business receipt. A customer match alone cannot assign revenue. Recheck reviewed shares on every underlying change. Refunds against split payments need an explicit supported allocation.

## R1 · Protect deadlines, reminders and customer commitments

**Baseline.** backend/projects/terms.py currently handles Renewed, Corrected and Rescheduled through the same deadline-writing path. frontend/src/WebsiteServices.tsx offers the same date controls. backend/projects/renewals.py uses decision, due and band for checkpoint identity. The alert projection slices the first 500 rows before projection. Trace every consuming count, destination and delivery check.

1. Separate “Remind me later” from “Correct dates” and “Confirm renewal”. Keep the real cancellation, renewal, expiry, included-through date, original cycle and immutable history unchanged on a reminder deferral. Require a future business-local follow-up and reason. Preview both dates, including any gap. If already due or if the proposed date crosses the real deadline, warn explicitly and retain due/overdue visibility and escalation. A deferral may suppress lower-urgency repeats only. Waiting, hold, restriction and notification preference rules still apply. No external contact.
2. Store follow-up separately on the decision or reuse an equivalent supported action. Schedule the earliest relevant wake-up across follow-up, next band and retry, honoring backoff. Resume or resolve clears obsolete follow-up work. A worker must not lose a follow-up when a band already exists or send two notifications when dates coincide. Use the shared scheduler and transactional delivery. No per-module worker.
3. Require Administrator evidence and preview for changing an actual contractual date. A correction keeps the cycle. A verified renewal advances it once. Treat a legacy Rescheduled request carrying contractual dates as ambiguous. Return a clear reload/review response for new stale clients, preserve idempotent replay of prior committed intents and keep existing history. Do not infer or undo historical owner changes.
4. Keep provider and per-site promises independent. Use the earliest applicable provider date. Display who pays, who acts, actual deadline, expiry, included-through and days of uncovered commitment when known. Where auto-renew is enabled, ask to verify the result. On a shared service, show the impact on permitted sites before a change. Ending one promise must leave all other coverage intact.
5. Verify A → B → A date corrections, a hold and resume within one band, a changed destination after transfer, and time-zone changes with queued work. Invalidate superseded queue entries, never duplicate a completed delivery, restore an actionable in-app item even if a checkpoint exists. Use a schedule revision only where necessary. A note-only edit must not rearm reminders. Do not replay missed bands in bulk.
6. Distinguish scheduler batching from display limits. Reproduce 501+ decisions including blocked or unprojectable early rows and tied dates. Compute accurate eligible counts and offer deterministic pagination or an explicit bounded preview linking to the full filtered list. Do not replace the cap with unbounded eager loading. Test fair progress beyond two scheduler batches, concurrent workers, one failing row, retry health and stale destinations.

**Fixture R1.** A site launches 2027-02-01. Provider expiry and renewal are 2028-01-15, cancellation cutoff 2028-01-08, promised through 2028-01-31. Show January 8 first and a 16-day gap. On January 2 defer to January 5, then test crossing January 8. Never change any of the three contractual dates. Confirm a provider renewal and verify that the customer promise still requires its own decision. Exercise days 91/90/89, 61/60/59, 31/30/29, 8/7/6, 1/0/−1, late entry at 12 days, DST, overnight catch-up, restrictions, project archival, customer merge and shared-site transfer.

## F2 · Make one payment produce one cost

**Baseline.** Trace backend/finance/{api,models,writes,reports}.py, frontend/src/Finance.tsx and the website term history. bind_source moves an occurrence to Recorded before the draft/post decision. review lists Review occurrences. The two source links are individually unique and mutually exclusive. A renewal points to an expense even after a reversal. Verify draft, skip, abandonment, reversal and replacement behavior end to end. Preserve existing credit caps, immutable allocations and audit revisions.

### Source lifecycle

| Event | Required behavior |
|---|---|
| Open or cancel an editor | No reservation, payment or source mutation. Renewal remains independently saved. |
| Save a draft | Visible pending item with Resume draft and reference. Reserve at most one active draft for this source. No posted total and no “paid” label. |
| Post confirmed payment | Validate current source and version under lock, actual positive cents and paid date. Commit expense, allocation, source state, audit and idempotency result in one transaction. |
| Link an existing payment | Show date, vendor, amount, reference and current allocation. Verify it is eligible, posted, unreversed, non-credit, compatible and not already claimed elsewhere. Never repost it. |
| Discard draft or skip occurrence | Explicit action, reason and history. Release draft reservation safely. Keep review pending unless explicitly skipped. No deletion of posted evidence. |
| Correct or credit | Preserve original evidence. Correction can restate its effective month with explanation. A genuine later credit belongs to its own date. A credit does not automatically reopen a renewal. |
| Reverse mistaken posting | Show “Reversed · review required” and prior reference. Permit a reviewed replacement or link without editing away history or allowing two active postings. Do not reopen the website renewal itself. |

- Keep provider-cycle eligibility tied to the confirmed historical Jasper-paid event. Revalidate service, site membership at the relevant cycle, customer compatibility, activity, reversal and source references. Reviewing a customer promise alone never creates a payable obligation. A later site transfer must not reassign old costs. A customer-paid renewal cannot post through this path.
- A schedule and a renewal can describe one bill. Keep one canonical expense and an audited match to the second source, using an explicit binding or match record if the existing single-source constraint requires it. Enforce uniqueness for each active claim in PostgreSQL. Preserve original source lineage. Do not simply drop single_expense_source or rely on a fuzzy vendor match. Reuse existing source and storage lock ordering. Use stable order for both sources and the expense, check versions again after locks, retry safely.
- Offer “Already recorded?” with filtered candidates from both paths, including eligible occurrence-backed expenses currently filtered out of choices. Exact shared identity prevents a second posting. For ambiguous matches, show the evidence and require link, defer, or “Separate charge” with a reason. A legitimate same-day second purchase must remain possible. Link from both histories to the same record. In Upcoming, distinguish forecasts, review items, pending drafts, recorded, skipped and reversed work. A matched bill appears once in any projected total.
- Repair existing Recorded + Draft, reversed-only and conflicting records through a restartable audited migration or deterministic derived review state. Preserve old IDs, receipts, allocations, nominal dates and original history. Queue ambiguous cases, never infer actual payment or merge unrelated rows. Record before/after state counts and prove posted cents unchanged.
- Verify recurrence anchor Jan 31 → Feb 28 → Mar 31 and leap-day recovery. Preserve the nominal date and amount/allocation at occurrence creation. Future schedule edits must not rewrite old review items. Pause issues no phantom costs. Resume creates review items only. Test a long catch-up, concurrent runs and a failing schedule without starving subsequent items.

**Fixture F2.** Create a $48 Jasper-paid hosting renewal and an overlapping annual occurrence. Save a draft from Upcoming, reload, try to record it from the site in another tab, link/finish once and replay after a lost response. Assert a single $48 business cost, both histories resolve to the same reference and zero pending duplicates. Reverse it, verify zero cost, then replace at $49 and verify exactly $49. Test the reverse entry order, concurrent posting, stale revisions, two identical but distinct purchases, skipped occurrences and a customer-paid negative case.

## F3 · Make allocation clear without adding steps to simple work

**Baseline.** Finance.tsx Editor tracks related records and rows separately. A project share may start blank. A website share can retain the expected amount while the total changes. writes.allocate permits an unapplied remainder. Those are distinct business concepts. Keep them distinct in storage and make the result obvious on screen.

### Suggested defaults for new expenses

| Entry point | First proposed allocation |
|---|---|
| Project → Add expense | 100% to this project. Show its customer and optional site as context. |
| Administrator selects a website with no existing project or explicit shares | 100% to website operations with its customer shown. |
| Confirmed Jasper-paid renewal | Prefill provider, category, cycle and estimate. Prompt for actual amount/date. For one site propose website operations. For a shared plan ask for the split, overhead or intentional remainder. |
| Customer only | Context only. Offer eligible project and website shortcuts, overhead or leave unallocated. Do not guess a project. |
| General expense | Offer project, website, overhead and unallocated. Do not require a fake customer. |
| Existing expense, credit, correction or recurring occurrence | Preserve the reviewed allocation or applicable historical split. Never overwrite it with a context default. Show credit limits per destination. |

1. Use one compact “Charged to” area. Show a removable named destination with full amount, Change and Split cost. Put references and secondary detail behind expansion. Explain “Related records help you find the expense. Shares decide where the cost counts.” Keep the existing simple amount, vendor, category and date path fast.
2. Track suggestion state separately from explicit user edits. A single untouched automatic row follows valid amount changes in exact cents whether the amount or destination was entered first. An edited share, split, cleared suggestion, restored draft or recurring template is manual. Never silently rebalance it. Offer “Use remaining” and “Assign full amount” when valid. If a project is already selected, choosing a related site must not double-book or silently replace it.
3. Always preview Total, Assigned and Remaining. For a partial split use “$6.00 unallocated · counts in business costs only”. Confirm intentional remainders at posting with one inline choice. Permit incomplete drafts without posting. Block over-allocation before submission and enforce it again on the server. Reject invalid money precision, negative shares, duplicate targets, out-of-bounds amounts and stale destinations. Sum integer cents. If percentages exist, use deterministic largest remainders with a stable tie break and preview before save.
4. Scope ordinary selectors by current customer and relevant project/site relationships. Show names, domains and reference numbers. Changing a customer must identify incompatible site, service and share choices before clearing them. Preserve compatible edits. A deliberate Administrator shared allocation may span customers without assigning the whole receipt to each. Use a clear shared mode and revalidate server-side. Resolve prior links by ID, including after rename. Prevent legacy partial edits from clearing links silently. Make relation corrections discoverable with history.
5. Keep business cost, direct project share, ongoing site cost, overhead and unallocated remainder separate. In a project show “Your share $30 of $48” alongside the source detail. Group sites by stable ID with a domain label, including old or renamed sites. Use references to disambiguate duplicate names. Reconcile the sum of destinations and remainders to the parent amount including credits. No extra cost from a direct relationship.
6. Keep a stable intent ID through retry of the identical request after uncertain success. Query committed state before resubmitting. Reject changed content with a previously committed intent. Preserve draft on validation, timeout, 409 or upload failure. Refresh website terms, register, forecast, project, customer and report queries affected by a successful change. Test browser Back, account switch and two devices.

**Fixture F3.** Enter an estimate of $48 then actual $52.13. Untouched single share becomes $52.13. Manually split $30 and $12. Remaining $10.13 is visible. Change total to $48 and preserve both shares with $6 left. Assign $6 overhead, then correct the split and verify the old revision. Reject $48.01 allocated against $48. Test entering amount first, removing the suggestion, switching customers, changing a service, editing a draft, restoring a previously shared split and a $0.01 remainder.

## F4 · Make Reports answer “where did this come from?”

- In Reports → Profitability keep the selected business month, project scopes lifetime by default, and one compact first screen. Show supported amounts, direct “Review evidence” action and a short concrete reason for unavailable figures. Example: “$400 applied to invoices. Payment dates are unavailable, so December collections cannot be calculated.” Only use this when the actual evidence supports it. Avoid repeating a general warning across every card.
- From a total open a filtered, paginated contributor list with date or undated status, reference, basis, share versus parent, adjustments, exclusions and direct permitted destination. Keep selection and scroll on return. reports.summary currently truncates source to 25 after hashing. Provide a complete drill-down with full-selection counts and totals. Exercise >25 contributors and independently paged expenses, payments, schedules, labor and trips. No false empty sections when another section advances.
- Use a single server projection for summary, project comparisons, detail and CSV. Month boundaries are [local start, next local start) in the business timezone. Use actual payment, refund and expense effective dates. Lifetime and selected period must be labelled on screen and export. Capture one consistent as-of, basis, freshness and filter set. A changed expense, evidence, time, allocation or timezone between preview and download forces a new preview. No partial stream on conflict. Do not silently refresh and download. Keep spreadsheet formula protection and audit successful downloads.
- Direct contribution = eligible collections after pass-through taxes and adjustments minus assigned posted costs net of credits. Margin uses strictly positive corresponding collections. Hourly contribution uses summed exact elapsed seconds divided into contribution, rounded half-up only at display. Allow losses. Label project figures before general overhead, owner labor and income taxes. Never equate monthly business result to the sum of project cards. Business result includes all posted costs once. Forecasts, drafts, invoice balances and mileage do not enter cash totals.
- Preserve one server timer per account across projects, tabs, reload, reconnect and device changes. Expose active project and elapsed time with a direct return/stop action on relevant screens. Confirm Stop and switch atomically. Retry Stop against the same interval. Verify abandoned timer review, disabled users, overlapping time rejection, duration-only entries, DST gaps/folds and exact splitting at local midnight. An open interval only affects relevant hourly figures. Keep travel distance separate from time and from posted parking/tolls.

### Independent cent-level assertions

Use actual synthetic fixture writes and independent expected constants in tests, not the implementation under test as its own oracle. Test normalized cash arithmetic even if F1 keeps public metrics unavailable. Also prove incomplete evidence never shows these illustrative results as actual earnings.

| Scenario | Expected result |
|---|---|
| Two eligible $200 receipts, $12.99 domain, $48 hosting, $14.45 fee, eight hours | $75.44 direct, $324.56 contribution, 81.14%, $40.57/hour |
| Add $20 general overhead in the same month | $304.56 business result, project unchanged |
| Subsequent $50 refund with no new hours | $274.56 lifetime project, $34.32/hour, later month −$50 before other activity |
| January $200, February $200, all $75.44 direct costs in January | $124.56 then $200, $324.56 lifetime |
| Gross $400, fee $14.45, net $385.55 | One fee deduction only. Never $371.10 from double deduction. |
| $100 collected, $110 direct, two hours | −$10, −10%, −$5/hour. With zero collections suppress margin. With no hours suppress hourly. |
| $48 charged, $30 + $12 shares, $6 remainder, later $5 credit to first share | $43 business, $25 + $12 assigned and $6 unallocated. Reject excess credit. |
| 23:30 to 00:30 across month end | 1,800 seconds in each period. In a spring-forward zone 01:30 to 03:30 spans 3,600 elapsed seconds on the transition day. |

## W1 · Make the existing foreground HTTPS check informative

**Baseline.** Inspect Reachability and SiteGallery in frontend/src/Projects.tsx, the reachability action in backend/projects/api.py, backend/projects/checks_https.py and docs/SECURITY_RECOVERY.md. The gallery and detail share a query, two browser lanes and a 60-second cache. Today 2xx and 3xx share a success label. The application also has a separate manual verification flow. Preserve that distinction.

### Result vocabulary

| Observed result | Compact label | Detail or next action |
|---|---|---|
| 200–299 | Responding · HTTPS 200 | Show actual code. A response to HEAD does not certify page contents. |
| 301, 302, 303, 307, 308 | Redirect · 301 | Destination was not followed or verified. Keep other 3xx such as 304 distinct. |
| 401, 403 | Access restricted | Site answered. Do not request credentials. |
| 404, 410 | Page missing | Primary host answered, root path missing. |
| 405, 501 | Check unsupported | HEAD unsupported. Do not fall back to downloading a page. |
| 429 | Rate limited | Wait before retrying. No retry loop. |
| Other HTTP response | HTTP response · code, or Server error for remaining 5xx | Show exact code and never infer business lifecycle. |
| Confirmed certificate verification failure | Certificate check failed | Use only if distinguished by the underlying verifier. Never infer expiry. |
| Other TLS, timeout, DNS, blocked destination, connection or invalid response | TLS check failed, Timed out, or Check unavailable | Use a safe, short reason. Do not reveal internal addresses, exception text or DNS answers. |
| In flight, busy, ineligible or example domain | Checking…, Already checking, or Not checked | Suppress misleading failure badges. A busy check is not a failed website. |

1. Provide stable structured response fields for category, optional status, probe completion timestamp in UTC, cache state and retry availability. Preserve old manual verification consumers. Format actual observation time locally, with an accessible absolute time. A cache hit must not reset the timestamp. After the freshness window show an older reading as such. If a new attempt fails, distinguish that from a previous success. Never present a stale green badge as current.
2. Keep a single quiet status line on each visible card and clear details plus “Check again” on the website. Reuse the same scoped result across gallery and detail. Show when a retry is available. Manual refresh invalidates the browser query, requests a new bounded server check only when allowed, and updates both surfaces. A server cooldown of 15 seconds per authorized site/domain is a starting default. Ordinary opens can reuse the 60-second result. Keep the existing two-lane limit, single-flight behavior and server-side limits. Test separate workers if cache is process-local. No arbitrary cache-busting URL or unchecked force flag.
3. Check only eligible, confirmed Live primary domains on visible foreground surfaces. Do not initiate checks from Overview, customer lists, finance, search, saves, background tabs, focus churn or a scheduled job. Cancel queued work and ignore stale responses when the route, user, role, domain, version or lifecycle changes. Never reuse a result across unrelated sites. During a domain change reject stale inputs and reread eligibility before exposing a result. Preserve the existing no-probe treatment for example, restricted and unconfirmed records.
4. Keep existing authenticated, CSRF-protected server validation, saved-domain binding, public-address restrictions, direct bounded connection, TLS validation, HEAD-only request and no credentials, proxy or redirects. Do not accept arbitrary targets, change manual verification or store probe results in deployment history. No background uptime monitoring, certificate discovery or automated alerts. Use mocked transport and clock. Do not test against live sites.

**Required tests.** Include 204, 301, 304, 307, 401, 403, 404, 405, 410, 429, 500, 501, 503, generic TLS versus certificate verification, timeout, malformed response, temporary busy state, two tabs refreshing, cache hit at 59 seconds and recheck past expiry, change domain mid-flight, gallery-to-detail reuse and a restricted record. Prove a slow or failed check cannot block viewing, editing or reviewing a renewal.

## W2 · Close the gaps between screens

| Starting point | Shortest useful path | Preserve on return |
|---|---|---|
| Overview, notification or search | Open the exact site and focused decision, including later pages. Show a safe resolved state or restricted message for stale links. | Queue, filters, focus and scroll |
| Customer → Websites | Open details or register with customer preselected. Existing site reuse before creation. | Customer and tab, gallery search and page |
| Customer → Service | Show this customer's active and historical orders. Open the selected order without mixing provisional intake or other customers. | Customer, order filters and page |
| Website → Customer or Project | Customer heading is a real link. Show linked work and historical deployments. Redesign reuses the existing website. | Stable detail URL, expanded section and selected site |
| Website → Dates and coverage | Review deadline, save outcome, immediately offer eligible Record expense or Link existing. Keep the same action accessible on reopening history. | Exact service, decision or cycle and saved result |
| Reports → Upcoming | Open the right renewal or resume an existing draft. Explain forecast versus actual. | Month, queue and row |
| Expense or project → Related record | Open the authorized project, customer, website, term, receipt or expense by stable ID. | Prior filters and draft protection |

- Keep /websites canonical and preserve legacy project bookmarks, favorites, start page and old reminder links. Verify cold load, reload, direct entry, expired session, browser Back/Forward and PWA return. Give a useful fallback destination when no prior history exists. Keep durable non-sensitive view state in the route. Do not put private financial data, tokens or draft contents in URLs.
- Keep the first website screen to identity, customer, next decision, responsibility and reachability. Use Review renewal as the primary action when relevant. Do not conflate HTTPS status with renewal risk, lifecycle or deployment authorization. Show exceptions before normal details. Avoid extra cards, repeated warnings or another dashboard.
- When leaving an unsaved editor, include internal navigation, browser Back and touch gestures in the existing draft guard. Preserve input on recoverable failures. No cross-account draft restore. After posting, move focus to a readable saved state with the expense reference and an Open expense action, rather than leaving a dead text reference.
- Use existing selectors and responsive form styling. Clearly distinguish service orders from website services. Keep secondary actions discoverable via labelled controls. One full-width primary action on narrow screens where appropriate. Inline validation at the field, focus first invalid input. No hover-only information, color-only meaning, clipped amounts, inaccessible calendar controls or sticky actions obscuring the last row.

## Q1 · Privacy and access checks

Follow the existing policy and justification matrix across all server reads and writes. Administrators manage expense data, allocations, provider-wide changes, reports, receipts and exports. Preserve Power User operational work within authorized scope and own labor/mileage. Preserve stricter existing rules for shared decisions, holds, Do Not Engage, vault grants and role changes. Operational permission never implies visibility of prices or private evidence. No new grant by association.

- Test Administrator, Power User and signed-out access with paired synthetic customers. Exercise direct detail routes, changed record references, searches, counts, suggestion labels, CSV, review links, activity, notifications, account disablement, sign-out followed by another login, downgrade in another tab and back navigation. Hidden fields must remain unchanged on permitted operational edits. Check actual API payloads, not just rendered text.
- Keep receipts outside ordinary Files discovery. Verify authorization for each revision before streaming. Cover identical bytes in an ordinary file, private upload retry, stale preview, thumbnail, copy, move, link, recycle, restore, handover and bulk export. No disclosure through error text, logs, cached queries, service worker, push preview or financial source IDs. Preserve upload validation, no-store handling, backup inventory and orphan accounting.
- Ensure migrations preserve protected references, append-only history, original labels where required, actor, reason, amount, old and new effective dates, source and revision. Maintain optimistic concurrency and transactional mutation. Use immutable audit events and existing permissions for diagnostics.

## Q2 · Test the complete journey

Use isolated fixtures only. Take before/after screenshots at matching sizes. Inspect them visually, record what changed and fix issues. Include both themes, desktop Chromium, WebKit at 430 px and a smaller phone, widths 320/390/430/440, tablet, landscape and 200% zoom. Check safe areas, long names/domains, accented names, large and negative USD values, keyboard, touch targets near 44 px, focus return, loading, empty, denied, stale, offline and retry states. Label emulation accurately. No real customer data in screenshots or commits.

1. **Morning review.** From Overview open the January 8 decision, identify payer, operator and January 31 promise, defer follow-up, return to the same queue, resume and confirm renewal. Find the same website through Customer and a legacy link. Check the response badge and timestamp. Preserve the WordPress and static/custom boundaries.
2. **One cost.** Start with a saved renewal and a recurring review. Enter a new actual amount, inspect the proposed destination, split it, attach a private receipt and post once. Reopen from website and Reports, retry on another device, correct it and reconcile history. Check no duplicate cost or notification.
3. **Owner's numbers.** Enter time, inspect project shares versus overhead and unallocated cost, drill into a later-page contributor, review undated payments and download a matching CSV. Change data in a second tab before export and verify the stale preview path. Validate complete and incomplete evidence separately.
4. **Role transition.** Sign out and use a Power User in the same browser. Confirm normal customer orders, permitted website work and own labor are usable without receipt, price or earnings leakage. Test sign-out during a request.
5. **Scale and recovery.** Exercise multiple pages, tied deadlines, 501+ decisions, shared plans and an interrupted worker. Record baseline and final SQL query counts, request counts and representative timings. Ensure bounded page payloads, no provider calls from reports, no query per row, no requests for hidden cards and no receipt body loads for summaries. Investigate regressions. Do not introduce a cache that bypasses authorization.

## Q3 · Upgrade and release gates

- Use repository-supported commands and locked dependencies. Inspect scripts before execution. Run targeted tests at each step, then a complete applicable backend regression, migration consistency and runtime grant checks, installer and release tests, frontend type/build checks and browser regressions. Include provider eligibility, reporting, customers, website registration/merge, projects, notifications, workflows, service orders, files, roles and finance. Review scripts/test-finance-upgrade.sh, scripts/test_release.py and scripts/browser.sh for supported entry points. Record exact commands, revision, result counts, skips, flaky reruns and failures.
- Test clean installation and populated upgrade from 1.2.2. Exercise the supported older upgrade path carrying 1.1 pending decisions and 1.2 drafts, receipts and timer history. Repeat the installer and simulate interrupted additive migration on disposable data. Compare IDs, term dates, original decisions, costs per period, receipts, revisions, accepted provider floors, audit integrity and notification counts. Never reset records. For rollback document schema compatibility, worker pause/resume and forward repair. No destructive downgrade or routine backup rehearsal.
- Review the integrated diff against these IDs. Look for silent-data changes, missing or duplicated payments/reminders, leaked private data, fabricated metrics, broken old routes or inaccessible forms. These block finalization. Reproduce and fix within scope. Preserve other work if blocked. Do not treat untested behavior as passed or invent a new owner approval requirement.
- Update product help, technical contracts, migration/recovery guidance, changelog, in-app changes, version and release artifacts under repository rules. Keep operator instructions short and precise. Never commit machine-specific authorization, secrets, real evidence or raw local configuration.
- Push verified increments to the development branch and verify remote inclusion. Integrate finalized work into current main under AGENTS.md after reviewing and testing combined history. Honor branch protection. No force push or unrelated changes. Verify the remote commit and matching release artifact. If installation is authorized in the session, install that exact release using the supported path, verify running build, migrations, services, scheduler, application health and relevant read-only routes with bounded checks. Do not activate production or live integrations. Keep synthetic fixtures out of the installed application.

## Q4 · Closeout

Return one concise table for F1–F4, R1, W1–W2 and Q1–Q3 with observed baseline, implemented change, named tests, status and remaining gaps. Include source/main SHAs, package and installed identity when verified. Link the exact evidence matrix and test record. Distinguish published, installed, simulated, physical-device tested and owner accepted. State which numbers can actually be displayed today and which require provider evidence. Include a five-minute owner walkthrough with the four journeys above and expected results on isolated demo data. If blocked, preserve the branch and name the smallest missing decision or contract. Stop after this refinement release.
