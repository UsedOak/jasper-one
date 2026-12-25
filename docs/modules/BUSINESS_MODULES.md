# Business modules — initial implementation contract

## Customers and relationships

Permanent internal UUID and non-recycled readable customer number (CUS- plus at least six digits), individual/business customer, multiple contacts and service locations, seven approved relationship statuses (see DECISIONS.md for approved labels and manual opportunity stages). Relationship, opportunity, project, invoice and integration states are separate. Immutable audit of changes. Customer workspace with unified activity timeline, sales pipeline/opportunities, attention center, linked files, services, assets, projects, mail, eligible financials/agreements. Apply the approved merge, archive and Do Not Engage controls in CUSTOMERS.md at every new entry point. No automatic customer creation from unknown/ambiguous mail or external records; prompt operator to create/associate, correct links without losing history. Geographic visualization optional, not a gate.

## Website projects

Separate persistent website record from project lifecycle. Track scope, milestones, status, links (manual source repository URL), hosting/domain metadata, ownership, customer-supplied media, deliverables, screenshots/thumbnails, applicable billing/agreements, history and handoff. For non-WordPress: temporary desired subdomain under `jasperitfl.com`, explicit Publish, red Unpublish, customer review by link (no portal), revisions, final payment, deploy permanent hosting, unpublish preview, retain assets. Provisioning design needs owner review; isolate preview artifacts from application and never expose secrets or internal records. For WordPress: develop directly in actual hosting account/live installation initially held by Jasper, review there, transfer account ownership after final payment; track handoff, retain applicable backup/docs. No native hosting management or temporary WordPress publication.

Optional per-site public HTTPS availability checks and manual Test button. Show last check, result, HTTP status and useful latency/TLS information; configurable lightweight cadence; no change detection/content scanning or private/customer network probing. Restrict egress against SSRF including private/link-local/loopback addresses, DNS rebinding, redirects, ports and timeouts. No automatic claims about uptime beyond actual checks.

## Infrastructure projects and equipment

Internal project workspace: network, surveillance, server, workstation, cabling or mixed deployments. Track scope/lifecycle, locations, installation/commissioning dates, photos, internal checklists, structured network details (VLANs, subnets, device locations and port maps as needed), project equipment and service history, document/financial/agreement links. No visual topology editor or live network interrogation. No customer-facing installation report. External service agreement links, not a separate execution system.

Shared asset registry independent of individual projects: stable internal asset ID, customer/ownership history, make/model/serial/MAC, hardware specifications as applicable, installed location, firmware/version, status, purchase/installation dates, warranty terms/expiry with source, photos, service records and related documents. Track effective remaining warranty from dates, distinguish manufacturer/workmanship/service coverage; unknown stays unknown rather than guessed. Record parts/repairs, diagnostics, upgrades and notes without procurement/resale accounting. QR association uses platform-wide mechanism below. Track sold/serviced/customer-owned equipment without inventing hardware charging policy.

Configuration vault: manually upload vendor-native configuration files, associate with deployment and/or assets, preserve versions and notes, firmware/app compatibility metadata, checksum and current marker; no overwrite of history. Encrypt sensitive backups and audit access/download; manual restore using vendor tooling only. Never automatically push configurations or connect to client networks.

## QR associations

Scan/import externally sourced valid QR codes and assign their purpose and target immediately (customer, equipment or supported record). Preserve original payload as opaque identifier, assignment history, duplicate/conflict handling, search and authenticated resolution; never auto-open arbitrary QR URLs or execute payloads. No QR generation/printing/label designer. Shared service across all modules; barcode lookup where supported.

## Service tickets and work orders

Internal tickets are reported requests/issues; work orders are authorized work. Record requester, impact, category, location, equipment/project links, diagnostics, work performed, parts, internal photos/notes, resolution, approvals and financial/coverage links. Public `/service` form sends structured Gmail intake (see integrations). Match existing customer only when reliable; manual review and explicit customer creation otherwise. Intake is not authorization to proceed. Billable work needs approved quote/scope/authorization; authorized work becomes work order; changes require explicit authorization. Completion updates customer/equipment history and workflow for appropriate invoicing. No customer portal, no direct intake-to-app API, no customer-facing PDF service report, no credential capture in intake. Exact lifecycle status enumeration and required fields to validate before coding.

## Files and documents

NAS-like thumbnail/card and compact views, folder/category organization, upload, photo galleries, safe preview for supported images/PDFs, document relationships and metadata, version history, revision notes, archive/recycle bin, expiration tracking, integrity checks and storage visualization. One file can be associated with several related records without byte duplication. Native filesystem plus DB metadata/checksums, coordinated backup. Use safe filenames and MIME validation, protected downloads, sandboxed previews; no antivirus subsystem, OCR/content indexing, native editing or public sharing. Support text configuration revision comparison when safe and applicable. Do not reveal secrets in search/previews/logs.

Exports: separate website/project handover archive with all intended deliverable assets from a single action (no manual hunting); comprehensive customer export including associated information, unredacted communications/attachments, notes, financials, assets, files/versions, audit and metadata. Full-fidelity internal export can include vault data only via explicit privileged encrypted export with re-authentication and audit. Never automatically send an internal export or third-party secrets to customers; owner reviews actual disclosure and obligations separately. Beautiful, functional printable/exportable resources, clear internal vs customer-facing distinction; no forbidden service/installation reports. Organized ZIPs, searchable PDFs for permitted document types and usable machine-readable exports where appropriate.

## Forms and templates

Quick-launch PDF library: categorize, search, favorite, preview, download, print, archive, revision history and change notes. Reuse internal checklists/templates in appropriate workflows. Not a word processor, interactive editor, form builder or signature engine. External signing remains DocuSeal.

## Financial records and agreements

Visual quotes/invoices/payments and document previews linked to customer/project/ticket, balances and historical metrics derived from eligible Inkvoice records. Preserve external identifiers, links, archival copies, sync/reconciliation state and exact USD amounts. Never implement native invoicing/payment/accounting; any external write requires verified contract and approved workflow. DocuSeal executes agreements; archive signed docs and statuses locally; structured non-AI service coverage and renewal dates/notifications, link/evaluate against relevant tickets/orders, audited exceptions with reason, configurable GUI enforcement. Do not invent service contract terms or auto-renew; external agreements remain authoritative. No historical import.

## Workflow, tasks and notifications

Durable sequential auto-activation, parallel groups, GUI-editable order, configurable expected timeframe and escalation rules. Plain-English numbered workflow cards, versioned definitions and preserve execution history; integration-verified milestones. Urgent actions (e.g. invoice after approved quote) persist as banners until verified or deliberately overridden. Every manual override requires written reason and append-only contextual audit. Retries, deduplication, safe recovery; no fake completion or duplicate billing actions.

Manual/automatic tasks associated with records, Action Required dashboard, deadlines, reminders, configurable priority/quiet hours/escalation/privacy, searchable notification center and multi-device PWA push registry. Use sensitive-content-minimized push. Track delivery and read state separately from task completion; integration confirmation before auto-completion, reasoned override. Escalation and retention defaults are owner-confirmed (O08, 2026-12-25; see [decisions](../DECISIONS.md#o08-remaining-confirmations--2026-12-25)).

## Global search and business intelligence

Universal desktop/mobile relational search, Ctrl/Cmd+K, fuzzy names/exact identifiers, filters, saved searches, bookmarks/recent records, QR lookup, links into source records. Native PostgreSQL search, no external engine, every module stays synchronized; exclude secrets and enforce permissions before returning metadata/counts/results. File metadata search only. Dashboards/reporting show accurate customer, pipeline/project/service, financial, warranty, task and integration metrics; define date filters, data provenance and formulas; avoid invented numbers or chart domination. The initial metric catalog and measurement rules are owner-confirmed (O08, 2026-12-25; see [decisions](../DECISIONS.md#o08-remaining-confirmations--2026-12-25)). The `/reports` Reporting center shows those initial metrics from Jasper One records and verified provider snapshots, with source, unit, date basis, business timezone, exclusions and freshness; missing provider data is unavailable, not zero. Exact USD totals come only from linked Inkvoice invoices. Saved searches, recent items, bookmarks, filters and the full Search screen are implemented on source in `0.8.0-dev.8`. Date-range historical views for customers, pipeline, projects, Service, warranties, obligations, financial records and integration health plus internal report print layouts are implemented on source in `0.8.0-dev.9`. Scoped internal exports (searchable PDF, CSV files in ZIP with formula protection, JSON and manifest ZIP), a separate customer handover archive and metadata-only export audit are implemented on source in `0.8.0-dev.10`. Stage 8.3 hardening and closeout is complete on source in `0.8.0-dev.11`, including no-store API headers, static-shell cache checks, secret-exclusion coverage and accessibility regression checks. Recovery backups remain a separate process; installation, physical checks, live qualification and owner acceptance remain open.

## Secure vault and system administration

Internal encrypted customer-linked credential vault with flexible fields and contextual asset/project/site links, masked billing references only (no full card or bank credentials), reveal authentication, auto-lock, masking/copying, permissions, expiration reminders, audit without secret contents, encrypted recovery. No customer accounts, secrets in development, offline secret cache or vault indexing. Separate from service request forms. See security requirements.

System admin: application version/build, service/storage/worker health, integration status and retry/reconciliation queues, backup status/integrity, safe settings and diagnostic tools, update/restore controls with authorization. Development Center exposes actual build history and known/incomplete/fixed/verified status. Owner controls production updates and infrastructure. No arbitrary shell execution in browser.

Business configuration now includes [Workflows](WORKFLOWS.md). All later automation builds on this shared Stage 5 foundation.

## Stage 5.5 shared access

Apply [the account capability table](ACCOUNTS.md) to all business services and future integrations. Both roles operate the business. Platform administration remains separate. No secret material may enter a record projection or export.
