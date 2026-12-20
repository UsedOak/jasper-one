# Stage 7 · Direct evidence qualification · 0.7.0-dev.4

## Baseline and limits

On 2026-12-20 UTC the private [repository](https://github.com/UsedOak/jasper-one) advertised HEAD and main at 3f4d513fc0412d31495c4544185bcb98bf952fd0 (0.6.0-dev.2). Local main tracks origin/main. Local codex/stage-7-integrations had no upstream and was 11 commits ahead at 890c8ad2803ab7a1d9ec9b2e0ec7e67a88a41de5. Only docs/DEVELOPMENT.md changed after the installed source 1e43595a8867738b24784523db89a6ec63edeab0. All 116 tracked backend files matched /opt/jasper-one. The installed frontend matched the preserved dev.3 export. HTTPS served index-C5YAcPev.js and index-BuzztfdV.css and the certificate-verified health endpoint returned ready. The application and timer were active. Version file and installed migration files identify dev.3 through core.0006. The privileged migration table and process environment were not inspected. The deployment wrapper checks migrations and build identity at installation.

The interrupted dev.4 checkout contained 14 modified and four untracked files. Its isolated run logged 143 passing tests and a successful build. Retained scheduling, customer correspondence, direction, matching and audit changes. Removed the draft notification-sender configuration. Dev.4 adds core.0007 and core.0008. Upgrade starts no jobs. The installer retains the workflow timer and supplies the existing encryption key through systemd credentials.

## Evidence by operation

| System | Connection evidence | Record reads and synchronization | Workflow effects | Delivery |
| --- | --- | --- | --- | --- |
| Gmail | Owner reported successful OAuth, manual import, customer link and renewal. Personal Google account with read-only grant | New scheduled checks, pause, thread matches, Sent flags and bounded catch-up tested with fake transport | Customer activity and correspondence. Only verified isolated fixtures exercise business intake | None |
| Inkvoice | Owner reported connection. Account check targets GET /api/v1/auth/me | Targeted quote, invoice and applied payment reads tested offline. Installed version, scopes, precision, revision and acceptance evidence unknown | Isolated website release only | Provider retains native delivery. No Jasper create or send |
| DocuSeal | Owner reported connection. Account check targets GET /api/user | Targeted submission read tested offline. Local API prefix, edition, template access, file retrieval and execution provenance still need verification | Two signer roles and encrypted signed evidence tested with synthetic bytes | No create, invite or send |

No installed provider business request, real mail, service change, credential access, webhook, historical enumeration or production activation was used for these tests. No fictional installed IDs or controlled mailbox were designated for Codex. No new paid dependency. All account attribution, effective times, revision and approved scope evidence in the test are independent synthetic attestations. No installed issuer, ID-link screen or production scheduler for provider records exists yet.

### Contract findings

- [Inkvoice quote](https://docs.inkvoice.app/api/quotes) and [invoice](https://docs.inkvoice.app/api/invoices) details use scoped string IDs. The public [invoice handler](https://github.com/pigontech/inkvoice/blob/8c184aa3c83bde436901de10492bc9181217cba2/packages/backend/src/routes/invoices.ts#L524-L533) and [invoice service](https://github.com/pigontech/inkvoice/blob/8c184aa3c83bde436901de10492bc9181217cba2/packages/backend/src/services/invoice.service.ts#L395-L442) differ from the guide on embedded history. Use the [separate payment route](https://github.com/pigontech/inkvoice/blob/8c184aa3c83bde436901de10492bc9181217cba2/packages/backend/src/routes/invoices.ts#L772-L775) and reread the invoice. Public [payment recalculation](https://github.com/pigontech/inkvoice/blob/8c184aa3c83bde436901de10492bc9181217cba2/packages/backend/src/services/payment.service.ts#L24-L62) updates the parent using second-resolution SQLite time and includes discounts. Deletion recalculates too. A timestamp alone can miss changes. Quote [acceptance](https://github.com/pigontech/inkvoice/blob/8c184aa3c83bde436901de10492bc9181217cba2/packages/backend/src/services/quote.service.ts#L515-L524) alone does not prove customer identity. Reject naive time without verified timezone. Confirm refunds, credits, manual settlement, deletions and revision history on the installed edition.
- The public [outgoing sender](https://github.com/pigontech/inkvoice/blob/8c184aa3c83bde436901de10492bc9181217cba2/packages/backend/src/services/outgoing-webhooks.service.ts#L176-L199) gives no basis to trust unsigned invoice events. Treat invoice.paid and invoice.voided only as possible future prompts. Do not assume acceptance or refund events. Poll linked eligible IDs first. List pagination and updated_since do not prove creation eligibility. PayPal remains behind Inkvoice.
- [DocuSeal API](https://www.docuseal.com/docs/api) distinguishes form.completed from submission.completed. Only a fresh submission read with required parties, approved scope and captured evidence can contribute to release. The synthetic adapter uses numeric submission and signer IDs. Confirm their stability, account, timestamp precision, edition-specific webhook authentication, retry behavior and archive download origins before live use. Verify [self-hosted pricing](https://www.docuseal.com/pricing) separately for reads, callbacks, template access, creation and sending. Do not probe creation since it may send invitations. No paging, template lookup or URL following is enabled.
- [Gmail history](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.history/list) uses opaque non-contiguous numeric cursors and distinct message and thread IDs. The first [message read](https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/get) requests only identity, labels and size fields. Eligible RAW content remains protected. The schedule checks mailbox identity, reuses an encrypted token until near expiry, honors bounded Retry-After and pauses after two transient failures. [Expired history](https://developers.google.com/workspace/gmail/api/guides/sync) pauses with the cursor retained. A permitted initial window and recovery scan must be established before production.
- No discovery path meets the clean-start gate yet. Require a permanent, restored UTC cutoff, trusted creation precision for each related resource and a verified account and environment. Unknown eligibility gets minimal review metadata. Reconcile after restore with approval. No reliance on emails, amounts, customer alone, public links or date-of-update filters.

## Deterministic proof and redacted traces

The synthetic opportunity belongs to a Prospect. No Gmail stream exists in the kickoff test. A USD 400 quote and separate USD 200 deposit use a single encrypted scope binding. The test configures a versioned website workflow. Each successful simulated reconciliation makes the following GET requests through the adapter with exchange mocked.

```text
Inkvoice  /api/v1/quotes/q1
Inkvoice  /api/v1/invoices/i2
Inkvoice  /api/v1/invoices/i2/payments
Inkvoice  /api/v1/invoices/i2
DocuSeal  /api/submissions/33
```

The first poll sees USD 100 and zero tasks. With no callback, the next poll sees USD 200 and both signers, then three tasks appear in dashboard data. The repeated poll preserves one signal and three tasks. Two simultaneous transactions for the same version yield one commit and one stale result requiring a new read. Competing polls use independent PostgreSQL connections. A missing signed file blocks release until the next successful capture. Protected snapshots use authenticated encryption and file hashes. No production PDF validation is implied.

Payment first yields one **Ready to start project** prompt after the final signature. Operator conversion evaluates the existing evidence in the same transaction. Signature first waits for full payment. Domain and hosting are independent high-priority tasks due at activation when required. The preview deadline uses the original eligibility instant plus 72 hours in this fixture and appears overdue after delayed conversion. No customer promotion or spending occurs. Reversal holds unfinished work and preserves completed tasks. Repayment requires review. Wrong IDs, revision, account, currency, signer count, amount, scope, cutoff and missing trust do not release work. The five-minute freshness bound and financial and deadline policies are provisional.

The earlier [experiment](STAGE-7-RESULTS.md) counted 10,000 deliveries per policy, 8,000 repeated message IDs, 100 repeated requests under new IDs, 600 suppressed messages and 1,300 remaining cases. Current routing assigned 100 replies separately, leaving 300 accepted plus 900 review. The other policies left those 100 replies unmatched, giving 100 plus 1,200 and zero plus 1,300. Compare the same case IDs with assigned replies counted separately. No new volume run or real-world efficiency inference. Rejected and failed deliveries, manual touches, time to action, backlog and recovery still need separate measurement.

## Short combined walkthrough

1. In the isolated Service fixtures replay a project inquiry, follow its Prospect and New Inquiry, then open the separate ticket and two scoped draft orders. Verify that unverified work remains blocked. Installed website ingestion stays off.
2. In the kickoff tests inspect the partial deposit, missing signer, missing file, conversion prompt, independent dashboard deadlines and hold after reversal. No installed button can grant synthetic authorization.
3. With an isolated development mailbox only, use [Admin setup](modules/INTEGRATION-SETUP.md), review an unmatched message as Administrator, link it and open the customer's Correspondence tab. Check a matching Sent reply and pause the schedule. Do not enable this on a mailbox receiving genuine correspondence.

## Outstanding

Confirm [owner policies](DECISIONS.md) and obtain authorized fictional examples before installed-provider qualification. Implement environment-bound ID linking, collision and merge review, authenticated callbacks if supported, durable per-provider polling, replay and stale recovery, actual document capture, coverage per work order and post-closure billing review. Keep outbound intent, idempotency and uncertain-result reconciliation gated. Finish Gmail history rebuild, mailbox mutations, search, secure body and attachment handling, drafts, compose, reply, reply-all, forward, labels, stars, archive, trash and authorized delivery. Verify website producer provenance separately for each input. Physical devices, installed missed-event recovery, restore/replay, complete deterministic acceptance and owner review remain open.

## Reproduction

Implementation commit 300f14177ebe16b94c2eef4703455b316318efc6. The subsequent documentation commit is the release export. Use the project virtual environment and disposable PostgreSQL 18 clusters. Commands used from the checkout included the following.

```bash
source .venv/bin/activate
pg_virtualenv -v 18 bash scripts/test.sh
pg_virtualenv -v 18 bash scripts/test-service-upgrade.sh
pg_virtualenv -v 18 bash scripts/verify-access.sh "$PWD" "$PWD/.venv/bin/python"
npm --prefix frontend run build
CAPTURE=1 QR_SAMPLE="$PWD/.venv/qa/qr.png" pg_virtualenv -v 18 bash scripts/browser.sh
shellcheck scripts/{deploy-refinement,test-service-upgrade}.sh
ruff check backend/core/{provider_reads,kickoff,test_kickoff,connections,mail_sync,inbox,integrations,test_mail_sync,correspondence,test_connections,provider_contracts}.py
git diff --cached --check
```

152 backend tests passed including migration consistency. Upgrade with populated dev.3 profile, mail and checkpoint passed with the schedule off. Runtime roles passed. Frontend compilation passed with a bundle size warning. Chromium passed 50 tests with 598 audit entries verified. The local WebKit harness passed four integration cases with 19 audit entries. The clean staged export passed two isolated application install passes. Both browser and clean runs preceded final backend scheduling and scope guard refinements. After switching the message metadata request to explicit response fields, 26 targeted tests passed. No physical device, installed provider session or host installation is included.

Local harnesses ran as follows. The focused script uses the same setup as scripts/test.sh with test labels core.test_kickoff core.test_mail_sync core.test_connections. The clean script runs pg_virtualenv -v 18 bash scripts/clean-application.sh in an isolated staged export. WebKit uses the browser script with integrations.spec.ts and a separate test port and browser configuration. Local harnesses and logs stay outside Git.

```bash
pg_virtualenv -v 18 bash logs/stage7e/focused.sh
bash logs/stage7/clean.sh
bash logs/stage7/webkit.sh
python3 logs/stage7/scan.py
```
