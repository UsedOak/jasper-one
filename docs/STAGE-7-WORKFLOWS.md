# Stage 7 · Website kickoff and correspondence · 0.7.0-dev.15

## What the operator sees

Expand **Billing & agreements** on an opportunity. The progress summary follows the linked quote, DocuSeal agreement and designated deposit invoice. A generic invoice, balance invoice or service coverage is excluded. Multiple documents keep their separate statuses. **Tracking only** means that the records are monitored and have no authority to start work. The open panel refreshes every 30 seconds. Check the individual records for payment details, signer counts and review reasons.

## Synthetic kickoff on the installed VM

The owner confirmed the JO7-02 provider rehearsal passed on dev.14. Preserve the existing provider documents and payments. After installing dev.15, open **JO7-02 Creative Studio → Opportunities → JO7-02 Static website → Billing & agreements**. Check for the passed result. Choose **Enable synthetic kickoff**, enter a reason such as `Run the JO7-02 synthetic workflow` and select **Confirm synthetic kickoff**. Both business roles can confirm this one opportunity. The action checks the customer version and exact protected provider snapshots under the shared writer lock. It pins the $200 invoice as the test deposit and saves a versioned, job-specific plan. It cannot change global recipes.

On the next scheduler run, verify the following outcomes.

1. The opportunity advances to **Accepted**. The history includes **Agreement Pending**. When starting earlier in an isolated test, a sent quote first advances the opportunity to **Quote Sent**. The accepted quote alone advances it to **Agreement Pending**. Partial payment or missing signatures prevent kickoff.
2. **Synthetic kickoff complete** appears with **Open synthetic website project**. Exactly one planning project exists for the original opportunity. The reserved test name `jo7-02.example.org` is local metadata. No domain registration, hosting purchase, network check or message is requested.
3. Three operator tasks appear on the project. Domain and hosting planning are due at the last qualifying event. The first website preview is due 72 hours later. This uses the original provider timestamps even when activation happens later.
4. Repeated checks preserve the project and tasks. A changed snapshot, lost provider access, stale evidence or mismatched scope holds unfinished tasks. Completed tasks remain closed. Review is required before any restart. No automatic restart or override is implemented for this single-use trial.

The enabled pilot uses the shared timer, protected gate binding, project service, scheduler and audit history. Creation and initial tasks commit together. The synthetic signal and plan are isolated from global project automations. Provider status never issues an operational qualification. The test treats staff acceptance as simulated approval. A customer-approved production scope, acceptance provenance and commercial authorization remain open.

If no activation control appears, check the test customer and exact opportunity, active connections, current evidence, stage and existing project or website conflicts. Do not replace records to clear a hold. The following dev.14 checklist describes the original fixture for isolated replay only.

## JO7-02 live provider rehearsal

Use the installed development accounts only. Leave outbound delivery, real money, reminders and automatic receipts out of the test. Keep the existing Taylor Example submission pending until step 4. Never share its link.

1. In Inkvoice select **JO7-02 Creative Studio** (jo7-02@example.com). Create a **$400 quote** and an independent **$200 invoice**, both USD drafts. Each needs one item, quantity 1, description exactly `JO7-02 Static website`, no tax or discount. Use the existing customer and keep the quote separate from the invoice.
2. In Jasper One expand **Opportunities → JO7-02 Static website → Billing & agreements**. Wait for **Drafts recorded**. In the [Inkvoice quote view](https://github.com/pigontech/inkvoice/blob/v0.7.1/packages/frontend/src/pages/QuoteView.tsx#L380-L435) choose **Accept** and confirm. If hidden, **… → Publish** enables a public link for this synthetic quote. Leave it unshared and avoid **Send** and **Convert to invoice**. Wait for **Quote accepted**.
3. In the [invoice view](https://github.com/pigontech/inkvoice/blob/v0.7.1/packages/frontend/src/pages/InvoiceView.tsx#L408-L436) use **Mark sent** without sending email. Select **Record payment → Other** for **$100** with reference `JO7-02-A`. Avoid **Mark paid**. Wait for **$100 recorded**.
4. In DocuSeal use the existing **Scope of Work - JO7-02 Static Website** submission for **Taylor Example** (taylor.jo7-02@example.com). Open the recipient's copy link privately and sign as the fictional signer. Wait for **Signed PDF and audit PDF archived**.
5. Record a second separate manual **$100** payment on that same invoice using **Other** and reference `JO7-02-B`. Look for **Kickoff rehearsal passed**. Report the first stalled checkpoint and visible message if the result differs. Do not unlink or recreate the fixtures.

The scheduled reader uses the sole automatic quote, invoice and submission on this test job. It checks the managed billing identity and single named contact, locks the provider keys, link identities, creation times, item revisions, amounts, title and signer, then remembers the first payment ID and creation time. Reads expire after five minutes. Missing, replaced, changed or duplicate links stop the pass. The encrypted checkpoint history remains outside general search and user-editable correspondence. Replaying the same snapshots preserves one result. The fixture is single-use.

[Inkvoice acceptance](https://github.com/pigontech/inkvoice/blob/v0.7.1/packages/backend/src/routes/quotes.ts#L280-L289) is available to staff. This rehearsal uses the accepted revision's update time, payment creation times and the [DocuSeal submission](https://www.docuseal.com/docs/api) completion time. It simulates customer approval and the invoice's deposit designation only inside the pure kickoff assessment. Provider times and staff actions cannot establish contractual authority. No qualification, conversion, project, task or relationship change follows.

The worker fetches a single signed PDF and the audit PDF from the configured DocuSeal HTTPS host via file routes only, without API credentials or redirects. Each must be at most 8 MiB and pass the isolated first-page renderer. A second submission read checks identity and completion before encrypted storage with separate SHA-256 hashes. A changed completed submission requires review. This verifies retrieval and local file integrity. Independent signature validation, audit interpretation and real acceptance provenance remain open.

## Scheduled behavior for a verified website scope

After the provider workers finish, process_workflows checks up to 12 website scopes in order of oldest observation. Each reconciliation uses the shared writer lock. The two configured streams must belong to the authorized operator and match the original accounts. The links must still identify the approved customer, opportunity and designated resources. Closed records on bound opportunities are scheduled every minute. The oldest required successful read determines freshness. Every read must be within five minutes.

| Evidence | Outcome |
| --- | --- |
| Quote Sent, exact approved revision and verified customer acceptance | Record the opportunity transition to Agreement Pending. |
| Partial payment or incomplete signatures | Keep the outstanding requirement visible and withhold release. |
| Accepted quote, verified payment allocations covering the exact deposit, all required signers, signed document and audit evidence | Move Agreement Pending to Accepted. Report Ready to start project until the operator confirms the project and site. |
| Matching project, scope, platform and enabled website release recipe | Issue one verified release and create its operator tasks. Neither a conversion nor a recipe is guessed. |
| Payment reduction, invalidated signatures, changed evidence, missing link, disabled connection or stale check | Hold unfinished release tasks for review. Preserve completed tasks. Recovery does not automatically restart held work. |

The synthetic recipe creates domain and hosting actions if needed and schedules the first preview 72 hours after contractual eligibility. The amounts and timing are fixture inputs. Review production rules independently. Existing verified signals, website bindings, provider receipts and protected workflow history remain outside general search.

## Authority boundary

The encrypted Qualification entry is internal. Its stream, gate, purpose and exact immutable snapshot must match. A provider refresh that changes the snapshot invalidates previous evidence. The verifier supplies effective times, authorized scope, acceptance provenance, allocation eligibility, required signer identities and signed artifacts independently of the displayed provider state. There is no public evidence submission endpoint. The test issuer lives only in the test suite. Before live use, qualify actual acceptance provenance, the designated deposit and manual payments, document capture and signature audit, project scope and the release recipe. See [direct evidence](STAGE-7-DIRECT.md).

Gmail runs independently through the existing opt-in scheduler. Once a conversation is confirmed, subsequent eligible inbox and sent messages from the same unique participant are associated with the customer. Unmatched or conflicting correspondence stays in review. Mail cannot supply financial or signature evidence.

## Repeat the synthetic tests

From a compatible checkout with dependencies installed, run

```bash
source .venv/bin/activate
PGPORT=55451 pg_virtualenv -v 18 bash scripts/test-stage7-workflows.sh
```

The disposable PostgreSQL cluster tests both event orders, partial payments, repeated checks, invalidated evidence, concurrent reconciliation, restrictions and correspondence replay. It needs no installed customer records, OAuth grants or external provider access.
