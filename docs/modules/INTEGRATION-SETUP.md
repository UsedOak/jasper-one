# Integration setup · 0.7.0-dev.1

## What the Administrator can do

Open **Admin → Integrations**. The development VM accepts local settings for Gmail, Inkvoice and DocuSeal. Use only fictional values for now. The application cannot tell whether an arbitrary token is real. Keep live credentials and customer correspondence out of development. No provider access, OAuth redirects, email sync, webhook registration or external writes occur in this release.

Choose a provider. Enter the full profile, a short reason without credentials, and your current Jasper One password in the application. The server checks the session and password. A saved profile shows a revision and timestamp. **Saved · Unverified** means encrypted storage succeeded. It gives no assurance of provider access. Replacement requires all fields again. Clear removes the current local profile contents, retains change evidence and does not revoke a token at the issuer. Close and reload after an uncertain result. Do not replace unreadable settings. Restore the correct original VM key and reconcile first.

Protected values are excluded from universal search, business events, browser query caches and API responses. The administrative history binds an opaque subject, actor, version, action and protected reason. Each current profile and each change reason uses separate authenticated encryption under the VM vault key with distinct purpose, identity and version bindings. There is no credential reveal endpoint. Backup and recovery must preserve the original key and database. Do not use credentials in URLs, test traces, fixtures or notes.

## Gmail

Prepare a non-production Google Cloud project with the Gmail API enabled, OAuth consent configuration, a web application client ID and secret and a dedicated test mailbox. Plan the [web server flow](https://developers.google.com/identity/protocols/oauth2/web-server) with an exact registered HTTPS redirect URI, server-side state binding and offline access. No redirect route is installed yet. Confirm the canonical origin and callback design before registering a URL. Preserve strict session protection across the callback. Request the [Gmail read-only scope](https://developers.google.com/workspace/gmail/api/auth/scopes) first. Review restricted scope requirements, OAuth audience, history window and additional permissions before enabling any write.

The offline helper extracts added message IDs from [history pages](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.history/list), ignores repeated summary and label-only changes, and removes IDs deleted in the batch. It does not persist cursors. Commit a cursor only after all pages and resulting inbox entries are durable. A stale cursor requires [resynchronization](https://developers.google.com/workspace/gmail/api/guides/sync) within the approved mailbox window. Decoding a [RAW message](https://developers.google.com/workspace/gmail/api/reference/rest/v1/Format) does not prove form provenance. The provisional parser remains limited to disposable harnesses. Verify the authorized website producer before automating any real message.

## Inkvoice

Prepare the HTTPS origin and a separate scoped API bearer token. [Inkvoice integrations](https://docs.inkvoice.app/api/integrations) documents read permissions for quotes, invoices and customers. Confirm provider version, permission availability, payment details and authentication at an approved test instance. Never use an account password or a full-access token for this read path.

The documented polling filter uses update time. It can include earlier records edited after activation. Keep broad polling disabled. Require a proven creation-time filter or an authenticated, narrowly scoped event with trustworthy creation evidence before retrieving any eligible [quote](https://docs.inkvoice.app/api/quotes) or [invoice](https://docs.inkvoice.app/api/invoices). The current helper takes normalized synthetic facts. It does not assume an instance-specific API response shape.

## DocuSeal

Prepare the intended HTTPS origin and a separate test API key. The [API reference](https://www.docuseal.com/docs/api) specifies X-Auth-Token. [Test mode](https://www.docuseal.com/resources/use-test-mode) has separate keys. Verify the actual self-hosted edition, supported routes and webhook authentication before choosing any transport. Check [endpoint availability](https://www.docuseal.com/faq/which-endpoints-are-available-only-with-the-pro-plan) without assuming a paid dependency.

Use a submission's creation time, never notification time or an individual signer's completion time. A submission event identifies a candidate for reconciliation only. Match the customer, agreement and exact order revision and confirm all required signers and the archived document before granting any authority.

## Release boundary

Billing and signature candidates require an authenticated source, trusted creation timestamp at or after activation and reliable association. Unknowns require review. Older records remain ineligible permanently. Only synthetic tests supply these facts today. The next work is the [durable inbox, replay and automation comparison](../STAGE-7.md). Keep live providers disconnected until separately authorized.
