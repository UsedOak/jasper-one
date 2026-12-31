# Jasper One 1.5 · Customer Intelligence

Owner-approved implementation brief · 30 December 2026 · reviewed against main 0c15ba8, 1.4.0 with CI corrections. Read all sections before implementation. This is one authorized program. Deliver 1.5.0 and the previously proposed 1.5.1 follow-through in sequence, with independent verification and no pause for another design decision. If main has advanced, reconcile the version and contracts first. Preserve unrelated work.

## 1. The phone call test

Beautiful & Functional is the highest design priority. Open a customer while they are calling. Within five seconds identify who they are, who handles the question, what we owe each other, the next important step and whether their website has maintenance. Within one more interaction reach the record that supports each answer. A person doing detailed research can stay in that customer's context through years of history. A new prospect with one contact still gets a purposeful, attractive page.

Keep the approved 1.4 identity, typography, colorful dimensional tiles, illustrations, material navigation, springs, selected indicators, theme and personal accent choices. Reuse the actual shared components. Keep Expressive as the default and honor Gentle, Reduced and live OS overrides. Preserve 1.4 across unrelated screens. Do not introduce a new design system, CRM scoring, AI inference, global calendar, customer portal, new accounting engine, automatic outbound actions or contract automation.

Read AGENTS.md, current docs/DEVELOPMENT.md, DESIGN_SYSTEM, CI-AUDIT, ROADMAP, ARCHITECTURE, affected module docs including CUSTOMERS, FILES and FINANCE, and 1.4 verification notes. Trace actual models, serializers, services, policies, search providers, merge paths, frontend views and test harness. Start from verified current origin/main on a dedicated implementation branch. Keep this planning branch separate. Record an implementation map, owner decisions, fixture plan and resumable checkpoints in docs/PROGRESS-1.5.md. Preserve reviewed increments on GitHub under repository policy.

### Delivery order

1. **1.5.0** — baseline and data contracts, contact responsibilities, location-aware files, maintenance foundation, customer summary and financial evidence, commitments, environment and logistics, responsive verification. Include all source drill-downs and the existing activity and notes capabilities. Do not defer the new contact and file requirements.
2. **1.5.1** — unified timeline, pinned knowledge including linked responsibilities and locations, curated contextual commands, final integrated review. Design the links and data shape together in 1.5.0 so this is additive. Reuse both slices' regression fixtures. If an increment cannot qualify, preserve its work, continue independent safe work and report the precise gap. Never publish a partial feature as complete.

## 2. Customer profile composition

Today frontend/src/Customers.tsx RecordView places three counts above Customer details, follow-ups, sync and three activities. It already routes Summary, Contacts, Locations, Opportunities, Projects, Service, Equipment, Websites, Files, Agreements, Correspondence and Activity via the tab query. Retain every existing path, deep link, hash, restriction, edit, merge, history, sync, share, notes and return journey. Make Overview the rich customer workspace. Preserve the compact primary choices, keep a discoverable labeled way to reach every section. Use customer-scoped sections for Financials and Commitments with stable addressable state. Do not add a wall of tabs.

**Level one, glance.** A compact, teal-accented identity header with real portrait or initials, name, relationship badge, customer number, customer since and duration, last meaningful interaction, primary contact and preferred method when known. Put the maintenance shield immediately adjacent to the name or immediately below on phone. Keep Do Not Engage, archive and authorization warnings conspicuous. Offer valid Call, Email, Directions and a short More menu. Resolve multiple contacts or locations explicitly. Never guess a recipient. Keep Edit, Merge and sync discoverable away from routine taps.

Below it, surface the highest-priority actionable issue, next commitment with owner and date, active work and two financial anchors for authorized users. Aim for a useful first viewport at 390×844, without shrinking controls or hiding urgent text. Example for an isolated synthetic customer:

> Oak Street Studio · Active customer  
> Maintenance Contract: 2 of 3 websites covered · Next expiration 06/30/2027  
> Due today · Send homepage draft · Jasper IT Solutions  
> Waiting on customer · Photos from Morgan · Due Friday  
> Invoiced $8,450 · Applied $7,950 · Outstanding $500

Use the example only where sources support those labels. Never seed an installed system. Tap an amount to inspect the underlying evidence, a responsibility to find a person, a deadline to open the actual task, and a coverage badge to see the specific sites.

**Level two, scan.** Desktop uses a broad work column and a narrower contact/logistics column within the existing centered shell. Group attention, active work, commitments, websites and equipment, recent communication and history. Put people, pinned knowledge, locations and business facts where they can be found quickly. Show 2–3 priority items per section with accurate totals and View all. Avoid repeating the same event in three panels. On phone, stack by urgency and use short expansions, sheets and labeled controls. Reserve clearance for the floating dock, keyboard and safe areas. Keep source actions reachable by touch, keyboard and assistive tech. Preserve scroll, filters, focused item and unsaved edits on drill-down and Back.

**Level three, investigate.** Provide scoped, paged records and source detail for every summary, including archived and completed work, financial evidence, agreements, files, communication and permitted history. Prefer opening the existing detail page with a reliable return path. Never silently drop the customer filter or send the user to an unfiltered directory. A global module opened from a customer must retain clear customer context. Test mixed, empty, single-record and very long lists.

Adapt to actual linked data. Website customers see their sites, terms and previews. Infrastructure customers see equipment by location, warranties and service. Prospects see opportunities, correspondence and next contact. Former customers retain history and unresolved obligations. Mixed customers get both without an endless row of empty metrics. Never infer or change relationship status. Keep all permitted tools accessible when empty. A failed request, incomplete data, restricted data and a verified empty list are different states. Show local retry for a failed panel. Keep the rest of the profile usable.

## 3. Who handles what

### Contact editor

In backend/customers/models.py a Person can be shared. Contact is the unique customer/person relation and currently holds role text and billing. Put responsibilities on that relationship. One person can cover multiple duties, several people can share a duty, and one outside IT consultant can work with multiple customer companies. Never change another company's assignments by editing this one.

Replace the ordinary free-text Role entry in Customers.tsx EditDialog with a labeled **Responsibilities** dropdown. Use a compact accessible multi-select with grouped options and checkmarks or a native select plus Add another role and removable chips. Start new contacts at “Select responsibilities” with no selection, never Other. A phone sheet must expose the same choices and a clear Done. Use stable keys, localized display labels and a single validated catalog. Suggested presentation order:

|Group|Stored key|Label|
|---|---|---|
|Business|primary|Primary point of contact|
|Business|owner|Owner / decision maker|
|Business|office|Office manager / administration|
|Business|billing|Billing / accounts payable|
|Business|agreements|Agreements / authorized signer|
|Business|purchasing|Purchasing / quote approval|
|Project|coordinator|Project coordinator|
|Project|approval|Design / final approval|
|Project|media|Photos, video & brand assets|
|Project|content|Website content / copy|
|Project|marketing|Marketing / social media|
|Technical and site|it|IT support / technology contact|
|Technical and site|web|Website / domain / hosting administrator|
|Technical and site|access|Location manager / site access|
|Other|other|Other|

Keep optional affiliation separate from duties. Offer Internal, External provider and Unspecified. For an outside contact allow the provider company name and optional association with one or more active locations of this customer. Keep a simple default form. Do not require a vendor to be another CRM customer or app user. Link duties to locations only when explicitly assigned. Unscoped means company-wide. Preserve existing contact details, notes, shared-person warnings and communication options.

**Other is strictly conditional.** No free-text control, hidden required input, validation, tab stop or accessibility announcement until Other is selected. Then reveal “Describe other responsibility”, require nonblank trimmed text with a 100-character limit, preserve on failed save and focus the field when sensible. Allow Other alongside standard duties. On deselection clear it from draft and payload. Reject mismatched text, unknown keys and invalid cross-customer links on the server. Prevent duplicates. A contact with no duties is valid and shows Roles not assigned only when useful. No unrelated role suggestions from notes.

**Compatibility.** Inventory every existing reader and writer including directory/search, reporting, customer merge, exports, imports if present and tests. Billing must have one authoritative meaning. Use the existing billing flag as the backing value for the billing choice, or provide a tested bidirectional compatibility adapter. Do not leave independently editable conflicting values. Preserve old-client partial updates. Preserve original legacy role text exactly, including meaningful job titles. Map only reviewed exact synonyms deterministically. Retain ambiguous legacy text as labeled read-only previous information pending explicit classification, without selecting Other automatically or showing an editable free-text box. Never infer signing authority from an old title. No silent data loss on unrelated edit or merge. Test a second run of any conversion, archived contacts, legacy billing-only and shared records.

**Presentation.** On Overview show a compact “Who handles what” panel with role, person, external company where applicable and appropriate call/email actions. Prioritize primary, agreements, billing, media and IT as relevant. Show actual names for a role, a count and expansion when shared. On Contacts show searchable responsibility chips, internal/external and location filters and all assignments. Support reverse lookup from a role to the relevant people. If multiple or missing, offer Choose or Assign without silently nominating someone. Resolve pinned references to the current relationship and label archived/unavailable people. Never duplicate phone/email strings into notes. These are routing hints only. No system permissions, automatic recipients, legal authorization, provider writes or signature evidence follow from a contact label.

## 4. Customer files and additional location tags

Existing backend/files/models.py Link is unique per node/customer. Customer Files is a flat linked collection. A folder path, label string or matching address cannot establish ownership. Keep Link as the canonical customer association. Add protected, unique location associations beneath that link, for example LinkLocation(link, location) with immutable identity, version or owning-link concurrency protection and audited changes. A single node can have independent customer links. Tags under one cannot show under another. Never duplicate the document, blob, revision or customer link to attach another location.

- **Company-wide** is the default for a linked document with no location tags. Existing documents retain this behavior. Choosing one or more locations adds specificity. Tagged files stay in the customer's All files view and also appear at each tagged site. Company-wide only filters to zero tags. The location view should show its tagged documents and a separately labeled option to include company-wide files. Never count a shared file twice in a customer total. Distinguish attaching a location from adding a free-form tag.
- Support customer Files upload, central Files upload with Link to customer, linking an existing document, editing tags later, and Upload from a location with customer and site preselected visibly. Keep central unlinked uploads valid. Choose the customer by name first, then offer a searchable optional location picker with name and short address. A company with no locations should have a clean upload path. Show chips and clear or revalidate dependent selections when customer changes. Support batch defaults and per-file review. Don't auto-link from a directory name. Preserve existing drag/drop, file picker, mobile photo, progress, duplicate and revision flows.
- Show location chips and filters on file cards, list, detail, customer Files and location detail. Show a linked-file count and direct Files action on a location card. Revisions inherit node-level associations. Keep historical revision links, portraits, audit, archive, recycling and protected material rules intact. Removing the last location tag returns the file to company-wide, with that consequence explicit before save. Removing a customer link is a separate protected operation.
- Validate every tag against the actual link's customer and current active location inside the same transaction. Recheck permissions, restrictions, version, archived records and parent changes at write time. Invalid combinations leave no partial metadata. For an upload, commit the intended association atomically with the durable file metadata, account for storage failure, and never report a fully tagged success when association failed. Preserve retry nonce semantics and distinguish changed submission intent. Prevent double links on retry. Test stale edits, mid-upload changes, multi-file partial failure and duplicate names.
- Archived locations retain historical association and an Archived label. No automatic broadening to company-wide. Block new tags to archived sites. Renames follow stable identity. For customer merges reconcile both sides, consolidate duplicates, preserve historical IDs and prevent accidental reassignment to another site. Surface ambiguous scope changes in preview and require resolution. No access expansion from a tag through previews, search, download, export, archive, handover or ZIP. Preserve all existing content authorization and independent protected-document rules.

## 5. Maintenance contract indicator, shared down to the website

Reserve the spot now. Build a minimal, real coverage foundation with a single server resolver used by customer header, Websites tab, global gallery, individual site detail and any compact website cards. Inspect backend/projects/models.py Website, ProviderService, Coverage, TermRevision and existing contract links. Domain, hosting and included-through service terms are independent. Never derive maintenance from an invoice, live website, HTTPS status, hosting, warranty or project completion. Do not repurpose a provider coverage row unless its semantics truly match.

Use an explicit, versioned per-website designation, supporting unverified, confirmed no and covered through an inclusive business-local date. Preserve prior terms and corrections. Support an optional source reference and grouping for the same agreement covering several sites. Ensure each site remains scoped to the correct customer. Store facts once. Derive the current status as of the business date. No editable roll-up flag on Customer. Give the Administrator a small audited manual set/correct control in website details so the placeholder can be populated accurately. Require an end date for covered, no bogus sentinel dates. Retain actor, reason, source and time. Keep full contract creation, renewal automation, billing, DocuSeal synchronization and service entitlements out of this release. Manual coverage is labeled as recorded, never provider-verified by implication.

|Situation|Customer header and/or website card|
|---|---|
|One covered site|Maintenance Contract: Good through MM/DD/YYYY|
|Expiring within 30 days, through today inclusive|Same date plus Expiring soon, amber clock|
|Confirmed no|Maintenance Contract: No|
|Past end date|Maintenance Contract: Expired MM/DD/YYYY|
|No designation or incomplete evidence|Maintenance Contract: Unverified|
|No eligible websites|Maintenance Contract: No websites|
|Multiple current websites|Maintenance Contract: 2 of 3 websites covered · Next expiration MM/DD/YYYY|

Use correct spelling. Display a shield with text, not color alone. For multiple sites count distinct eligible, nonarchived managed websites. Show the earliest active expiration, identify unverified or expired exceptions, handle zero covered without implying all were explicitly declined, and never show No for missing evidence. A failed lookup shows Unavailable with retry. Tapping opens the precise site list with names, coverage, dates and permitted source links. From a site card open that website. Reflect edits on every surface after successful save and refresh across local midnight or resume. No new scheduler or real reminders. Test just-before, on and after end date, leap year, mixed coverage, shared agreement, change of ownership, merge and archive. Historical coverage must never silently transfer an obligation.

## 6. What we are doing, what we have done and ongoing responsibilities

Implement a bounded server-side customer projection and scoped drill-down queries over authoritative module data. Reuse existing services, action center, deadlines, provider evidence and access checks. Do not fetch each site's or project's entire workspace, issue one request per card or compute lifetime totals from the visible page. Return stable source IDs, type, route, display title, state, relevant date, provenance, completeness, freshness and allowed actions. Deduplicate by canonical business event or commitment. Respect manual overrides, superseded versions, paused, waiting, canceled, restricted and held states. Never create tasks or change customer status merely by opening a profile.

- **Needs attention.** Prioritize urgent operational restrictions and overdue items, then due today, then genuinely upcoming items. Show reason, due date or age, severity, responsible party and next available action. Include verified past-due balances, signatures, open service issues, project blockers, opportunity follow-ups, renewals, warranties, communication awaiting action and recorded maintenance expiries. Reuse actual priority and timing rules. An unread email alone does not mean a reply is owed. “No outstanding items” requires complete successful sources. Identify missing sources separately.
- **Commitments.** Create two intelligible groups, “We owe them” and “Waiting on customer”. Include deliverables, service appointments, scheduled maintenance, renewals, warranty work, revisions, deposits, approvals, signatures, content and payments only where linked evidence supports an obligation. Show what, who, by when, latest state and why it is listed. Preserve third-party, unassigned and uncertain responsibility separately. Distinguish an assigned task from a named contact who could help. Drill into source and its history. Completion follows the source. No shadow workflow, auto-completion or automatic outreach.
- **In progress.** Show project cover, lifecycle, health, next milestone, confirmed checklist ring and workflow progress separately. Surface pending authorization, customer decisions, active orders, appointments and open estimates. No fake percent from unrelated statuses. Keep restricted actions inaccessible.
- **Completed work.** Present a browsable history of projects, deployments, installations, repairs, visits, agreements, fulfilled commitments, maintenance, recommendations and outcomes. Group by time and type. Keep canceled and archived distinct. Keep a completed website project separate from ongoing hosting and support.
- **Environment.** Website previews in the existing browser-frame style with platform, domain, hosting, maintenance and last HTTPS observation independently labeled. Equipment galleries with authorized photos, model, installation location, coverage and related service. Group equipment by location with an Unassigned group. Keep infrastructure documents and authorized navigation to related items. Never expose credentials, private configuration or unauthorized thumbnails.
- **Logistics.** Preserve legal/trading names, contacts, acquisition, referrals in both directions where known, business hours, communication and appointment preferences, tags and existing notes. Use existing fields or small optional structured additions where missing. Separate site-specific details such as arrival instructions, parking, hours, local contacts and access procedure from company-wide facts. A location card shows service/billing designation, address, Directions, associated contacts, equipment, open service, prior visits, relevant notes and tagged files. Use actual associations. Let an external map open only by explicit action. Sensitive codes and passwords belong in Vault.
- **Relationship indicators.** Display first known relationship date with honest label (Customer record created when only that is known), duration, last meaningful interaction with source, service frequency within an explicit period, completed versus active work and supported referral counts. Exclude sync, profile views, routine system activity and metadata edits from last contact. Do not infer customer satisfaction, churn, balance or engagement from missing data.

## 7. Financial intelligence and revenue

Inspect docs/modules/FINANCE.md, canonical Inkvoice reads, project allocations, expense and reporting services before defining any amount. Map each metric to its actual source fields, status, sign, customer attribution, currency, period, freshness and exclusion rules. Reuse authoritative arithmetic. Keep customer financial intelligence under Administration and preserve the exact narrower policies for source screens. A Power User must not receive a forbidden value, count, tooltip, chart point, route, alert, history payload or cached response by inference. Enforce before serialization and aggregation. Check sign-out and role changes.

**The question is how much business this customer has generated, what they have paid, and what they owe.** Show a small financial snapshot leading into a full financial workspace. Make the basis explicit beside every number. Use the customer's available verified history since the applicable eligibility floor, and show that floor. Don't imply lifetime completeness for a partial history. No preactivation backfill or live provider writes.

|Requested answer|Display and evidence rules|
|---|---|
|Total business generated|Show total eligible invoiced USD for this customer, with basis and adjustments. Distinguish gross invoiced, credits and net invoiced when facts allow. Don't relabel billed value as received cash or recognized revenue.|
|What they paid|Separate verified invoice payment applications from actual cash receipts. Show applied amount explicitly even if cash dates are unavailable, when trustworthy and complete for the stated scope. Show verified collections and refunds separately where supported.|
|What they owe|Use authoritative current open balances and due dates. Past due is a subset of outstanding. Handle partial payments, voids, overpayments, credits, stale reads and disputed or ambiguous links. Include a drill-down to contributing invoices.|
|Pipeline|Show open estimate and opportunity value, accepted and pending quotes, with separate counts and stage. Never add to invoiced or paid amounts.|
|Revenue over time|Provide lifetime and year/month views only on accurate bases. Date invoice charts by eligible invoice dates and label accordingly. Actual collections by period require dated cash evidence. Show project and service-category breakdown only where attribution is verified.|
|Costs and profitability|Sum only approved attributable posted allocations. Keep direct expenses, labor, mileage and shared allocations on the established report basis. Use existing supported contribution metrics with clear limitations. Never subtract costs from an unrelated period or label incomplete margins as profit.|
|Payment behavior|Average time to full payment requires trustworthy start and payment dates with a documented denominator, split and reversal policy. Otherwise explain which evidence is unavailable.|
|Recurring obligations|Distinguish committed, scheduled, projected and paid amounts. No new recurring billing or posting.|

The current documented Inkvoice contract has explicit limits on cash dates, reversals and completeness. Never use observation, sync, creation or local assignment time as a settlement date. Do not invent receipt keys, infer cash from invoice status, or count customer+project+website views of one transaction multiple times. Deduplicate at source identity, use integral cents/Decimal, preserve signed credits and caps, and exclude or flag unresolved customer associations and stale allocations after merges. Attribute customer totals directly to customer evidence. A shared cost only contributes its allocated share. No gross-to-net guesses.

Provide clear data states including verified zero, unavailable, incomplete, stale and disputed. If incomplete, display a clearly scoped known subtotal only when mathematically defensible with exclusions. For unsupported revenue show a concise reason and the closest supported metric with its real label. Do not silently drop an approved metric or fill charts with estimates. Record any remaining provider evidence gaps for the owner. No expansion into external accounting integration.

Use the 1.4 chart approach, stable currency text and a compact trend with keyboard/touch inspection, equivalent tabular values and summary. Allow source invoice, payment, credit, quote, cost and agreement navigation where authorized. Include deterministic reconciliation tests, including 845000 invoiced cents, 795000 applied and 50000 open with 25000 past due in a simple fully supported fixture. Also prove mismatched adjustments, undated observations, shared and duplicate links, stale evidence, refunds, missing periods, disabled provider, pagination and cross-customer cases never create fictitious totals.

## 8. Follow-through in 1.5.1

### Unified customer timeline

Extend the existing activity view. Merge scoped customer events, correspondence metadata, quotes, agreements, verified financial events, project steps, visits, orders, installations, maintenance, renewals, notes and workflow actions. Use module glyphs, local date grouping, concise descriptions and expandable source detail. Filter by type, date, linked project, website, person or location when real links exist. Make filter state returnable. Distinguish occurred, recorded and observed dates. Never manufacture a historical event from a current snapshot. Label observations and unavailable history honestly.

Use a deterministic cursor with time plus stable type/identity tie-breaker. Apply authorization before paging, sorting, counts and deduplication. One underlying event seen in several modules appears once with related links. Avoid dropping two distinct events that happen to share a label. Preserve source history and audit. Never import raw mail, protected receipts or secrets into a universal activity cache. Check identical timestamps, later arrivals, missing sources, revoked access, archived records and large histories. Reuse this data for the recent preview with a route to the full filtered timeline.

### Pinned customer knowledge

Reuse existing customer notes and record extras where semantics fit. Preserve old notes verbatim. Support an explicit pin/unpin operation, category, plain-text content and optional validated contact responsibility, person, site or location relationship. Categories should cover communication preference, approval procedure, on-site logistics, technical context and general reference. Show up to two concise pinned items and a View all count. Document author, editing time and revision history. Make pinning distinct from an ordinary note. Use optimistic version checks, policy and audit. Do not auto-pin, duplicate sensitive data or convert notes into obligations.

Example: “Ask the media contact for original images. The design approver signs off before publication.” Link the media and approval roles to their current customer assignments. Show multiple candidates if appropriate, and flag unassigned roles. Distinguish a role reference that should follow reassignment from an explicit person reference that should stay with that person. No silent substitutions after merge, archive or reassignment. Do not automatically email anyone. Knowledge is guidance and does not supersede a contract or grant authority.

### Command center restraint

Review frontend/src/Overview.tsx Command, Actions and the shared shortcuts, full Search, current routing and the quick note sheet. Cap the global empty-query quick actions at seven, with existing colored tiles:

1. New customer
2. New opportunity
3. New project
4. New service request
5. Upload file
6. Scan QR code
7. Quick note

Preserve searchable Forms and Add equipment in the appropriate contexts and normal module navigation. Do not silently remove unrelated Overview favorites or change the dashboard's shortcut choices just because the components share a list. Use a shared catalog with explicit surface selection. Avoid a second command directory. Keep real record search, keyboard navigation, IME, Escape, focus return, saved filters and deep links intact.

From a customer, preselect that customer visibly for applicable actions. From a location, offer the relevant site tag for files. From a website, preserve the resolved customer and website where supported. Reuse the actual validated service creation and note flows. When a target is required and none is selected, show the existing name-first picker before entry. Confirm association on the form, allow safe changes, clear dependent choices and never silently save on invocation. Do not leak previous context across pages, tabs, logout or permission changes. Restrictions still apply. Avoid dead buttons, redundant variants and automatically executing an external action.

## 9. Shared engineering contract

- Preserve the modular architecture, stable UUIDs, human references, existing business, personal, administration and Vault policies. Use the existing audited service layer, database constraints, transaction locks, optimistic versions, stale rejection and rollback behavior. Validate object ownership server-side on all reads, changes, previews, filters, attachments and merges. Treat route IDs as untrusted. Use no automatic external actions, credential changes, unrelated service changes or production activation.
- Plan additive migrations and compatibility for old API payloads, cached frontends and mixed-version upgrades. Preserve contact and link identities, existing role text, billing, provider eligibility floors, source snapshots, archived locations, all file revisions and prior financial allocations. Test populated upgrade from the actual 1.4 baseline and clean installation. State when a previous build can safely read the new schema. Never reverse a populated migration destructively. Include a version-matched recovery procedure.
- Exercise customer merge preview and commit with overlapping shared people, divergent role sets, links to the same file in different locations, pinned references, website designations and provider claims. Retain retired identifiers, actor, evidence and prior customer provenance. Block unsafe ambiguity. Do not merge responsibilities, company-wide visibility, contracts or financial evidence by matching names. Revalidate after locking and invalidate all affected summaries.
- Keep public branding separate from customer portraits. No remote artwork, external analytics, new app framework or sensitive API/service-worker cache. Scope queries by customer, permissions and filters. Cancel or ignore stale responses on navigation. Render the identity shell first, progressively resolve bounded panels with stable skeletons and independent retry. Keep long activity, galleries, full documents and financial series demand-loaded. Test query counts at 1 and 100 related records, avoid linear request growth and ensure summaries cover the full eligible set.
- Motion should reinforce continuity. Use existing cover transitions, colorful glyphs, responsive presses, meaningful rings, pinned state and disclosure motion. Do not animate currency, invent operational success or replay milestones on refetch. All actions work with motion off and no hover. Preserve readable status text, touch target sizes, keyboard focus, high contrast, 200% text, system appearance and static print. Apply Apple-inspired hierarchy and adaptive layout through the existing design system.
- Keep the build understandable. Split the large customer page into focused sections with one shared customer context. Document metric definitions, selected-record rules, coverage states, role keys and permissions. Keep all business decisions and totals server-authoritative. Avoid generic abstractions that add no value outside this scope.

## 10. Prove the experience

Use synthetic records only in isolated PostgreSQL and browser runs. No fixtures in the installed application. Capture the baseline before changing it. Keep private diagnostic traces and unredacted logs out of GitHub. Build the mixed-customer case end to end early and inspect the actual rendered screens before repeating patterns.

|Scenario|Minimum proof|
|---|---|
|New prospect|No empty wall, no fake zero revenue, no assumed contract, no default Other input. Customer tools available.|
|Owner does everything|One person holds primary, agreements, media and billing. Remove billing and retain all other duties. Verify compatibility on reload.|
|Outside IT|Same person serves two companies in different roles. Editing one relationship leaves the other unchanged. Test location filtering and archived liaison.|
|Other role|Select, type, deselect and save. Confirm no hidden submission. Reject blank or invalid input. Reopen a genuine custom duty. Preserve legacy labels and shared billing.|
|Two locations|Company handbook, a single-site photo and a floor plan for two sites. Exactly three unique customer files. Correct site filters, revision inheritance, retry, remove, archive and merge behavior. Reject a foreign site ID with no partial link.|
|Three websites|Two covered with different dates, one explicitly uncovered. Verify exact header and site detail, earliest date and real-time update. Test mixed unknown, expiry today, historical term and archived site.|
|Mixed commitments|One urgent duplicate represented once, pending media from the customer, work awaiting authorization and open support. No accidental completion or outreach.|
|Financial evidence|Reconcile summary, breakdown and source. Verify incomplete cash history, two links to one invoice, stale reads, partial payment and authorization changes.|
|Restricted, archived or merged|Persistent warning, no prohibited action or network exposure, no stale prior-customer content on rapid switches.|
|Long history and empty provider|Chronological pagination without gaps or duplicates. Partial sources identified. Filtering survives Back.|
|Pinned knowledge and commands|Role reassignment and person archive behave differently. Verify seven or fewer permitted shortcuts, valid preselection, cancel, retry and no leaked context.|
|Busy phone and desktop|First viewport shows identity, applicable contract state, next priority and useful financial anchors where permitted. Record a full path from call to contact to location file and back.|

Run functional, permission, query-count, migration, browser and release checks for both increments. Use the established isolated scripts, installed lockfiles and repo commands after verifying their current names. Include the exact GitHub Actions full-sequence run, CAPTURE=1 with the default browser script, corresponding opt-in fixture runs and independent WebKit coverage. Compare against docs/CI-AUDIT.md. A focused rerun cannot replace a clean full run. No arbitrary sleeps, relaxed assertions, removed effects, skipped failures or suppressed warnings to obtain green status.

Test 320px, 390px, 430px, phone landscape, iPad split and full width, 960/961 boundary, 1440px and ultrawide. Check light and dark, custom accent, keyboard, touch, large type, reduced motion and high contrast. Compare before/after open, first useful data, filtering, switching customers and returning on a populated dataset. Capture real build stills and short clips of the mixed profile on phone and desktop, the role dropdown and Other behavior, location file selection, coverage roll-up, financial evidence and contextual command. Inspect frames for clipped badges, distracting movement and stale state. Keep physical iPhone and VoiceOver checks separate from emulation.

Update the customer, files, finance and website docs, user guide, design decisions, development log, changelog, in-app notes and release/recovery instructions. Follow AGENTS.md for publication and approved VM installation. Verify successful remote CI on the exact candidate, then main and applicable release tag. Preserve matching artifacts and check installed version, migrations, service health, worker assets, ledger and existing data independently if authorized. Never call a release complete while applicable checks fail. Do not use real customer data to prove a feature.

Closeout should lead with real visual evidence, a short owner walkthrough, what changed in each increment, exact SHAs and links, test results and skips, deployed state and specific unavailable metrics or unresolved source gaps. Distinguish implementation, verification, deployment and owner acceptance. No new scope without a separate owner decision.
