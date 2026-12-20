# Integration boundaries and contracts

See [local setup and verified public references](modules/INTEGRATION-SETUP.md). Development build 0.7.0-dev.4 adds opt-in read-only Gmail checks for an isolated mailbox. See [direct evidence qualification](STAGE-7-DIRECT.md). Development build 0.7.0-dev.5 adds [opt-in read-only checks for explicitly linked fictional records](STAGE-7-LINKS.md). Development build 0.7.0-dev.6 adds opt-in discovery and automatic opportunity matching. Inkvoice can expire overdue quotes when the list is requested.

Use independent adapters, validated payloads, explicit credentials/scopes, documented source-of-truth, versioned mapping and durable inbox/outbox. Verify actual deployed API versions, webhook signatures/authentication, pagination, rate limits and contract behavior against authorized sandbox/test targets. No guessing API fields, production browsing, cross-service writes or historical imports as a discovery shortcut. Always enforce environment isolation, idempotency and safe reconciliation; keep redacted error details and review queues. No Twenty interaction even to reuse its worker.

## Inkvoice — required

Authoritative quotes, invoices and payments. Sync eligible records and archived representations, customer/project associations and payment/balance states. Handle partial payments, reversals/voids, duplicates, missing relationships and delayed/out-of-order events. PayPal is indirect through Inkvoice only. Do not create a parallel payment engine. Approved operational workflows may initiate explicitly authorized external actions only after actual API support is confirmed. No native bookkeeping subsystem.

## DocuSeal — required

Authoritative execution/signature state. Ingest eligible submissions and execution status, archive completed agreements, maintain original IDs and links, track coverage metadata and workflow triggers. Handle declined/expired/completed states based on actual provider contract. No native signatures, customer portal or auto-renewal.

## Production eligibility — mandatory for Inkvoice and DocuSeal

Setup Mode keeps ingestion/writes disabled. Owner explicitly activates after readiness review; record immutable activation cutoff in UTC. Only external records created at or after activation are eligible (exact inclusive boundary: use creation timestamp >= activation instant; verify source precision before enabling). An update to an old item never makes it eligible. Never enumerate/backfill old records for matching. Use supported creation-time filtering or scoped events; if the provider cannot guarantee the cutoff, keep adapter disabled and report blocker. Missing/untrusted creation time or uncertain linkage: quarantine for review without accepting historical record as business data. Do not silently match/create customers. Restoration preserves cutoff, identities, mappings, event history and audit; pause integrations until owner-approved reconciliation. Replays and duplicate events must not create duplicate records or financial actions.

## Gmail — approved

Full two-way communications within authorized Jasper business mailbox: threads, sent/received messages, drafts, attachments, read/unread, stars, labels, archive/trash and appropriate message actions. Sync in both directions with stable Gmail IDs, thread history, reliable matching, manual assignment/correction, unmatched incoming/outgoing queue and configurable ignore sender/recipient rules. Ordinary unknown senders remain unmatched. Verified qualifying website forms may create Prospects under D07. Client reassignment stays manual. Use least-privilege OAuth with encrypted tokens, incremental sync, recovery, health and audit. Mail history scope differs from Inkvoice/DocuSeal cutoff; do not import live mail into development. Confirm production mail sync window and permissions before activation. Do not add standalone SMTP. Content intelligence/AI deferred; provide safe hooks, not AI processing.

### Public service intake

URL: `https://jasperitfl.com/service`. Website remains a separate deployment; form sends structured mail to Jasper IT Gmail, not Jasper One API. No authenticated portal. Approved fields cover identity/contact, existing-customer status, category, title/description, onset, impact, service method/location, availability/deadline, optional attachments, sensitive-data warning and acknowledgment that submitting does not authorize work. Existing website styling/navigation and anti-abuse controls should remain intact.

Prior planning records the contract as subject `[Service Request] <title>`, customer Reply-To, server-generated UUID, schema v1 and `service-request.json` attachment. Verify exact deployed contract, JSON keys/types and attachment limits against the authorized website implementation before enabling parser; do not assume the earlier deployment report proves live behavior. Treat email and attachments as untrusted input; validate size/schema, deduplicate UUID and Gmail IDs, quarantine malformed or spoofed intake, never execute content, associate with existing customer only reliably. Review uncertain matches. Verified, qualifying submissions can create a Prospect and a ticket or opportunity under [the routing plan](STAGE-7.md). Preserve source mail and audit history. General website contact forms also remain Gmail-only.

## GitHub — required for Jasper One itself

Private repository, versioned source, pinned dependencies, repeatable installation, changelog and release artifacts. No per-customer GitHub API integration; manual repository links on website records only. No production customer data or secrets in commits, Actions logs or artifacts. Production updates initiated by owner, not automatic from main.

## Optional / excluded

Google Calendar and Cloudflare integrations were discussed as optional; no blanket authorization to implement or alter DNS/access. Temporary non-WordPress preview provisioning is required but its mechanism must be reviewed separately. Owner manages external network/IdP/routing. No Google Business Profile, Search Console, Google Analytics, Meta/social, standalone SMTP, S3, OpenAI, direct PayPal, UniFi or Twenty integration.
