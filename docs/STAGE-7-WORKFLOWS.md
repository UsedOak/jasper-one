# Stage 7 · Project execution and correspondence · 0.7.0-dev.17

## What the operator sees

Expand **Billing & agreements** on an opportunity. The progress summary follows the linked quote, DocuSeal agreement and designated deposit invoice. A generic invoice, balance invoice or service coverage is excluded. Multiple documents keep their separate statuses. **Tracking only** means that the records are monitored and have no authority to start work. The open panel refreshes every 30 seconds. Check the individual records for payment details, signer counts and review reasons.

## Synthetic project execution

Use a planning project created by a reusable synthetic kickoff with current evidence, only its kickoff signal and no skipped or cancelled tasks. Installation leaves enrollment off. The older JO7-02 trial stays separate. No need to repeat a successful kickoff.

1. Open the project overview and select **Enable automated execution**. Review the project, enter a reason and confirm. This enrolls the project permanently for this rehearsal. Jasper One controls the stage and protects the approved scope. Add delivery milestones and checklist items before finishing work.
2. Start a task. Expect **In progress**. Try **Open change request** and **Await approval** with separate reasons. Both pause task edits. Resolve the change and check that the project stays **On hold** until you record approval too. Existing deadlines remain in place. Workflows shows overdue and waiting counts and the next three deadlines per project.
3. Complete tasks in prerequisite order, tick each checklist item and enter actual dates for all current milestones. Expect **In review**. Any return to delivery or a hold resets the review start time. Local approval cannot satisfy provider acceptance.
4. Only in the development providers, use the original synchronized customer and signer. For a USD 800 quote with USD 200 deposited, create one USD 600 Inkvoice invoice after kickoff with one line named exactly `<opportunity name> [Balance]`. Simulate partial payment first. A fully prepaid quote needs no balance invoice. Create one DocuSeal submission named `Project Acceptance - <opportunity name>` and simulate signing after review starts. Use reserved test addresses, no outgoing mail and no real transaction.
5. Verify the project remains **In review** with a partial balance. Simulate the remaining payment. The shared scheduler requires fresh automatic assignments, distinct payment references and timestamps, the same customer and signer, and separate signed and audit PDFs. Expect **Completed** once. A later change to the verified evidence puts the workflow under review and retains completion history. Restore original evidence and use reviewed recovery in Workflows. A replacement document or payment cannot silently replace the recorded evidence.

The stage and hold flags live in versioned project details. History records the actor and reason. The protected evidence store keeps a separate acceptance archive and closeout fingerprint. This is a development rehearsal only.

## Reusable synthetic kickoff

The installed JO7-02 rehearsal stays enrolled with its original plan. Leave those documents and tasks intact. Use separate synthetic records for the following optional rehearsal in the dedicated development environment.

1. In **Workflows → New kickoff template**, select **Infrastructure**, name it `Test installation`, enter a 25% deposit and set the project plan deadline to 48 hours from Event. Run the simulation, enable the template, enter a reason and confirm. Static and WordPress templates also support the standard scheduler's business days, holiday exclusions and prerequisite timing. Event means the last qualifying time among acceptance, full payment and signing.
2. Use a new test customer with a unique primary address such as `studio16@example.test` and one active contact named `Casey Example` with `casey16@example.test`. Create opportunity `JO7-16 Installation` in New Inquiry. Wait for healthy Inkvoice customer synchronization. Only reserved @example.test customer and signer addresses qualify for this new path.
3. In the development providers, use that synchronized customer for a draft USD 800 quote with one line `JO7-16 Installation` and an unpaid draft USD 200 invoice with one line `JO7-16 Installation [Deposit]`. Use one pending DocuSeal submission titled `Scope of Work - JO7-16 Installation` with the exact contact above. Use isolated test signing only. Do not send mail or charge a card. Provider acceptance of reserved test addresses remains unverified.
4. Wait for **Drafts recorded** under the opportunity's **Billing & agreements**. Choose **Enable synthetic kickoff**, select **Test installation**, give a reason and confirm. Only the latest enabled versions whose percentage matches the deposit rounded half up to cents appear. Changes or disabling later apply to future enrollments. No existing customer is enrolled by installation.
5. Simulate acceptance, signing and one or more distinct payments totaling USD 200. **Workflows → Test project kickoffs** shows the current step. The scheduler needs fresh automatic links, unchanged draft identities and lines, paid status, completion times, a signed PDF and a separate audit PDF. Expect one infrastructure planning project, no website and the original two tasks. A website template instead creates a local reserved test domain. No actual commercial authority, provisioning or outbound notification is issued.

### Recovery

A failed check after kickoff holds unfinished tasks. Restore the original connection, project and evidence. Refresh the affected links as needed. Only equivalent protected facts on the original assignments qualify, including payment identities, signer, timestamps and document revisions. A changed provider timestamp may still require investigation. Review the project from **Workflows**, enter a reason and choose **Confirm and resume**. The server rechecks evidence and task versions under the writer lock. Only unchanged tasks with a recorded automatic hold return to their previous state. Prior manual holds and completed work remain intact. A genuine replacement or unresolved discrepancy stays blocked. There is no override or automatic restart.

## Synthetic kickoff on the installed VM

Historical dev.15 procedure, already confirmed on the VM. Do not repeat. The owner confirmed the JO7-02 provider rehearsal passed on dev.14. Preserve the existing provider documents and payments. After installing dev.15, open **JO7-02 Creative Studio → Opportunities → JO7-02 Static website → Billing & agreements**. Check for the passed result. Choose **Enable synthetic kickoff**, enter a reason such as `Run the JO7-02 synthetic workflow` and select **Confirm synthetic kickoff**. Both business roles can confirm this one opportunity. The action checks the customer version and exact protected provider snapshots under the shared writer lock. It pins the $200 invoice as the test deposit and saves a versioned, job-specific plan. It cannot change global recipes.

On the next scheduler run, verify the following outcomes.

1. The opportunity advances to **Accepted**. The history includes **Agreement Pending**. When starting earlier in an isolated test, a sent quote first advances the opportunity to **Quote Sent**. The accepted quote alone advances it to **Agreement Pending**. Partial payment or missing signatures prevent kickoff.
2. **Synthetic kickoff complete** appears with **Open synthetic website project**. Exactly one planning project exists for the original opportunity. The reserved test name `jo7-02.example.org` is local metadata. No domain registration, hosting purchase, network check or message is requested.
3. Three operator tasks appear on the project. Domain and hosting planning are due at the last qualifying event. The first website preview is due 72 hours later. This uses the original provider timestamps even when activation happens later.
4. Repeated checks preserve the project and tasks. A changed snapshot, lost provider access, stale evidence or mismatched scope holds unfinished tasks. Completed tasks remain closed. Review is required before any restart. Dev.16 adds the reviewed recovery above.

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

## Verification and closeout · 2026-12-23

The owner directed completion of the remaining Stage 7 checks after Stage 7.5. The paused dev.17 walkthrough is covered by the isolated synthetic checks below; no manual device walkthrough is required. These checks use disposable PostgreSQL and mocked provider traffic and do not change JO7-02, JO7-16 or installed provider records.

- `PGPORT=55451 pg_virtualenv -v 18 bash scripts/test-stage7-workflows.sh` — all 28 scenarios passed. They cover enrollment, independent change and approval holds, task, checklist and milestone progression, partial and full balance payments, separate signed project acceptance after review, single completion, evidence-change holds and reviewed recovery with preserved completion history.
- `pg_virtualenv -v 18 bash scripts/verify-access.sh "$PWD" "$PWD/.venv/bin/python"` — runtime role checks passed for both roles, workflows, synthetic billing, discovery, customer sync and audit.
- `pg_virtualenv -v 18 bash scripts/test.sh` — all 198 backend tests passed with no migration drift.
- Chromium and WebKit `integrations.spec.ts` — 8 tests passed in each engine with 28 verified audit entries per run, including the synthetic execution controls, holds, closeout requirements and reviewed recovery.
- Installed `0.7.0-dev.23` is from `main` commit `75baf59`; `/healthz` is ready and `jasper-one` and `jasper-workflows.timer` are active. The test-only closeout change does not alter installed runtime behavior.

The installed development-provider closeout steps require new synthetic balance or acceptance documents in Inkvoice and DocuSeal. They were not repeated for this closeout. Live provider closeout, real provider API behavior and physical-device checks remain unverified and carry to Stage 10 qualification. Stage 7 source scope is complete on `main`. Stage 8 requires separate owner authorization.

## Repeat the synthetic tests

From a compatible checkout with dependencies installed, run

```bash
source .venv/bin/activate
PGPORT=55451 pg_virtualenv -v 18 bash scripts/test-stage7-workflows.sh
```

The disposable PostgreSQL cluster tests both event orders, partial payments, repeated checks, invalidated evidence, concurrent reconciliation, restrictions and correspondence replay. It needs no installed customer records, OAuth grants or external provider access.
