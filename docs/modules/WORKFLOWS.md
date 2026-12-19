# Workflows and scheduling · Stage 5

Actions create actions. Events create actions and events. The calendar supports the workflow. It does not drive the workflow.

## Operator guide

Open Workflows under business configuration. New workflow starts with a disabled, editable website example. Select a project category and, optionally, the infrastructure deployment type. Choose an event, a matching condition and one or more outcomes. Add independent rows for parallel work. For a sequence, select earlier rows that must be completed. Choose the prerequisite to anchor a relative deadline when several apply. A skipped or cancelled requirement stays unsatisfied. Add explicit branch conditions on subsequent rows where the whole branch should skip.

Run simulation with synthetic domain, hosting and platform facts. It previews the selected definition's direct outcomes, without writing events, following chains or executing transactions. Check the summary and give a reason to save. Editing produces a new immutable revision. Disable by saving an unchecked revision. Already scheduled work retains its commitments.

The editable kickoff example assumes the verified 50% deposit event, asks for high priority domain and hosting purchases only where needed, and independently assigns a first preview 72 hours after receipt. No purchases are made. Authoritative receipt is unavailable in this release. For testing, explicitly use Deposit attested in a separate definition and record an attributed manual event. Attestation never satisfies a verified completion requirement. For a follow-up, use Action completed and specify the action name, or add an internal Preview ready outcome dependent on that action.

Project summary separates operator work, dependencies, external waits, closed outcomes and activity. Add a one-off action or record an event with its occurrence time. Manage one action at a time. A reason is required. Editing an upstream deadline changes no downstream dates. A completion-based deadline starts at actual completion. A project revision review previews additions, cancellations and new deadlines before explicit confirmation. Completed rows remain historical. Closed or restricted projects cannot start new actions.

## Developer contract

- Register module categories, event names, conditions, authority and outcome types in backend/workflows/rules.py. Connect an authorized record resolver and typed projection at the existing ledger boundary. Projects are the first operational subject. Keep future providers in SOURCES dormant until authentication, activation cutoff and ownership checks exist. Never accept a user-declared verified source.
- The Action type schedules an operator, customer or external obligation. Event schedules only an allowlisted internal signal. Only manual criteria can be manually completed. The verified adapter must validate upstream evidence, customer, scope, amount and matching project before calling ingest_verified. Map Inkvoice qualifying deposit receipts to Deposit verified and DocuSeal execution to Agreement executed. Do not send raw evidence, mail, tokens or credentials. No live adapters, deliveries or external effects are included.
- Store UTC. Display America/New_York business time. Hours are elapsed. Calendar days and weeks retain local wall time across daylight saving changes. Business days skip weekends and the revision's explicit holiday dates. Fixed deadlines accept ISO timestamps. Missing deadlines stay unset. An activation anchor is unresolved until prerequisites complete. Event anchors preserve the originating occurrence even if processed late. Urgency is derived at read time, separately from state and priority.
- Signals retain a unique source token, record, actor, original occurrence, frozen context, ancestry and selected recipe revisions. Creation, work and journal changes use PostgreSQL transactions and the shared writer lock. A failed processing savepoint rolls back partial work. A timer invokes process_workflows in bounded batches, including after restart. After failures, retry after 2, 4, 8 and 16 minutes, then require an audited manual retry. Pending actions never expire into completion. Only internal event outcomes run automatically when due.
- Enforce unique series/version and signal/slot keys. Reject forward dependencies and event cycles. Limit definitions to 24 outcomes, dispatch to 96 outcomes per signal and ancestry to 12 levels with repeated series detection. A signed review binds actor, event, revision, task versions and projected changes for 15 minutes. A changed plan requires another review. Manual actions have a dedicated source signal and no recipe.
- Workflow log entries link to the shared immutable journal. Hash-bind changes and reasons without copying arbitrary text to business events. Notification preference is a stored hook. No delivery service is running. Search remains through the project and website providers. Internal reasons, attestations and workflow facts are excluded from general search.

## Acceptance

Test the draft example, conditionally skipped purchases, calendar and elapsed deadlines, blocked prerequisites, one-off work, duplicate delivery, stale edits, version preview, failure recovery and access restrictions. Confirm the Overview separates actionable work from waits. Test keyboard, touch, light and dark themes. Physical iPhone and iPad acceptance remains open.

Both roles manage global definitions and project actions. Power User edits follow the same version, confirmation, eligibility and evidence checks. Scheduled work runs as System with initiating user attribution. Only the Administrator controls worker and timer infrastructure. Keep administrative events and operations outside the business registry.

## Service · 0.6.0-dev.2

Choose Service while creating a definition. Selecting the module loads its disabled example. Modules are fixed across revisions. Trigger on intake review, new or waiting tickets, scheduled follow-up, draft orders, authorization requests or verification, scheduling, completion or billing review. Only the underlying business transition can emit these triggers. Verification and subsequent execution remain disconnected outside isolated tests.

Service generates internal operator actions with manual outcomes. The shared planner handles priorities, independent deadlines, holidays and prerequisite activation. The Service workspace shows outstanding actions and their workflow revisions. Use **Complete action** with a reason. Additional review actions never fulfill an invoice, authorize work or replace the standard follow-up. Revisions apply to future events. Project-specific conditions, project revision application, external criteria and arbitrary event emission remain outside Service.
