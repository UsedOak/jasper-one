# Stage 7 · Website kickoff and correspondence · 0.7.0-dev.13

## What the operator sees

Expand **Billing & agreements** on an opportunity. The progress summary follows the linked quote, DocuSeal agreement and designated deposit invoice. A generic invoice, balance invoice or service coverage is excluded. Multiple documents keep their separate statuses. **Tracking only** means that the records are monitored and have no authority to start work. The open panel refreshes every 30 seconds. Check the individual records for payment details, signer counts and review reasons.

The installed connections still provide observations only. Only isolated tests currently bind a website scope and issue independent qualifications. Keep the existing synthetic drafts and submissions unchanged. No production activation, delivery, customer promotion or relationship change is part of this increment.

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
