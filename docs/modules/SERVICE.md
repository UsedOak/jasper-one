# Service Management · Stage 6

## Current increment · Stage 8.2 field work · 0.8.0-dev.5

Stage 8.2 adds mobile field work on the existing Service workspace. Use synthetic records only.

- Open a ticket or active order and use **Quick note**. The note uses the existing append-only Service note with a client request key. A retry with the same key and content returns the original note; changed content with the same key returns 409. A stale record version still returns 409, so the operator reviews the conflict instead of overwriting newer work.
- A **Quick note** sheet or panel shows **Saved on this device**, **Syncing**, **Synced**, **Conflict** and **Discard** states. Offline notes and up to three JPEG, PNG or WebP photos per draft stay in account-scoped IndexedDB only on that browser. Each photo is bounded to 10 MiB before server re-encode and then uploads through the existing Files upload nonce and revision checks. Unsupported files fail with a field message. No background replication exists.
- Refreshing while offline keeps the app shell and local drafts visible. Reconnecting syncs each queued item once. A 409 opens conflict review with **Add to latest**, **Keep** or **Discard** actions where permitted; restricted or archived records fail closed. Sign-out with pending drafts asks for confirmation and clears local drafts on that device. Discarding a draft never deletes a note already synced to the server.
- Use the QR field shortcut to open the existing externally supplied QR lookup and assignment flow. It stays online-only for assignment and never auto-opens an untrusted payload. Camera permission denied or unsupported shows a manual-entry fallback. The shortcut does not generate or print QR codes.
- Use internal **Share** and **Print** actions only on permitted views. Printing hides navigation, vault and secret sections and never creates a customer-facing service or installation report. Share uses an internal link only.
- Offline storage excludes credentials, vault data, protected downloads, API responses, mail and provider evidence. Service worker caches hold only versioned static shell assets.

The photo formats, limits, local draft lifetime and sign-out cleanup are owner-confirmed (U10–U11, 2026-12-25). Physical iPhone/iPad install, camera, share sheet and real OS push remain Stage 10/owner checks. Browser tests prove layout, mocked offline storage, conflict handling and cache boundaries only.

## Stage 6 increment · 0.6.0-dev.2

Use fictional data only. Gmail, Inkvoice and DocuSeal are disconnected. The installed workspace has no synthetic ingestion or approval switch. See the [Stage 7 qualification plan](../STAGE-7.md).

### What to try

1. Create a ticket for a synthetic customer, then select **Link record**. Search that customer's active equipment, location, project or saved file revisions. An order has its own links and a path back to the original ticket. **Remove link** preserves the relationship history and requires a reason. Customer, equipment and project workspaces open filtered Service history. A transferred asset no longer reveals its prior customer's Service records.
2. Create a draft order. Link an agreement revision or equipment first, then choose **Review coverage**. Add individual items. Billable, Covered and Non-billable proposals need a written basis. A Covered proposal also needs linked evidence. Leave uncertain items Unresolved. Editing the scope or order links starts another draft revision and clears earlier proposals. Review the former decisions in History.
3. Choose **Awaiting Authorization**. The ticket and order keep independent statuses. Missing, partial, ambiguous or expired proof prevents execution. The Coverage review queue includes missing itemization, unresolved work and proposed coverage awaiting verification. The authorization queue also includes proposed billable work. A customer restriction blocks new work for either role.
4. In **Workflows → New workflow**, choose Service. Try Ticket created with a second action dependent on the first. Simulate, review and save with a reason. Open a new ticket, complete the first action with an outcome and check the second deadline. Disable the definition by saving a new revision. Existing obligations retain the earlier revision. Actions never confer authority.
5. Scheduled or active and Billing review are expected to be empty without verified evidence. Isolated tests cover verified approval, scheduling, start, revocation, completion and closure. A completed billable order keeps a billing review after closure. No manual invoice confirmation exists. A wholly covered or non-billable order creates a follow-up instead.

### Provisional website intake

The synthetic harness supplies the delivery UUID, verification and general-contact qualification separately from the message. No message field can grant them. Only verified website submissions can route automatically. Contact requires a separate qualification decision. Unverified or ambiguous requests remain in review. Ordinary Gmail messages have no handler in this release.

- Project and qualified contact inquiries start at **New Inquiry**. Service requests produce a ticket. An existing profile needs a unique matching name and email without conflicting phone evidence. Review shared addresses, conflicting contact evidence, restrictions and unsupported claims of an existing relationship.
- Create a **Prospect** only when eligible and no candidate exists. A later operator reassignment to Client is separate. Preserve existing customer fields, acquisition history and opportunity stages. The owner-confirmed O08 follow-up is one business day after receipt in the current business timezone, skipping weekends and holidays. Opportunities use the pipeline date. Tickets use the shared scheduler. The intake envelope itself remains provisional.
- The provisional envelope extends the first fixture below with channel (Service, Project or Contact), business, phone, existing, onset, method, location and availability. Up to three synthetic JPEG, PNG, PDF or text attachments may follow the JSON within the 64 KiB total limit. The fixture harness requires private temporary storage. Validated files wait outside discoverable Files until the request has a customer and a disposition. Dismissed submissions remain held. A routed inquiry retains the original submission, file references and delivery identities. Raw Gmail and MIME retention awaits Stage 7.
- A stable request can have several delivery IDs. Replays preserve previous operator decisions. Reusing an ID with conflicting information raises a conflict. Invalid envelopes are rejected before routing. Correct the fixture and retry. No production format, mailbox provenance or external eligibility is inferred from these tests.

## First development increment · 0.6.0-dev.1

The owner authorized implementation on December 19, 2026. Use synthetic requests only. No live email, website writes, customer accounts, approval verification or billing adapters are connected.

### Operator walkthrough

1. Open **Service → New ticket**. Enter the summary and issue description. The source is Manual. Use the name picker if the customer is known, or leave the ticket unmatched. The operator creating the ticket is the initial assignee. Another operator can take ownership with a recorded reason.
2. Select a ticket to add internal notes, link an eligible customer, or record a status change. Use the shared Critical, High, Standard and Informational priorities. Schedule a follow-up in the current business timezone. The shared workflow engine stores the commitment. A due follow-up appears on Overview even during a wait. Completing it records an outcome without resolving the ticket.
3. Resolve with details and close without an order when appropriate. A cancelled, closed or resolved ticket can return to In Review with a written reason. Cancellation is separate from archive. Restore archived records before reopening. Closing, cancelling or resolving a ticket with an open draft or pending order is blocked until those orders are cancelled.
4. With a known eligible customer, use **Create draft order** to propose a scope. Each explicit creation adds a separate order and sets the ticket to Work Order Created. Retries with the same request key do not duplicate the order. Revise scope with a reason to return to Draft. Cancel with a reason or reopen to Draft after reopening the originating ticket. No approval, scheduling or performance action is available on orders.
5. Search by ticket or work order reference, issue title or customer name. Open customer-specific records from Customer details. History records the actor, action, time and reasons. Customer merge previews include service records and bind their versions. Merge retains previous attribution and transfers tickets before orders.

### Provisional intake

The isolated browser suite seeds a fictional request. In **Intake review**, compare exact email match suggestions, select an eligible customer by name if appropriate and create a ticket, link an existing open ticket or dismiss with a reason. This unverified fixture requires operator review. The installed development database receives no fixtures.

The parser runs only inside the disposable PostgreSQL harness. Its provisional test envelope is a message of at most 64 KiB with one JSON attachment named `service-request.json`. Fields are `schema` set to `synthetic-v1`, `request` as a UUID, `title`, `description`, `requester`, a fictional `email` ending in `.test`, and optional `category` and `impact`. This is a fixture contract only. A conflicting identity or malformed message is rejected before new records are written. Replaying the same identity and content returns the original intake. No mailbox route is registered. Unreviewed intake is excluded from universal discovery and searchable only in the Service workspace.

### Release boundaries

This increment covers manual tickets, provisional intake review, linked drafts, authorization waits and manual follow-ups. The queues are All, Intake review, Needs action, Waiting, Draft orders and Awaiting authorization. The design below also describes later work. The current increment above extends the original six queues and review flow. The deployed website contract, external evidence, physical-device tests and owner acceptance are still open.

## Target workflow

### Start with a service request

A caller reports a failed switch. A Power User records the issue immediately. Two customers share the contact address, so the request stays in review. The operator checks the match evidence, selects the right customer and links the switch. If advice resolves the issue, the operator records the resolution and closes the ticket. If replacement is needed, a draft work order describes that scope. Until the applicable evidence is verified, nobody can schedule or perform the work. Adding cabling later requires a fresh decision for the changed scope. Closing the order cannot hide an outstanding billing review.

Creating the draft moves the ticket to **Work Order Created**. The order itself remains a draft and does not authorize work.

The first demonstration should cover both outcomes using synthetic records, including a second operator attempting a stale edit and a retry of the same request.

### Workspace

Open Service to five queues. Each count opens the same filtered records that produced it. Preserve filters and scroll position on return. An item may appear in more than one view. Count distinct actionable obligations on Overview.

| Queue | What the operator sees and can do |
|---|---|
| Intake review | See the reason, source and match evidence. Defer, link an existing ticket, create one, or dismiss a duplicate with a reason. |
| Tickets needing action | See priority, assignee, customer if known, next step and due date. Record diagnostics, follow-up, a wait or a resolution. |
| Awaiting authorization | Compare scope revisions, missing evidence, coverage gaps and waiting reason. Review the exact revision. |
| Scheduled or active orders | See the service location, equipment, assignee and schedule. Record work, parts, internal photos, outcome and follow-up. |
| Billing review | See completed billable work without a confirmed invoice, including closed orders. Show unresolved dispositions separately. |

Surface urgent and overdue items on Overview. Separate waits from work that can be done now. Use existing priority labels and America/New_York deadline rules. Provide manual entry, contextual links, bounded search by reference and permitted names, and name-first selectors. Keep private intake details out of general search. Test both themes, touch, keyboard, dialog focus, narrow and intermediate widths, loading, empty, validation, conflict, permission and retry states.

## Proposed records and decisions

Use immutable UUIDs and unique permanent references with at least six digits. The owner confirmed **Work Order Created** as a ticket status. The remaining labels are proposals under [O03](../DECISIONS.md). They describe available states, not a mandatory sequence.

| Record | Proposed reference | Proposed states |
|---|---|---|
| Ticket | TKT-000001 | New, In Review, In Progress, Awaiting Customer, Awaiting Third Party, Work Order Created, Resolved, Closed, Cancelled |
| Work order | WO-000001 | Draft, Awaiting Authorization, Approved, Scheduled, In Progress, On Hold, Work Completed, Closed, Cancelled |

1. **Ticket intake.** Require a source and issue summary. Collect requester, impact, category, priority, contact, onset, preferred service method, availability, location, links and internal notes as known. Allow an unmatched request to wait. An unmatched manual ticket may remain open. Require a resolution before resolving. Archive independently.
2. **Ticket to order.** Allow one ticket to many explicitly requested orders. Use a unique conversion token per intent. A retry returns the same order. On successful creation, set the ticket status to **Work Order Created** in the same transaction. Preserve the prior status and waiting reason in history. Even a draft can trigger this ticket status. The order retains its own authorization state. A retry must not reset a ticket that has since moved on. Every order requires an originating ticket.
3. **Authority.** A draft documents proposed work. Require an eligible customer, a specific scope revision and applicable evidence for approval. Billable scope requires an approved quote and applicable authorization. Recheck on scheduling, start, work recording and completion, including workflow-driven changes. Revocation or scope expansion blocks affected work and preserves prior evidence. Keep diagnostic ticket notes distinct from authorization to perform work.
4. **Coverage and billing.** Record the agreement or warranty basis for each item. Flag partial, expired, ambiguous or missing evidence. Preserve decision, actor and reason for permissible exceptions. Keep billable, covered, non-billable and unresolved dispositions separate from order state. Require a non-billable basis. Do not infer terms under O07. Confirm which evidence is sufficient for each type of work before enabling it.
5. **Completion and correction.** Require performed work and outcome. Commit history and one applicable local billing or follow-up action together. Retrying must return the same result. Require written reasons and preserved history for cancellation, reopening and correction. Decide which states permit each operation and how reopened work affects an existing follow-up before coding.

**Owner decision on disconnected sources.** Inkvoice owns quotes, USD invoices, balances and payments. DocuSeal owns execution and signatures. Keep all work requiring external approval blocked until that approval is verified. Display “Pending verification” and demonstrate verified outcomes only with isolated tests. A checkbox, file, payment, manual state change or workflow cannot manufacture evidence. No staff override or simulated approval is available in the installed workspace.

### Proposed transition checks

| Operator intent | Evidence to check | If the check fails |
|---|---|---|
| Accept an intake | Source identity, delivery identity, payload consistency and a recorded operator decision | Preserve the original, show the conflict and allow a safe retry. Never create a second ticket on replay. |
| Associate a customer | Present matching contact, business or location evidence and restriction flags | Keep the request in review. A claimed existing relationship cannot update the customer. |
| Wait on a response | Waiting party, reason and optional follow-up date | Ask for the missing reason. Never fabricate a deadline. A due follow-up can be actionable while the underlying work remains blocked. |
| Approve or resume an order | Current scope, eligible customer, applicable authorization, per-item evidence and current record version | Show the unmet requirements. Preserve original approval, schedule and work history. |
| Complete work | Active authority for the work performed, recorded outcome and current order version | Reject incomplete or stale changes. A replay of the same completion returns the recorded result. |
| Clear billing review | Confirmed invoice for chargeable work or a documented basis for another disposition | Keep unresolved items visible after operational closure. A closed ticket never proves payment. |

Keep original requester, assigned operator, person making a change and external approver distinct. When an assignee is disabled or retired, preserve attribution and surface open obligations for reassignment. Never use a former user's session to continue work.

## Delivery sequence

| Slice | Implementation and exit test |
|---|---|
| 1. Manual tickets and shared workflows | Build the queue shell, ticket workspace, customer and equipment links, history, search and follow-up. Demonstrate a project-free ticket, a wait and a resolution without an order. Verify existing project recipes still run unchanged. |
| 2. Synthetic intake and review | Parse isolated fixture messages, retain provenance and received time, validate attachments, show match evidence and record disposition. Concurrent replay produces one intake with no duplicated files, tickets or events. |
| 3. Orders and evidence | Add scoped drafts, approval history, coverage review, assignments and scheduling. Exercise multiple orders, restricted customers, cross-customer links, revocation and scope changes through UI, direct API and background paths. |
| 4. Completion and billing | Update linked timelines and queue the applicable local action exactly once. Test duplicate completion, partial coverage, closure with unresolved billing and correction history. |
| 5. Release qualification | Verify additive upgrades from dev.2 and clean installs, unchanged identities and historical evidence, runtime grants, storage, ledger, scheduler, stale writes, revocation, search and responsive layouts. Record test, publication, deployment and owner review separately. |

### Engineering dependencies

- [Workflow models](../../backend/workflows/models.py) originally required a project on signals and tasks. [Dispatch](../../backend/workflows/engine.py) and [ledger projection](../../backend/foundation/ledger.py) have project-specific paths. Extend the single engine with protected typed relationships and a database constraint requiring exactly one operational subject per signal and task. Preserve existing project relationships, actor attribution, historical event projections, recipe versions and unique outcome slots. Keep a related project as context when the subject is a ticket. Test migration on populated project history and reject mismatched task and signal subjects.
- Register review, creation, waiting, follow-up, authorization, scheduling, completion and billing events with the [shared scheduler](WORKFLOWS.md). Recheck access and record eligibility in the transaction. Use the shared history writer, immutable linked evidence and safe event fields. Never project free text, mail, credentials or file contents.
- Follow [Accounts](ACCOUNTS.md) across routes, APIs, projections, files and exports. Both roles operate Service and configure global business workflows. Personal settings remain account-scoped. Reserve platform controls and global audit for the protected Administrator. Check stale versions, archived records, customer merges and Do Not Engage on every path. Reuse protected [Files](FILES.md) revisions and validate all customer, location, asset and project links.
- [O05 and the intake contract](../INTEGRATIONS.md#public-service-intake) remain unverified. No producer or sanitized example was identified in this checkout. Treat the proposed JSON filename, schema version, UUID, metadata, limits and provenance checks as provisional. Use synthetic fixtures only. Validate source plus request identity and delivery IDs transactionally. Quarantine conflicting, suspicious, malformed, oversized or unsupported input for safe review or rejection. Never render active content, log raw messages, silently change customer details or create customers without explicit confirmation.

## Later integration tests

Keep live Gmail, Inkvoice and DocuSeal access outside Stage 6. After separate approval, verify both website project and service paths with quote acceptance, signature completion or refusal, applicable deposit verification, repeated and out-of-order events, outages, reconciliation, scope revisions, completion and invoice confirmation. Preserve the production activation cutoff and prohibit historical backfill. No public write endpoint, customer portal, customer-facing reports, outbound messages, native billing or signature processing.

The Stage 5 workflow walkthrough, Stage 5.5 account review and physical iPhone and iPad checks remain open. The brief proposes deferring the walkthrough until integrations exist. Confirm that decision separately. Keep real integration tests open regardless.
