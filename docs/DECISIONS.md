# Decision register

Baseline consolidated 2026-12-15 from project planning and available summaries. Latest explicit owner approval supersedes earlier exploratory proposals. This is a build-guidance baseline, not a verbatim transcript or a claim that all detailed module contracts are recovered. Update this register for every material change with date, rationale, owner approval and affected modules.

## Established

| ID | Decision |
|---|---|
| D01 | Standalone from inception; absolute prohibition on Twenty access/migration/integration or alteration. |
| D02 | Native Linux VM appliance, single local disk/live storage, independent encrypted backups; Ubuntu 26.04.1 LTS development baseline. |
| D03 | Django/DRF/PostgreSQL native backend and React/Vite PWA stack; no Docker requirement. |
| D04 | Private GitHub, reproducible installer/releases, disposable development, clean v1.0 install; owner-only production, revoke Codex access. |
| D05 | Permanent activation cutoff for Inkvoice/DocuSeal; no preactivation records, no backfill, no dev data. Setup Mode and post-restore integration review. |
| D06 | Visual-first DSM/UniFi/POS design, responsive/mobile parity, light/dark themes, blue/slate direction. |
| D07 | Customers central, reliable association only, no automatic customer creation. Full Gmail communication; public service form via Gmail, no portal. |
| D08 | Distinct non-WordPress preview publish/unpublish and WordPress actual-hosting handoff workflows. Manual project repo links; no change scanning. |
| D09 | No customer-network probing, RMM, visual topology editor or automatic deployment; retain versioned configuration backup files. |
| D10 | External QR source; scan/import and associate any supported code; no generation/printing. |
| D11 | Visual files, separate handover/full customer exports, no OCR, antivirus or native editing. |
| D12 | External execution of agreements and billing; internal links, coverage/workflow evaluation, no native accounting/payment/signing. |
| D13 | Numbered GUI workflow cards, audit reasons for overrides, persistent urgent reminders and integration-aware completion. |
| D14 | Internal encrypted vault approved; no customer portal credential subsystem or customer secret intake. No real secrets in dev. |
| D15 | Native PostgreSQL universal search, metadata-only file search, no secrets, responsive PWA, field tools, push. |
| D16 | No time tracking, procurement or hardware resale accounting. No customer-facing installation or service reports. |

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
| O08 | Confirm workflow deadlines, escalations, retention, BI metric catalog, notification defaults, storage/backup retention and recovery destination/key handling. |
| O09 | Confirm production Gmail history window and OAuth scope, optional Google Calendar/Cloudflare implementation if desired, and write authorization policies. |
| O10 | Define explicit owner review/release criteria for comprehensive exports containing third-party secrets; full internal export is distinct from external disclosure. |
| O11 | Reconcile detailed planning not available in this handoff against approved project threads before each module; log any missing/contradictory requirement and proceed only on independent safe work. |

## 2026-12-15 owner review and Stage 2 decisions

The owner approved the foundational design and physically verified mobile formatting for existing features. Preserve the visual language, generous touch targets and both themes. Use adaptive navigation as modules grow. Physical review does not cover later changes. Username comparison and uniqueness must ignore case while passwords remain exact.

O03 customer decisions resolved. Recovered the approved relationship labels Lead, Prospect, Onboarding, Client, Former Client, Archived, Do Not Engage. Owner confirmed permanent CUS- identifiers with at least six digits and manual opportunity stages New Inquiry, Consultation, Scope Development, Quote Sent, Agreement Pending, Accepted, Converted, Lost, Deferred. No automatic transitions or downstream business actions. Project, asset and order enumerations remain open.

## Stage 2 boundaries — 2026-12-15

O03 customer numbering, relationship names and manual opportunity stages are resolved above. Open for review before implementation: duplicate merge survivorship and conflict handling, required business-specific fields beyond identity and stage, automated transitions, follow-up deadlines and restrictions on actions for Archived or Do Not Engage. These statuses currently flag records and never initiate outreach. No contact methods are invoked automatically. Controlled merging remains pending.

## Browser QA — owner decision for 0.2.0-dev.2

The owner selected USD and US English for estimates and dates. This is display formatting only. No exchange rates, amount conversion or billing writes. Follow-ups are calendar dates and must retain their calendar day regardless of the viewer's time zone. The locale and currency are current defaults until Business Settings is implemented.

## Proposed engineering safeguards / delegated implementation details

Modular monolith, transactional inbox/outbox, exact activation inclusive boundary, safe path conventions, CSS component tokens, test matrix, installer structure and staged order are implementation guidance; confirm compatibility and document changes. They do not override business requirements. No optional/future feature becomes v1 scope without owner approval. No automatic customer portal roadmap commitment.


## 2026-12-15 development evidence

O02 development preflight passed. Owner confirmed a full independent VM backup. Verified VM identity, Ubuntu release, Python, PostgreSQL and application stack on the authorized host. Restore not rehearsed. Stage 1 uses development-only self-signed LAN HTTPS on port 8443 with local CLI enrollment. No production routing decision or change to O01. See changelog and development runbook.
