# Stage 7 · Linked provider records · 0.7.0-dev.5

## Walkthrough for the development VM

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
5. On the Jasper One opportunity use Billing & agreements → Link provider record. Set the purposes to Quote, Deposit invoice and Agreement respectively. Enter the quote ID, invoice ID and numeric submission ID in Jasper One. Use **JO7-01 initial read** as the reason. Do not use share links, document numbers or template IDs. If an ID is unavailable, report which one.
6. Report only the displayed states, amounts, signer count or a redacted error. Expected baseline is draft USD 400, draft USD 0 applied of 200 and pending 0 of 2. Leave all three unchanged until the first reads are reviewed. If anything blocks setup, preserve the completed records. Do not recreate them or share account data.

The two isolated JO7-01 scenarios in core.test_provider_sync use the scheduled reads, encrypted snapshots and website release workflow. They supply synthetic trusted assertions for identity, consent, signer roles, time and archived files only within the tests. A successful installed read still requires separate verification of those facts. The next step after baseline review is to qualify individual status changes, starting with a partial payment in an isolated fixture and a single signer. Do not trigger real delivery, payment, fulfillment or production activity.
