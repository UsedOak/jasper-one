# Decision register

Baseline consolidated 2026-12-15 from project planning and available summaries. Latest explicit owner approval supersedes earlier exploratory proposals. This is a build-guidance baseline, not a verbatim transcript or a claim that all detailed module contracts are recovered. Update this register for every material change with date, rationale, owner approval and affected modules.

## Established

| ID | Decision |
|---|---|
| D01 | Standalone from inception; absolute prohibition on Twenty access/migration/integration or alteration. |
| D02 | Native Linux VM appliance, single local disk/live storage, independent encrypted backups; Ubuntu 26.04.1 LTS development baseline. |
| D03 | Django/DRF/PostgreSQL native backend and React/Vite PWA stack; no Docker requirement. |
| D04 | Public source and release publication to UsedOak/jasper-one authorized 2026-12-28, superseding private publication. Preserve reproducible installer/releases, disposable development, clean v1.0 install; owner-only production, revoke Codex access. |
| D05 | Permanent activation cutoff for Inkvoice/DocuSeal; no preactivation records, no backfill, no dev data. Setup Mode and post-restore integration review. |
| D06 | Visual-first DSM/UniFi/POS design, responsive/mobile parity, light/dark themes, blue/slate direction. |
| D07 | Customers central, reliable association only, no automatic customer creation from ordinary mail. See the verified website exception below. Full Gmail communication; public service form via Gmail, no portal. |
| D08 | Distinct non-WordPress preview publish/unpublish and WordPress actual-hosting handoff workflows. Manual project repo links; no change scanning. |
| D09 | No customer-network probing, RMM, visual topology editor or automatic deployment; retain versioned configuration backup files. |
| D10 | External QR source; scan/import and associate any supported code; no generation/printing. |
| D11 | Visual files, separate handover/full customer exports, no OCR, antivirus or native editing. |
| D12 | External execution of agreements and billing; internal links, coverage/workflow evaluation, no native accounting/payment/signing. |
| D13 | Numbered GUI workflow cards, audit reasons for overrides, persistent urgent reminders and integration-aware completion. |
| D14 | Internal encrypted vault approved; no customer portal credential subsystem or customer secret intake. No real secrets in dev. |
| D15 | Native PostgreSQL universal search, metadata-only file search, no secrets, responsive PWA, field tools, push. |
| D16 | No time tracking, procurement or hardware resale accounting. No customer-facing installation or service reports. |
| D17 | USD exclusively throughout Jasper One. No currency selector, exchange rates, conversion or multicurrency support, including Business Settings. |
| D18 | Controlled manual merges require conflict review, retained identifiers and history. Relationship changes stay manual until verified workflow automation exists. |
| D19 | Do Not Engage requires prominent red indicators, audited manual changes and restrictions on automated outreach, new opportunities and new work authorization. Preserve existing obligations. Hide archived customers from default views and retain search, direct access and restoration. |
| D20 | Owner accepted 0.2.0-dev.3 and authorized Stage 3 on 2026-12-16. Native Files and Forms share protected local storage. Stage 4 requires separate approval. |
| D21 | Selective MIT adaptation approved. Use only the react-file-manager upload entry collector with attribution. No package, example backend, MongoDB, Rustyfiles, external storage or public links. See modules/FILES.md. |

## Resolve before affected implementation

| ID | Open item / action |
|---|---|
| O01 | Earlier security approval explicitly excluded v1 passkeys/authenticator apps; later mobile approval included passkey/Face ID. Confirm final native factor and recovery policy before implementing WebAuthn. Baseline password login and configured email MFA are not blocked. |
| O02 | Verify clean baseline VM backup, authorized dev access and dependency compatibility (particularly Python/Django/Postgres versions). Do not assume backup exists. |
| O03 | Recover exact seven relationship-status labels, identifier format and lifecycle enums for projects/assets/tickets/orders; do not invent approved wording. |
| O04 | Verify deployed Inkvoice/DocuSeal API/webhook contracts, safe creation cutoff filtering, credentials and sandbox/testing arrangements. No historical enumeration. |
| O05 | Verify actual public `/service` structured email JSON schema, attachment limits and anti-spoofing approach; recover exact contract from authorized website code. |
| O06 | Decide non-WordPress preview provisioning architecture/permissions/cleanup, without unapproved DNS/routing changes. |
| O07 | Finalize configurable service agreement coverage definitions when external agreements drafted; never invent legal terms. |
| O08 | Confirm workflow deadlines, escalations, retention, BI metric catalog, notification defaults, storage/backup retention and recovery destination/key handling. Fully confirmed on 2026-12-25: Stage 8.2 notification defaults, retention and recovery key handling, plus the remaining workflow deadline, escalation, initial BI metric catalog and storage/backup/log retention rules. See the dated confirmations below. |
| O09 | Confirm production Gmail history window and OAuth scope, optional Google Calendar/Cloudflare implementation if desired, and write authorization policies. |
| O10 | Define explicit owner review/release criteria for comprehensive exports containing third-party secrets; full internal export is distinct from external disclosure. |
| O11 | Reconcile detailed planning not available in this handoff against approved project threads before each module; log any missing/contradictory requirement and proceed only on independent safe work. |

## 2026-12-15 owner review and Stage 2 decisions

The owner approved the foundational design and physically verified mobile formatting for existing features. Preserve the visual language, generous touch targets and both themes. Use adaptive navigation as modules grow. Physical review does not cover later changes. Username comparison and uniqueness must ignore case while passwords remain exact.

O03 customer decisions resolved. Recovered the approved relationship labels Lead, Prospect, Onboarding, Client, Former Client, Archived, Do Not Engage. Owner confirmed permanent CUS- identifiers with at least six digits and manual opportunity stages New Inquiry, Consultation, Scope Development, Quote Sent, Agreement Pending, Accepted, Converted, Lost, Deferred. No automatic transitions or downstream business actions. Project, asset and order enumerations remain open.

## 2026-12-16 owner decisions — Stage 2, 0.2.0-dev.3

D17–D19 correct the incomplete Stage 2 handoff and supersede the earlier configurable currency wording. US English is the display locale. Calendar-only dates retain their day in every time zone. All money is USD. No financial integration writes are enabled.

- Websites accept shorthand host names, paths, queries and fragments. Normalize omitted schemes to HTTPS before validation, retain explicit HTTP(S), never add www and never contact the site to validate input. Future availability checks still need separate egress safeguards.
- The operator picks the surviving customer, previews the duplicate, resolves conflicts and records a reason. No implicit merge. Keep both identifiers, prior values, activity and links. If either record is Do Not Engage the restriction survives. Lifting it requires a separate audited manual decision.
- Relationship changes are manual. Do Not Engage and Archived behavior is specified in docs/modules/CUSTOMERS.md. Cross-module checks are mandatory before enabling new work or automated communications. Status and opportunity stages never authorize work by themselves.
- Business-specific required fields beyond the current minimum and follow-up deadline rules remain open. Stage 3 authorization arrived subsequently (D20).

## Proposed engineering safeguards / delegated implementation details

Modular monolith, transactional inbox/outbox, exact activation inclusive boundary, safe path conventions, CSS component tokens, test matrix, installer structure and staged order are implementation guidance; confirm compatibility and document changes. They do not override business requirements. No optional/future feature becomes v1 scope without owner approval. No automatic customer portal roadmap commitment.


## 2026-12-15 development evidence

O02 development preflight passed. Owner confirmed a full independent VM backup. Verified VM identity, Ubuntu release, Python, PostgreSQL and application stack on the authorized host. Restore not rehearsed. Stage 1 uses development-only self-signed LAN HTTPS on port 8443 with local CLI enrollment. No production routing decision or change to O01. See changelog and development runbook.

## 2026-12-16 · Stage 3 development access

D22. Owner authorized one.jasperitfl.com as an exact additional HTTPS hostname for development only. Preserve LAN access and persist other exact hostnames in a validated operator configuration file across upgrades and reinstallations. System Administration may later manage this list through a controlled service boundary. No wildcard hosts, cross-origin CSRF exceptions, external network changes or production activation. Stage 3 acceptance remains pending.

## 2026-12-16 · Stage 3 owner review

D23. Routine relationships use recognizable names, descriptions and imagery, with reference numbers as supplementary information. Search by name or reference, disambiguate results and require an explicit selection and confirmation. Never infer the first match or create an account from a query. Commit the permanent UUID. Reuse the pattern as future business modules become authorized. Existing archived, restricted and merged identity policies still apply.

## 2026-12-16 · Stage 4 authorization

D24. Owner authorized Stage 4 development, verification, push and dedicated development VM deployment on top of b8b5d731d74bd52e8bad074299be6c0504ceb578. Independent backup confirmed for that baseline. This supersedes the Stage 4 hold only. Stage 3 physical-device acceptance remains outstanding. No Stage 5 or production activation.

D25. Preserve first-class equipment independently of projects, with assignments, relocations and retirement. Reuse externally issued QR identifiers only. Resolve equipment and customer records explicitly. Isolate vendor configurations from ordinary files. See modules/EQUIPMENT.md.

O03 remains partially open. No approved complete asset status list or final numeric prefix recovered. EQ- with at least six digits is a provisional display convention. Assigned, installation location recorded and retired describe stored facts. No guessed repair or billing lifecycle. No automatic retirement reversal. O08 remained open at that point for warning defaults, coverage notice scheduling, transfer exceptions, independent key recovery and retention; later decisions set the 30-day warning default and confirmed O08 in full on 2026-12-25. Operator-entered warning days and local calendar dates avoid implicit coverage terms.

## 2026-12-17 · Owner-approved foundation release

D26. Stage 4 is functionally accepted. The owner authorizes 0.4.0-dev.2 before Stage 5. Stage 3 physical-device acceptance remains open. Stage 5 requires new authorization.

D27. Equipment uses permanent EQ-000001 style numbers, at least six digits, never recycled. Preserve the factual lifecycle states. Additional states depend on practical use. Manufacturer and workmanship warnings default to 30 calendar days, overridable per warranty including zero. No inferred warranty duration or notification delivery.

D28. Preserve every configuration revision. No scheduled purge or automatic device interaction. The independent encrypted backup must include vault.key and the application secret.

D29. All modules must use the shared architecture and applicable modules must register with universal search. Use recognizable names and context for selection. Numbers supplement names. Existing QR identifiers remain externally supplied.

These decisions supersede the provisional numbering, warning and retention notes in O03 and O08. Additional lifecycle terms, exceptions to controlled transfer, notification scheduling, any future purge, backup scheduling and key rotation remain separate decisions.

## 2026-12-18 · Acceptance revisions

D30. Owner authorized JO-15 through JO-22 for 0.4.0-dev.3. Use Unrecorded for previously unclassified acquisition, keep source text, allow optional customer referrals, and retain original equipment text and saved inventory on reclassification. No automatic discovery.

D31. The revised AGENTS.md policy supersedes earlier backup gates for routine disposable development deployments. Preserve data where practical, run necessary regression tests and use a single installation with bounded checks. Stop at a required human command and resume only on owner confirmation. No Stage 5 authorization.

D32. Owner authorized JO-23 through JO-28 only for 0.4.0-dev.4. Opportunity entry uses the existing pipeline and customer editor. Routine warranties live in Equipment and storage in System. Keep manual transitions and existing controls. No Stage 5, notification engine or movable dashboard editor.

D33. Review assumptions for the owner. Open estimates include Accepted until conversion, excluding Deferred, Lost and Converted. Scheduled deferred follow-ups remain visible. Restricted relationships display a review warning. Memory totals use 1024 GB per TB. The legacy capacity basis remains unknown. No stored value is converted automatically.

D34. Owner accepted 0.4.0-dev.4 and authorized Stage 5 and JO-29 only. Preserve the disposable VM deployment policy. No live customer data, production services, external provisioning, project repository integration or Stage 6.

O03 project proposal for owner review. The prototype uses PRJ- plus at least six digits and Planning, In progress, In review, On hold and Completed. Archive is independent. Active means unarchived and incomplete, including on hold. Accepted and Converted opportunities are offered as optional origins with explicit confirmation. These labels, eligibility and counts are provisional. No automatic conversion, authorization, relationship change or billing.

O06 remains open. Publish and Remove Preview log a local request and identify the blocked state. A future approved implementation needs an isolated artifact host, separate origin and credentials, restricted file selection, cleanup policy and independently verified public URL. No preview content is served from Jasper One.

D35. Persistent website records belong to customers. Projects can reuse them. Account metadata contains no credentials. Handoff dates require prior approval and payment verification dates, recorded manually against external authorities. JO-29 uses decimal storage and keeps the existing memory convention separate.

## 2026-12-18 · Stage 5 refinement

Owner accepted 0.5.0-dev.1 and brought forward the core reusable workflow engine, scheduling and graphical configuration. Six independent project states are Planning, In progress, In review, On hold, Completed and Cancelled. Archive remains orthogonal. Workflow completion counts measure actions only. Financial and agreement authorities remain external. The 50% deposit example is editable. One platform selection controls hosting guidance. Keep logical networks separate from equipment connections. Delivery engines, live external adapters and Stage 6 remain out of scope.

## Stage 5.5 · 2026-12-18

The Administrator manages Jasper One. Power Users operate the business. The existing owner is the only Administrator. Power Users control global business workflows and ordinary operations. Infrastructure, credentials, platform recovery and system-wide evidence remain administrative. A login name is a permanent historical reference. Editable names and photographs belong to the linked UUID profile. Account removal means irreversible retirement. Earlier single-user assumptions are superseded for all current and future business modules.

## Stage 6 planning · 2026-12-19

The owner requested planning only and confirmed two decisions for the [Service draft](modules/SERVICE.md).

- Creating a work order sets the ticket status to Work Order Created. The order has its own lifecycle and authority checks.
- Work requiring external approval stays blocked until verified. Simulated approvals are restricted to isolated tests. Manual attestations cannot substitute for required external verification.

The following decisions remain open.

- **O03** · Confirm references, required fields, remaining lifecycle transitions, cancellation, reopening and whether orders can originate without a ticket.
- **O05** · Verify the intake producer, provenance checks, message format and attachment limits using authorized source material. Keep provisional fixtures isolated.
- **O07** · Confirm coverage terms and the evidence required for each disposition. Define the coverage review process and how revised scopes affect individual items.
- **Owner review** · Confirm any deferral of the Stage 5 workflow walkthrough. Preserve open Stage 5.5 account and physical device checks.

## Stage 6 implementation · 2026-12-19

The owner approved starting Service development with synthetic requests and a provisional format. This supersedes the earlier planning-only boundary. A ticket can have multiple work orders. Every order needs a ticket. Tickets may remain unmatched pending identification. Both record types support cancellation, and reopening requires a written reason with preserved history. Reuse Critical, High, Standard and Informational. Retain the previous decisions on Work Order Created and verified external authority.

The first increment uses provisional REQ-, TKT- and WO- references and the transitions in [Service](modules/SERVICE.md). Confirm remaining O03 labels and required fields in owner review. O05 awaits an authorized producer or sanitized sample. O07 remains open. No Stage 7 access or production changes were authorized.

## Stage 6 website routing and Stage 7 planning · 2026-12-19

The owner amended D07. Verified qualifying website submissions can create a Prospect. Client is a subsequent operator reassignment. Preserve every existing relationship status. Project and qualified general inquiries create a New Inquiry opportunity. Service requests create tickets. Keep ordinary unknown senders in unmatched review. Require review for uncertain identity, existing-customer claims without evidence, conflicting contacts and restricted records. Never accept verification or qualification from message content.

Provisional development choices include exact name and email corroboration, review of conflicting phone or secondary matches, one business day for first follow-up in Eastern time and itemized billing proposals. These defaults are for synthetic evaluation. Coverage requires verified terms and applicable evidence. A proposal cannot authorize work. Unconnected providers leave execution blocked. Plan [Stage 7](STAGE-7.md) without activating it.

## Stage 6 review waiver · 2026-12-19

The owner waived the standalone Stage 6 review and authorized publication and merge into main. Carry full usability testing into Stage 7 when the dependent integrations are available. No owner walkthrough or physical-device pass is implied. Stage 7 preparation can proceed with public provider documentation and synthetic data. The owner will supply credentials separately through the application. Keep external connections, activation and writes disabled.

## Stage 7 preparation · 2026-12-19

The owner confirmed Gmail, Inkvoice and DocuSeal. Stage 7 development begins with the Administrator setup interface and offline provider preparation. Credential entry is a separate owner step through the frontend. Keep synthetic values only on this development build. Do not request credentials in conversation. No live account access, production activation, external writes or paid dependencies are authorized. The production history window and OAuth permissions remain open under O09. The actual website format and agreement evidence remain open under O05 and O07.

## Stage 7 owner-operated development connections · 2026-12-20

The owner requested working development integrations and will connect accounts personally after installation. Only explicit Administrator actions may contact the approved development providers. The owner supplied billing.jasperitfl.com and sign.jasperitfl.com. Use the existing one.jasperitfl.com origin for the Google callback. Development tests run offline with synthetic data. No owner credentials in chat. No production activation, provider business writes, or connection attempts by Codex. The read-only Gmail test starts at connection time. O04, O05, O07 and O09 remain open for verified instance behavior, form provenance, agreement terms and production mail policy.

## Stage 7 direct evidence · 2026-12-20

The owner directed separate integrations. Gmail carries correspondence and verified website submissions. Inkvoice owns financial documents and settlement. DocuSeal owns signatures and their delivery. A provider email cannot release work. Use the existing workflow scheduler. The Administrator must explicitly enable scheduled test mail. Keep unmatched mail Administrator-only pending a broader policy. Test without real customers, credentials or provider writes. The source creation cutoff remains independent of the Gmail import window.

**Proposals only** include a separate 50% website deposit, signed and archived agreement, verified customer acceptance, a 72-hour preview from contractual eligibility unless explicitly anchored to payment, a five-minute freshness limit in the synthetic proof and review after a reversal. Confirm exceptions, manual payments, credits, operator acceptance, send authority, access to older or unmatched mail, qualifying general contact and service coverage by class before enabling the corresponding operations. No approval for production, paid functionality or delivery follows from these tests.

## Stage 7 · Enter customer details once · 2026-12-20

Owner direction — Jasper One owns onboarding. Newly onboarded customers must be usable in Inkvoice and DocuSeal without retyping customer details. The manual JO7-01 exercise qualifies reads only. Customer writes remain disabled in dev.5.

Proposed implementation for contract testing:

- Queue a single durable workflow request on creation in or first entry into Onboarding or Client. Reuse the same mapping on promotion. An earlier operator-requested quote or agreement can use the same customer details without changing the relationship. Ordinary mail and prospect capture alone do not export contacts.
- [Inkvoice customers](https://docs.inkvoice.app/api/customers) — create or reuse one verified eligible billing customer per provider account and Jasper customer UUID. Use designated billing details. Reconcile ambiguous matches, previous manual entries and uncertain write outcomes before retrying. Never silently overwrite a record, assume email uniqueness or adopt preactivation data.
- [DocuSeal submissions](https://www.docuseal.com/docs/api) — prepare the designated signer from Jasper contacts for the appropriate template role. Confirm the signer when authority is unclear. No standalone customer endpoint verified. Never create a submission just to store a contact. Agreement creation and delivery are separate authorized actions. Verify delivery suppression explicitly because email defaults on.
- Show independent provider results, review reasons and safe retry. Test repeat events, partial failures, multiple contacts, ambiguous identity and suppressed delivery with synthetic fixtures before authorizing any provider write. Verify installed contracts separately.

## Stage 7 · Automatic provider association · 2026-12-20

Owner rejects manual linking. Retire the JO7-01 ID checklist. Users should never have to locate provider identifiers or copy references. Extend the existing Jasper workflow scheduler with account-scoped discovery. Preserve linked monitoring. Jasper-originated requests should retain the returned identity and verify the request, customer, scope and purpose on reconciliation. For independently created records, discover eligible records automatically and resolve only proven associations. Show exceptions by recognizable names and document details without ID entry. No speculative matches from amounts, names, email or a single open opportunity.

The offline discovery trial uses generated references on billing tags and a signer external_id. These are candidate hints only, never proof of authority. The two manually created drafts have no known Jasper reference. Preserve them for testing discovery and exception handling. No provider edits required. A DocuSeal template alone has no submission to monitor.

Before live use verify the installed editions, safe listing behavior, pagination and supported request correlation. [Inkvoice quote listing](https://docs.inkvoice.app/api/quotes) can expire overdue records on GET. Do not silently enable it. [Invoices](https://docs.inkvoice.app/api/invoices) and [DocuSeal submissions](https://www.docuseal.com/docs/api) also need scoped account checks. Preserve creation cutoffs, unlink tombstones and stale-write protections. Separate integration review from business authorization.

## Stage 7 · Document ownership · 2026-12-20

Inkvoice supplies quotes, invoices and their payments. Agreements come only from DocuSeal. Keep service coverage as a DocuSeal submission purpose. Separate the two providers during discovery review, enforce allowed purposes on the server and retain the source when showing linked records. See [provider ownership](STAGE-7-LINKS.md#provider-ownership).

## Stage 7 · Customer synchronization · 2026-12-20

Jasper One owns onboarding. The owner authorized implementing [automatic customer sync](STAGE-7-LINKS.md#customer-sync) and preserving all existing synthetic records. New onboarding and client entries after separate Administrator activation are eligible. Existing customer records are never bulk exported. A verified billing ID outranks an unclaimed spelling variation. A DocuSeal signer and job reference can support local association only. The existing fixture lacks a matching Jasper contact. Keep that exception open. Standalone DocuSeal contact creation remains unsupported by the verified contract. No authority to create submissions or send documents is implied.

## Stage 8.2 owner confirmations · 2026-12-25

The owner confirmed U1–U13 and the Stage 8.2 parts of O08. Use these values. The installed `0.8.0-dev.5` runtime defaults already matched them. This confirmation did not authorize a new installation, migration, key change, provider call or push.

- **U1:** Notification recipients are all active operating accounts, filtered by personal preferences. The Service assignee is not a hidden recipient rule. Escalation notices go to all eligible operators. No automatic reassignment.
- **U2:** Workflow `notify` gates normal ready, reminder and overdue push. Escalation always delivers its own notification, even when `notify` is off. Existing recipes keep their flag; no retroactive messages and no change to existing escalated rows.
- **U3:** Quiet hours are off by default; when enabled, the user chooses start and end. Critical, overdue and escalation notifications bypass quiet hours. Other pushes wait until the window ends. Banner and center are never hidden. No other non-Critical push bypasses quiet hours.
- **U4:** Default reminder offsets are 1 day and 1 hour before the deadline. Allow 0–3 offsets from 0 to 30 days. Send one overdue notice per deadline. Do not send missed offsets when a task is first seen. Enable Service follow-up notices only when the user enables that category.
- **U5:** Copy source priority unchanged. Use urgent flags and banner urgency for escalation and overdue notices. Do not add a fifth priority. Show escalation as Critical only when its source priority is Critical.
- **U6:** Use up to five attempts with backoff delays 1, 5, 15, 60 and 240 minutes, then expire delivery after 24 hours. Keep notifications until the retention policy is set; no automatic purge for now.
- **U7:** Allow favorite allowlisted pages only, up to eight. Do not add individual record favorites in Stage 8.2.
- **U8:** Allow either role to set a business-wide alert override with a written reason. Reopen the banner when the fingerprint changes. Do not expire overrides. Keep append-only history.
- **U9:** Keep physical PWA install and real Web Push in Stage 10, after owner-managed trusted HTTPS and outbound access to browser push services exist. The self-signed development certificate is not enough for iPhone standalone push.
- **U10:** Accept JPEG, PNG and WebP. Allow up to three photos per draft, each up to 10 MiB before server re-encode. Request JPEG from the iPhone camera. Reject HEIC unless the browser converts it; do not add HEIC in Stage 8.2.
- **U11:** Keep drafts only until synced or discarded. Sign-out with pending drafts asks for confirmation, then clears them. Do not store drafts on the server or sync them in the background.
- **U12:** Limit Stage 8.2 to business alerts and notifications. Both roles receive permitted business work. Keep admin-only platform diagnostics in Stage 9. Do not add a platform notification channel now.
- **U13:** Keep real OS push receipt, physical iPhone/iPad/desktop checks, trusted certificate and owner acceptance in Stage 10. Do not claim them from source or synthetic tests.
- **O08 (Stage 8.2 parts):** Notification defaults follow U1–U6. Keep notifications and delivery status with no automatic purge for now, and keep append-only audit history. Preserve existing push, vault and application keys during installs. Include them in the independent encrypted backup outside the VM, with the recovery key held separately. Rotate keys only on explicit owner authorization.

## O08 remaining confirmations · 2026-12-25

The owner confirmed the remaining O08 values. These rules are owner policy and remain reversible only by an owner decision. The source change is `0.8.0-dev.6`; the VM remains on installed `0.8.0-dev.5` until separately authorized.

- **Workflow deadlines:** No business-wide default deadline. Each workflow outcome sets its own deadline; one-off actions use the operator deadline or none. Keep elapsed-time, business-day and fixed-date modes. Owner-confirmed as Stage 8.1 U1: a business-day deadline keeps local wall time when inside open hours, otherwise moves to the next opening. Service new-request follow-up is one business day after receipt in the current business timezone, skipping weekends and holidays. Tasks become overdue at their deadline; reminders follow U4. No deadline exists without a workflow or operator entry.
- **Escalation:** No default escalation. A workflow outcome may set one threshold: 1–3660 hours or business days from its deadline or activation. Escalation fires once per task only while open and past the threshold; holds pause it; closing or cancelling stops it. Editing a deadline recalculates the threshold before it fires. Once fired, it does not fire again. New revisions and existing past-due tasks get no retroactive escalation. Notices go to all active operating accounts that allow escalations; no reassignment or automatic action. Urgency follows U5: urgent flag only, shown as Critical only when the source priority is Critical.
- **Initial BI metric catalog:** Start with a small core set. Every metric states its source, unit, date basis, business timezone, exclusions and last-sync time; missing data shows as unavailable, not zero. Initial metrics: open opportunity count and total USD value (exclude Deferred, Lost and Converted; include Accepted until converted); accepted and converted opportunity counts; active project count (unarchived and not Completed or Cancelled) and open overdue actions; Service open tickets, overdue follow-ups and orders waiting for billing review; open workflow actions and warranties expiring within 30 days; executed agreement count from DocuSeal; invoiced USD, paid USD and outstanding balance from linked Inkvoice records net of partial payments and reversals; integration health (last successful sync and open exceptions). Use exact USD totals only from Inkvoice, do not double count linked projects or orders, and label provider freshness.
- **Storage and backup retention:** Keep all live business records, file versions, settings revisions, vault data and audit history without automatic purge. Permanent deletion needs an explicit owner-approved action with a reason. Daily automatic encrypted backup at 02:00 business time plus a manual backup before upgrades on request; keep 7 daily, 4 weekly and 6 monthly copies; verify integrity weekly; keep the encrypted copy outside the VM and SSD with the recovery key held separately; never prune the last good copy. Keep redacted app, worker and system logs for 30 days with a size cap (512 MiB systemd journal default). Confirmed Stage 8.2 rules for push, vault and application keys still apply.

## Stage 8.3 owner confirmations · 2026-12-25

The owner confirmed all provisional Stage 8.3 choices in this register on 2026-12-25. These choices are now owner policy and remain reversible only by a later owner decision. The confirmation covers the discovery limits and storage rules in the discovery section, the reporting-history ranges and no-reconstruction rules in the reporting history section, and the CSV-in-ZIP exports, handover scope and limits, unaudited previews, metadata-only export audit, unencrypted exports and built-in PDF font and logo choices in the export section below. No runtime feature, schema, migration, dependency, grant, provider, notification, key or host change is made. Installation is separately authorized for the owner to run. Physical print and PDF output, physical mobile sharing and touch checks, physical-device checks, live provider qualification, real OS push and trusted HTTPS remain Stage 10 carryovers.

## Stage 8.3 discovery implementation choices · 2026-12-25

These are the chunk 2 (`0.8.0-dev.8`) implementation choices, owner-confirmed on 2026-12-25. See [Stage 8.3 owner confirmations](#stage-83-owner-confirmations--2026-12-25).

- Personal saved searches are capped at 20 per account, recent items at 12 and bookmarks at 50. Saved searches, recent items and bookmarks are stored only in the signed-in account's `Account.search` JSON column and are not shared business data. Library changes write no business audit events.
- Each stored item is re-resolved before display using current visibility. Stale bookmarks return `available: false`, no URL and a plain reason; recent items that no longer resolve are dropped; merged customer bookmarks resolve to the surviving customer. Archived records stay visible with a state label; restricted records stay visibly marked.
- `POST /api/search` filter defaults keep existing behavior: archived and restricted records are included and clearly marked, and an empty query needs a category, state or customer filter. Search queries stay out of URLs and browser storage. File and form search remains metadata only.
- The owner confirmed these limits and storage rules on 2026-12-25. Physical touch-device verification of the Search screen remains a Stage 10 carryover.

## Stage 8.3 reporting history implementation choices · 2026-12-25

These are the chunk 3 (`0.8.0-dev.9`) implementation choices, owner-confirmed on 2026-12-25. See [Stage 8.3 owner confirmations](#stage-83-owner-confirmations--2026-12-25).

- Historical reporting defaults to the 30 days ending on the current business date and accepts explicit business-date ranges up to 366 inclusive days. Bad dates, reversed ranges and longer ranges return 400. The range boundary uses the active business timezone.
- Internal historical views do not reconstruct point-in-time snapshots where the source has no saved history. They show records created in range by timestamp, safe business events from the foundation ledger and task creation/completion/escalation timestamps, and they state this limitation plainly.
- Financial history uses saved provider observations only for currently valid active links created before range end. It takes the latest saved observation on or before range end per link and applies the current report exclusions; it never adds older snapshots together and never calls a provider. Historical integration views show saved observation counts in range and current provider status separately; past configuration is not reconstructed.
- Internal report printing is a browser print layout with print-only measurement definitions. It does not create PDF or export files; branded searchable PDFs and exports remain chunk 4. Physical print, page-break and PDF output checks remain unverified until owner/Stage 10 review.
- The owner confirmed these presentation rules and limits on 2026-12-25. Physical print and PDF output remain Stage 10 carryovers.

## Stage 8.3 export implementation choices · 2026-12-25

These are the chunk 4 (`0.8.0-dev.10`) implementation choices, owner-confirmed on 2026-12-25. See [Stage 8.3 owner confirmations](#stage-83-owner-confirmations--2026-12-25).

- Internal reporting exports offer PDF, CSV spreadsheet files in a ZIP, machine-readable JSON and a full ZIP package. CSV stands in for binary XLSX. The internal export covers current metrics and an optional bounded historical range; it does not accept a customer scope.
- Customer handover archives include current revisions of active, non-folder, non-portrait Files linked directly to the selected customer, with a README notice and SHA-256 manifest. Packages are limited to 500 files and 128 MiB. Archived/recycled files, prior revisions, unlinked files, file notes, audit history, financial/provider data and recovery backups are excluded. Missing or corrupt files fail closed. The archive is prepared internally for review before disclosure and is not a full customer export or automatic delivery.
- Recovery backups stay in the separate backup and recovery process. Reporting exports list recovery as unavailable and never create or download a recovery backup.
- Previews are read-only and are not audited. Each successful download appends one metadata-only foundation Audit event with actor, optional customer FK, scope, format, range, counts and size. It writes no Business event and stores no customer names, file names, labels or secrets. Central Audit Explorer visibility remains Stage 9 work.
- Exports are not encrypted and use no live provider calls. PDFs use built-in searchable Helvetica text with the current business display name and accent; logo bytes are not embedded. The owner confirmed these export choices on 2026-12-25. Physical printing, physical PDF output and physical mobile sharing remain Stage 10 carryovers.

## Stage 8.3 closeout verification · 2026-12-25

Chunk 5 adds no product policy or schema. It applies the existing no-store API and static-shell-only cache rules to reports, exports and search, keeps Content-Security-Policy and `no-store` on early request-size rejections, and adds secret-exclusion and accessibility regression checks. The owner confirmed the Stage 8.3 discovery, reporting history and export choices on 2026-12-25. Installation is separately authorized for the owner to run. The owner installed `0.8.0-dev.11` from `fb5e8ed9c107a7a651277adc8179bf156dc7bf89` on 2026-12-25; bounded post-install checks are recorded in the development handoff. Physical print and PDF output, physical-device checks, live provider qualification, real push and trusted HTTPS remain Stage 10 or owner items.

## Stage 8.4 credential vault implementation choices · 2026-12-25

Provisional choices for owner confirmation. They implement the Stage 8.4 roadmap and security boundaries without new product policy outside them. The owner asked to finish Stage 8 for audit on 2026-12-25.

- **Encryption and key:** The credential vault uses the preserved 32-byte `/etc/jasper-one/vault.key` through the systemd credential directory with a distinct AES-256-GCM envelope version `v1` and authenticated context binding the entry UUID, entry version and key version (1). No new key file, installer change, automatic rotation or key escrow is added. Missing, invalid or unsupported keys fail closed with 503; wrong keys and tampered ciphertext fail closed with 422. Recovery keeps using the existing key backup procedure.
- **Fields and masked billing:** Fixed categories `Account`, `Network`, `Service`, `Billing` and `Other`; allowlisted field kinds `username`, `password`, `secret`, `url`, `note` and `billing`; up to 20 fields per entry; limits 120-character title, 60-character label, 2000-character value and a 64 KiB request body; list returns up to 500 entries. Billing references must contain at most four digits and a mask character (`•`, `*`, `#`) or the word "ending"; they are stored, shown and revealed only in masked form. Full card and bank numbers are rejected.
- **Links and metadata:** Every entry needs one customer. Site, project and equipment links are optional and must belong to that customer. Customer, site, project, equipment, expiry date, archive state, version and key version are stored as protected plain metadata for ownership, reminders and concurrency. Title, category, field labels and values live only in the encrypted envelope. There is no hard delete; archive and restore retain data and history.
- **Reauthentication and roles:** Either active operating role may use the vault after confirming the current password. The grant lasts 180 seconds for that actor's session; five failures in ten minutes return 429; explicit lock, session end, account revocation and password change clear the grant. Reveal and copy return one field at a time and are audited. Billing reveal returns only the masked reference. No vault data is added to search, suggestions, activity, notifications, reports or exports; the exemption is documented.
- **Expiry reminders (chunk 3):** One 30-day advance reminder and one expired notice per entry and expiry date, Standard priority, sent to active operating accounts through the existing notification pass. Subjects contain only the customer name and expiry date; titles, categories, labels and values never enter notifications. Personal reminder category and push settings keep push off by default.

## Stage 8 final owner approval · 2026-12-27

Supersedes the December 25 provisional vault decisions. Keep Account, Network, Service, Billing and Other, masked billing references only, a fixed 30-minute unlock and one reminder within 30 days plus one after expiry. Limit access and reminders to the Administrator and individually authorized Power Users. Retain synthetic testing only until independent recovery and device qualification. [Closeout record](STAGE-8-FINAL.md). Stage 9 requires separate authorization.

### Stage 9.1 · System details and global audit

Read cached local evidence, queue bounded checks and inspect the private ledger. No provider actions or automatic cleanup. See [implementation assumptions](STAGE-9-TRACKING.md).

### Stage 9.2 · Guided maintenance

Only a bounded PostgreSQL retest is authorized. Review dependencies against offline owner-approved evidence. No install, restart or data reset is exposed. See [implementation assumptions](STAGE-9-TRACKING.md).

### Stage 9.3 · Backup and recovery

Use the workflow timer for daily requests. An independently configured repository is required. Keep restore isolated, with no automatic live changes. See [implementation assumptions](STAGE-9-TRACKING.md).

### Stage 9.4 · Development Center and release verification

Keep published, installed and running evidence separate. Install only a pinned source with the owner-run installer and preserve interruption checkpoints. See [implementation assumptions](STAGE-9-TRACKING.md).

### Stage 9 · Storage verification hotfix

Verify the private branding directory and every archived logo hash. Permit a pinned forward repair of the interrupted dev.4 migrated checkpoint. Keep writes paused until verification passes. See [implementation assumptions](STAGE-9-TRACKING.md).

### Stage 9 · Admin navigation and integration health

Align Admin links and show dated connection health from existing local evidence. No change to provider schedules or backup destinations. See [implementation assumptions](STAGE-9-TRACKING.md).

### Stage 9 · Backup destinations and installer readiness

Prepare mounted or SFTP storage, verify repository identity and explicitly enable daily encrypted backups. Destination snapshots and deletion protection remain optional. Print the verified HTTPS address after startup. See [implementation assumptions](STAGE-9-TRACKING.md).

### Stage 9 · Adaptive workspaces

Center each workspace beside navigation and size it to its task. Compact required alerts, pair Search with its library, group workflow controls, and keep project photos while reducing placeholder art. No schema or permission changes. See [implementation assumptions](STAGE-9-TRACKING.md).

### Stage 10 · Qualification through a candidate

The owner authorized all five qualification increments through a private release candidate. Installation, adoption of real records, provider activation and public distribution remain separate. The owner declined a recovery rehearsal. Do not infer recovery success. Keep destination snapshots and deletion protection optional.

Hold final acceptance for the physical workflow review and remaining external and host evidence in [the ledger](STAGE-10.md). Preserve the present project and service lifecycles and ticket-linked orders while confirming the outstanding O03 terms. Keep O06 preview hosting unprovisioned. A local preview request cannot be described as a public deployment.


## 1.0.0 · Independent backup during activation

The owner made independent backup a recommendation. When a current transfer cannot be confirmed, show one red risk warning during activation. The protected Administrator may cancel or explicitly accept the risk. Write acceptance and activation together. Do not repeat the activation warning after success or suppress operational reports of failed backups. No restoration rehearsal is required.

The owner authorized private stable publication and integration into main. Live provider qualification, privileged installation, recovery verification and physical device testing are separate from publication.

## 1.0.3 · Independent provider destinations

The owner requested per-installation provider addresses with credential setup blocked by default. This supersedes the Stage 7 fixed sites. Store separate exact hosts in append-only network revisions. Never infer a provider from the app hostname or from a submitted token. Keep the provider and path restrictions at the transport boundary. Scope new account identities by service host. Use the legacy identity namespace only for a matching previously verified site approved on upgrade.

## 2026-12-29 · 1.2 payment evidence

The owner explicitly deferred only cash-based results unsupported by the authorized Inkvoice evidence. Keep dated collections, contribution, margin, hourly earnings and operating results unavailable wherever the source cannot support them. Preserve verified undated applications, reviewed assignments, costs, hours, mileage and the original Reporting Center observations. This does not authorize expanded access, backfill, posting synthetic receipts or using observation time as a cash date.

## 1.4.0 · Visual Identity & Interaction

Keep the existing local dependency set. Motion provides shared selection and springs. Radix Slot preserves native links. The native dialog provides top-layer photo viewing. Lucide supplies decorative destination glyphs with independent text. The custom launcher uses the Magic UI dock idea of pointer-distance lift on the visual child. Personal appearance follows the existing account service and native radios, inspired by React Toggle Dark Mode. No copied demo media or third-party network calls.

The current file collector synchronously captures drag entries, drains batched directory reads and keeps one digest and revision path. React Dropzone would still require those adapters. The existing search service owns ranking, scope and pagination. A second cmdk filter could reorder authorized results. CSS and the Web Animations API cover the few local effects beyond Motion, so Anime.js has no separate role. A three-row native bar comparison with table, keyboard and focus supports the real report data. ECharts, Recharts or a separate SVG hit-testing layer would add another model for the same three targets. Reconsider modular chart libraries if a full series or multi-axis inspection becomes necessary.

The release adds no dependency or third-party asset. The existing license inventory remains applicable. Account preferences reuse the version-checked dashboard field. The project checklist endpoint uses the existing transaction, lock, evidence gates and history writer. It accepts a boolean vector for the exact version and ignores no extra fields. Browser state never establishes authoritative completion.

## Customer Intelligence · 1.5

Maintain customer-specific responsibility and location assignments. Use the existing customer file link and audited site version for coverage. Resolve current source facts on demand. Separate customer financial evidence from operational projections before querying it. Preserve eligibility floors and withhold unsupported cash metrics.

### Customer Intelligence follow-through

Use bounded reads from operational history instead of a second store of customer content. Explicitly distinguish the time an event was recorded from the time a provider was checked. Separate responsibility-based guidance from named-person references and exclude inherited pins until reviewed. Search and Overview use one shortcut catalog with separate selections.
