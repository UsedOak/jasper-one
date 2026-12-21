# Stage 7 · Automatic discovery · 0.7.0-dev.10

## Provider ownership

Open **Billing & agreements** on the relevant workspace. Each section has its own discovery status and review control. The provider comes from the authenticated stream. The API verifies the evidence identity, resource kind and permitted purpose when reviewing a candidate and checks the stored binding before subsequent reads.

- **Inkvoice** owns quotes, invoices and payments. Quotes retain the quote purpose. Invoices support ordinary, deposit and balance purposes. Expand Payments under the invoice for individual applied amounts from its last verified snapshot. Missing payment evidence is never treated as zero. Payments cannot be assigned independently or used as agreements.
- **DocuSeal** owns agreement and service coverage submissions. Review unmatched agreements here. A customer or opportunity that also has Inkvoice records does not change a submission's source.

This release requires no migration or relinking. Preserve the existing streams, cutoffs and encrypted history. Existing quote 404 and timestamp warnings require separate evidence as described below.

## Automatic matching

**Inkvoice.** A quote or invoice needs an exact business name and a single line describing one current opportunity by its full name. A unique primary billing email identifies a customer. Jasper can also use the Inkvoice customer ID from a healthy, independently assigned link checked in this same account within 35 minutes. This lets a checked invoice identify a new quote even when the primary email is blank. Automatically linked records cannot establish trust in themselves. Shared emails, conflicting assignments, changed targets or contradictory billing details go to review. Jasper checks up to 500 active snapshots and stops matching on overflow.

**Quote recovery.** A never-checked legacy pointer with no discovery evidence can retire after repeated absence from complete eligible lists. Exactly one independently discovered, successfully checked quote for the same job must appear in the latest list, with a healthy check within 35 minutes. The original binding and audit history survive. A previously verified quote stays available for investigation. No document is edited or deleted at Inkvoice.

**DocuSeal.** Under **Admin → Integrations → DocuSeal → Signer roles**, choose up to 12 distinct comma-separated customer roles. Defaults are Buyer, Customer, Client and Signer. Matching ignores role case and requires exactly one eligible signer with an exact name and unique email matching a current contact or individual. Exclude supplier and staff roles. A name such as **Scope of Work - Site.pdf** can match **Site**. Jasper accepts a recognized document type before or after the full opportunity title with a spaced dash, spaced middle dot or colon and space. A short code alone cannot match a longer title. Competing jobs, missing contacts and uncertain roles remain in review.

**Exceptions.** Discovery revisits pending items after local corrections. Review reasons identify missing or conflicting information. A reviewer can see available DocuSeal file names and select a document type when confirming an exception. The classification persists in the protected link, can be changed later and never grants authority. Use the existing Refresh action after correcting an already linked record with stopped checks.

## Recovering discovery checks

- A [quote detail 404](https://github.com/pigontech/inkvoice/blob/v0.7.1/packages/backend/src/routes/quotes.ts#L144-L150) can mean an unknown ID. During discovery, a complete eligible list missing the original quote now marks it absent. An exact eligible ID requeues a stopped check with fewer than two failures. A different ID remains independent and follows normal matching. No transfer of payment, consent or authority. A persistent 404 after rediscovery still requires investigating access and the detail route. No broad scan runs unless discovery is enabled.
- On 2026-12-20 the approved billing site reported Inkvoice 0.7.1, API level 1 via [public config](https://github.com/pigontech/inkvoice/blob/v0.7.1/packages/backend/src/routes/public.ts#L84-L106). The [release schema](https://github.com/pigontech/inkvoice/blob/v0.7.1/packages/backend/src/database/migrations.ts#L83-L226) uses SQLite datetime('now') in UTC for quote, invoice and payment creation. On timezone-free timestamps Jasper checks the server contract once per read batch without sending an API token to public config. The automatic rule accepts only this release and exact SQLite format. Explicit offsets take precedence. Unknown editions require separate verification. Existing manual confirmations remain effective. Do not manually confirm UTC for the automatic rule. The account's original cutoff is preserved.
- In **Customers → Agreements**, active DocuSeal submissions appear by document type on each page of up to 40 links. The related opportunity, project, ticket or order distinguishes repeated documents. Open the relevant record and choose **Billing & agreements → Set document type** to override the automatic label with a reason or restore Automatic. Title changes arrive at the next successful check. Closed records normally wait 30 minutes. [DocuSeal submission](https://www.docuseal.com/docs/api) name, template name and document names provide title fallbacks. One submission is one entry, including its available file names. Classification uses unambiguous title phrases and SOW/MSA abbreviations for display only. An ambiguous title stays unclassified. An explicit choice persists on that link and takes priority. Only protected metadata is synced here. No file download, signing URL, contract authority or provider write.
- Open Billing & agreements for the full-width review panel. Selecting an unmatched document shows the complete label and the reason after discovery revisits it. Review reasons are protected alongside the document evidence. Correct verified local information in Jasper One. One pending document per scan is reconsidered within the existing read budget. An unchanged external document can then match. No need to edit the provider document or enter IDs.

## Enabling discovery

1. In Admin → Integrations check that the account contains only synthetic data. If automatic sync is already on, leave it on. Otherwise enable it. The original creation cutoff remains permanent for that account. Confirm UTC only if the server's timezone-free SQLite timestamps are known to use UTC.
2. Choose **Start discovery** once per provider. This broadens targeted reads to document lists. [Inkvoice](https://docs.inkvoice.app/api/quotes) can expire overdue drafts and sent quotes during listing. Review that effect before enabling it. No Jasper One request sends, edits, signs or pays a document. Pausing automatic sync also stops discovery. After resuming, start discovery again.
3. The shared timer checks one due document type per provider per run. Inspect the scan times and problems in Integrations. In the relevant opportunity open **Billing & agreements**. Matched records appear automatically and are checked by the existing monitoring jobs. When necessary, each provider’s review button shows eligible exceptions by title for operators. Confirm the customer, job and purpose with a reason. No ID entry. Review is also available on tickets, orders and projects. Unlink preserves history and suppresses automatic reattachment.
4. For JO7-01 keep both drafts unchanged. A template alone is not a [DocuSeal submission](https://www.docuseal.com/docs/api). No sending or signing is needed to test the billing scans. Eligible unmatched documents may appear in review. No operator should need to find identifiers or recreate a draft.

## Development limits and recovery

- Discovery checks the configured account and uses fixed origins. The complete list window is bounded to five pages of 20 per kind including older entries. Unsupported pagination or oversized responses can stop a scan. Older rows are skipped before detail reads or persistence. Untrusted times or shapes produce an Administrator warning. Up to four detail reads per pass including reconsideration. Pending choices age out after ten minutes without refreshed list evidence. Per-kind leases expire after three minutes. Transient failures back off at least two minutes. After two failed attempts or a hard failure, correct the cause and use **Retry discovery**.
- [Automatic matching](#automatic-matching) applies on discovery and on subsequent automatic reads. Scope, signer authority, payment qualification, customer export and work release remain separate. Generic invoices never imply a deposit.
- core.0010 adds scan state and pointers to encrypted evidence. Protected details stay out of global search and activity. The list of available candidates is rebuilt from scans. The former link API remains compatible with dev.5. The UI uses evidence tokens instead of provider keys.
- For recovery pause the affected provider in Administration. Preserve the database, protected evidence, keys and original cutoff. Reinstall the exact tested revision with the development wrapper. Never reset streams or reverse a populated migration to retry discovery. Provider edition, clock conventions, host deployment and owner acceptance require independent verification.

## Installed dev.5 behavior (historical)

The owner retired manual linking. See [automatic association](DECISIONS.md#stage-7--automatic-provider-association--2026-12-20). Do not request IDs or further setup for JO7-01.

1. In **Admin → Integrations**, check the intended development account. Use **Enable automatic sync** separately on Inkvoice and DocuSeal. Existing connections remain off for monitoring until enabled. First enablement establishes the account's development creation cutoff. Pause and resume preserve it. A different provider identity has its own cutoff and cannot inherit links.
2. Only use fictional records created **after enabling** on the appropriate account. A record created in the same second as enablement can be too early when the provider truncates fractional seconds. A later update cannot make an older creation eligible. Leave Inkvoice's UTC option unchecked unless the installation's timestamp convention has been verified. If the provider omits timezone information, the strict default holds the record for review.
3. An Administrator or Power User opens a customer opportunity, project summary, ticket or work order with a customer. Expand **Billing & agreements** and choose **Link provider record**. Confirm the intended record belongs to this customer and scope. Pick quote, deposit invoice, balance invoice, ordinary invoice, agreement or service coverage. Enter only the internal provider record ID and a short reason. Use a lowercase 32-character hexadecimal ID or UUID for Inkvoice and a numeric submission ID for DocuSeal. Never enter a document URL, template ID, account token, invoice number or signing link.
4. The saved link queues its first read. The open panel reloads every 30 seconds and shows reported status, applied USD amount or signer count, last successful check, next due time and recent changes. **Refresh** queues a new read. It cannot bypass an active lease or scheduled backoff. **Unlink** stops future checks and preserves encrypted history. An incorrect assignment needs a reasoned unlink and a new link. No deletion, create, deliver, payment or signature operation is sent to a provider.
5. After a missed notification the next scheduled read picks up current state without Gmail or a webhook. A changed customer, scope revision, restriction, identity, cutoff or timestamp can hold a record for review. Inspect the link and the provider before correcting it. Native provider records remain authoritative. A missing check never means unpaid, unsigned or approved.

## Implementation and limitations

- The existing timer drains workflow deadlines first and checks the two independent provider queues alongside Gmail. Each provider claims up to five due links per invocation and stops starting new reads after 15 seconds or a failed check. An in-flight request may take longer. Open records are due after one minute, selected final states after 30 minutes. These are minimum delays. The timer starts about one minute after the preceding run finishes. Backlog and provider latency can extend the interval.
- An expiring three-minute lease, configuration version and local restrictions are rechecked before applying observed data. An expired worker cannot overwrite a newer lease. One transient retry waits at least two minutes and honors bounded Retry-After. After a second failure, the link needs review. A provider outage preserves the last successful facts and marks them stale. A changed grant during a read prevents commit.
- Account identity is checked before fetching a linked ID. The fixed HTTPS transport rejects redirects and limits JSON responses to 256 KiB. There are no list queries, customer discovery, unsolicited callback endpoints or automatic account imports. Each new link is scoped to the account, resource type, explicit target, customer and purpose. Only one active assignment per provider resource is allowed. A converted project's originating opportunity retains its links. The project provides navigation to that opportunity. Customer merges or changed scope require review before reuse.
- [Inkvoice quotes](https://docs.inkvoice.app/api/quotes) and [invoices](https://docs.inkvoice.app/api/invoices) use a targeted GET. For an invoice, fetch payments and then read the invoice again. Require stable content, matching invoice IDs, eligible creation times, unique payments, USD and agreement with the reported amount paid. Present provider status and applied amounts separately. Do not infer settlement from credits, discounts or titles. Review unsupported shapes. [DocuSeal submissions](https://www.docuseal.com/docs/api) use the self-hosted API prefix. Check the submission and individual submitter creation times. A completed submission with an incomplete party is inconsistent.
- The new core.0009 migration adds link identity, immutable association and scheduling state. Protected inbox entries retain encrypted identifiers, operator reasons and observations. The ledger records link, refresh, review, changed observation and removal. Repeated identical reads refresh the timestamp without duplicating history. The panel shows the latest ten changes on an active link. Identifiers and evidence are deliberately excluded from global search and public activity. Locate them through the searchable parent workspace.
- This increment monitors status. It does not establish authoritative customer acceptance, map signer roles to an approved scope, validate signed files, classify manual payments or verify coverage. No provider observation is fed into work authorization, customer promotion, project conversion or billing. The [isolated website proof](STAGE-7-DIRECT.md) remains separate. Polling cannot recover intermediate transitions that the provider no longer exposes. Automatic discovery, shared allocations and production activation remain disabled.

## Qualification boundary

Synthetic tests exercise fixed-origin reads, duplicate and conflicting assignments, stale workspace and link versions, provider changes without callbacks, partial payments, payment reductions, account mismatch, preactivation rejection, a failed provider alongside a successful one, expired leases, concurrent unlink, scope and customer restrictions, pause and resume, and encrypted audit evidence. Installer verification uses the runtime role and a simulated DocuSeal response in a disposable database. The expected HTTP 409 during Service verification rejects an outdated conversion and preserves one ticket. An unexpected conflict during normal operation still warrants investigation.

Installed edition, API access for individual records, timezone convention, webhook authenticity and licensing remain unverified. No live records or credentials were used in development tests. Do not use real customer records for this walkthrough.

## Verification results · 2026-12-20 UTC

Implementation 96c6e02 passed 160 backend tests in isolated PostgreSQL 18. The populated upgrade and runtime role checks passed. The latter used a synthetic submission with the threaded scheduler, verified completed status and blocked authorization, then unlinked it. The frontend compiled with a bundle-size warning. The full Chromium run passed 51 tests and verified 600 audit entries. Two clean application installation passes succeeded. These broader runs started before the final history and control presentation changes. Fresh builds of the final integration screens passed all six focused cases in Chromium and WebKit, including independent opt-in and link controls at mobile through desktop widths. Browser tests use mocked provider state. Physical devices, installed-provider behavior and host deployment remain unverified at handoff. Ruff, ShellCheck, diff checks and the local secret scan passed on the targeted changes.

## Reproducing the checks

Run from the development checkout with the pinned project tools. The database scripts create independent temporary PostgreSQL clusters. The application installer rehearsal runs in a fresh archive of the staged tree with the project virtual environment active.

```bash
source .venv/bin/activate
pg_virtualenv -v 18 bash scripts/test.sh
pg_virtualenv -v 18 bash scripts/test-service-upgrade.sh
pg_virtualenv -v 18 bash scripts/verify-access.sh "$PWD" "$PWD/.venv/bin/python"
npm --prefix frontend run build
CAPTURE=1 QR_SAMPLE="$PWD/.venv/qa/qr.png" pg_virtualenv -v 18 bash scripts/browser.sh
ruff check backend/core/{provider_sync,test_provider_sync,integrations,connections}.py backend/workflows/management/commands/process_workflows.py
shellcheck scripts/{deploy-refinement,verify-access,test-service-upgrade}.sh
git diff --cached --check
```

Additional local QA commands used the VM harnesses below. The clean harness runs `pg_virtualenv -v 18 bash scripts/clean-application.sh` twice through that script's built-in loop. The two browser harnesses build fresh exports, change the isolated ports to 18445 and 18444 respectively and run `scripts/browser.sh integrations.spec.ts` under pg_virtualenv. WebKit uses the locally installed browser launcher. The scan checks added lines for likely credentials and validates local documentation paths. Logs, generated data and local QA wrappers stay outside Git.

```bash
bash logs/stage7/clean.sh
bash logs/stage7f/chrome.sh
bash logs/stage7f/webkit.sh
python3 logs/stage7/scan.py
```

## JO7-01 · First installed read

Use the installed dev.5 build. No additional application installation is needed for this test. Keep all names and IDs fictional. The application cannot grant work authority from these observations.

1. In Admin → Integrations enable automatic sync for both providers before creating anything. Leave the optional Inkvoice UTC confirmation clear unless verified. Check that both cards show On and an eligibility date. Use the same isolated provider environments as those connected to Jasper One. Leave Gmail alone.
2. In Jasper One create a Business Prospect named **JO7-01 Studio** and a **New Inquiry** opportunity named **JO7-01 Static website** valued at USD 400.
3. In Inkvoice create **JO7-01 Studio** with buyer **Alex Example**. Use buyer@jo7-01.test if required. Save two independent drafts for this customer, one USD 400 quote with one line **JO7-01 Static website** and one USD 200 invoice with one line **JO7-01 Website deposit**. Use quantity 1, zero tax, no discounts, no payments and no delivery. Do not convert the quote.
4. Upload [JO7-01.pdf](fixtures/JO7-01.pdf) ([pinned copy](https://github.com/UsedOak/jasper-one/blob/6bbe8450f2e144835eb316e10c15b6f2b2bd9988/docs/fixtures/JO7-01.pdf), sign in and choose Download raw file if the preview fails) to DocuSeal as a new template. Assign one required signature field to **Buyer** in the upper box and another to **Supplier** in the lower box. Create one pending submission for Alex Example (buyer@jo7-01.test) and Sam Sample (supplier@jo7-01.test). Disable all email, SMS and reminders before creation. If the development instance requires delivery, charges or real addresses, leave the template and report the limitation. Never send or sign for this baseline.

Preserve existing fixtures. No further manual steps. The baseline will resume with discovery.

The two isolated JO7-01 scenarios in core.test_provider_sync use the scheduled reads, encrypted snapshots and website release workflow. They supply synthetic trusted assertions for identity, consent, signer roles, time and archived files only within the tests. A successful installed read still requires separate verification of those facts. The next step after baseline review is to qualify individual status changes, starting with a partial payment in an isolated fixture and a single signer. Do not trigger real delivery, payment, fulfillment or production activity.
