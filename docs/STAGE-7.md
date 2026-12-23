# Stage 7 · Integrations and automation qualification

## Current status · 2026-12-23

Stage 7 source scope is complete on `main` and installed as `0.7.0-dev.23`. See [project execution and verification](STAGE-7-WORKFLOWS.md#verification-and-closeout--2026-12-23), [provider linking](STAGE-7-LINKS.md) and [direct evidence](STAGE-7-DIRECT.md). Live installed-provider closeout, complete mailbox operations, production activation and physical-device checks remain separate unverified gates; live provider qualification and physical-device checks carry to Stage 10. Stage 8 requires separate owner authorization.

On December 19, 2026 the owner authorized preparation and confirmed Gmail, Inkvoice and DocuSeal. The first increment includes [Administrator setup](modules/INTEGRATION-SETUP.md), encrypted write-only storage and offline contract tests. External access, activation and writes have separate gates. The owner later authorized [manual development connections](modules/INTEGRATION-SETUP.md). Leave all connections off until the owner initiates setup. Preserve the [integration contract](INTEGRATIONS.md) and [Service decisions](DECISIONS.md).

## Current direction

[Dev.5](STAGE-7-LINKS.md) adds explicit record linking and read-only monitoring. Confirm the installed provider contracts with fictional records before connecting the observed facts to authority decisions.

The [direct evidence increment](STAGE-7-DIRECT.md) supersedes the initial delivery order below. Prioritize independent provider evidence and a Gmail-disabled website kickoff, then reliable reconciliation, correspondence and verified intake. Keep native document delivery. Earlier plans below describe the original qualification baseline.

## Current qualification boundary

A synthetic 100-page Gmail history test exercises 10,000 changes and replay, including repeated additions, labels and deletions. A separate fixture test passes a decoded message to Service review without inferring a verified website source. Provider tests cover the exact creation cutoff and missing or ambiguous evidence. The [December 20 comparison](STAGE-7-RESULTS.md) separately exercised 10,000 synthetic deliveries per policy through an experimental mailbox and real Service routing. That experiment used disposable tables. Dev.2 adds the protected application inbox, manual association, optional Gmail test intake and normalized evidence review. Provider record synchronization, complete mailbox operations and production activation remain open. The full workflow usability review deferred from Stage 6 belongs with the connected scenarios.

## First end-to-end deliverable

Demonstrate one complete fictional day. A new website prospect asks for a network installation. Two deliveries produce one New Inquiry with its original source, reviewed files and follow-up. A reply belongs on that thread. A separate service request from the same business opens a ticket. Replaying either original after an operator edits the records leaves their work intact. The operator alone decides whether to reassign the Prospect to Client. A competing shared address stays in review.

| Input | Intended result | Guard |
|---|---|---|
| Verified website project inquiry | One opportunity for a new Prospect or matched profile | Never create a Project or advance its stage automatically |
| Verified service request | One ticket and its follow-up | Never issue a work order, authorization or invoice |
| Verified general contact | Sales qualification before opportunity creation | Uncertain intent goes to review |
| Ordinary mail or reply | Associate with a reliably matched conversation or place in unmatched mail | Never create a customer or opportunity from an unknown sender |
| Ignored address, spam, bounce, auto-reply | Suppress business automation and record a safe diagnostic | Replies and label changes cannot replay form processing |
| Ambiguous, restricted, conflicting or suspicious input | Explain the hold and show permitted evidence | No silent edits, duplicate prospects or synthetic proof |

## Delivery order

1. **Contracts and fixtures.** Obtain authorized producer source or sanitized examples for project, service and general forms. Document identity, provenance, sender authentication, reply semantics, attachments, size and version handling. A subject, display name or self-reported email cannot prove origin. Keep the fixture schema separate. Decide what reliably qualifies a general contact. Preserve O05, O07 and O09 until resolved.
2. **Durable inbox.** Model source account, message, thread, delivery and form request as distinct identities. Commit the dedupe decision, business changes, linked revisions, history and follow-up together. Save a durable review reason on conflict. Make replay safe after worker loss and cursor resets. Quarantine files until validation. Retain authorized originals under protected storage, with no mail body, headers or credential material in general discovery, events or diagnostics. Recheck restrictions and match evidence inside the transaction.
3. **Mailbox simulation.** Run offline incremental sync, pagination, retries with bounded backoff, reconciliation, ignore rules, unmatched review, manual corrections and history-window tests. Include sent and received threads, deleted or moved messages, drafts, labels and attachments. Keep outgoing actions in a fake transport. Show sync health and retry controls only to authorized roles. Verify actual provider contracts before enabling any adapter. Only the protected Administrator manages connections.
4. **Approval and billing simulation.** Bind authoritative evidence to source, creation time, customer, scope revision and individual items. Exercise partial coverage, signature refusal, expired terms, cancellation, revoked approvals and invoice reconciliation after closure. Apply the inclusive activation cutoff to Inkvoice and DocuSeal. Never backfill old records, including records updated after activation. Keep Gmail history separately scoped. No local payment, signing or invoice creation.
5. **Qualification and owner review.** Present counts and representative synthetic traces, review exceptions and propose any policy changes. Verify administrator and Power User isolation, migration, fresh install, ledger, recovery, responsive UI and physical devices. Confirm OAuth permissions, authorized mailbox, sync window, producer contract and production activation separately. Any eventual external write needs explicit authorization.

## Proposed synthetic comparison

Use a fixed seed and the same labeled inputs for each candidate. Keep the expected outcomes independent of the implementation. Start with a small deterministic suite, then run at least 10,000 synthetic deliveries in a disposable database, with bursts, concurrent workers, reordered events and worker restarts. Record seed, commit, policy revision, virtual clock, fixture IDs and aggregate counts. Reproduce every failure from a minimal case. Do not use genuine correspondence or production configuration.

| Population | Example stressors | Required evidence |
|---|---|---|
| Project, service and general forms | Repeated IDs, new delivery IDs, forwarded copies, altered content, duplicate attachments | One intended record and follow-up per accepted request |
| Identity | Shared contacts, spelling changes, merged or archived profiles, conflicting phones, Do Not Engage | Zero wrong associations, unauthorized relationship changes or restricted actions |
| Timing | Weekends, holidays, Eastern daylight transitions, late arrivals, existing commitments and recipe revisions | Deadlines and dependencies match the expected clock and retained revision |
| Failures | Timeout before and after commit, rate limit, lost cursor, revoked session, storage failure | Replay converges with uninterrupted processing and leaves no duplicate actions |
| Authority | Missing, expired or mismatched evidence, preactivation changes, repeated completion and invoice events | Zero unauthorized work, one disposition per completion, no external side effects |

Compare the current conservative match rule with review-first routing and a stricter rule requiring additional corroboration. Compare the next-business-day default with priority-based follow-up. Report false associations and duplicate creations per accepted inquiry, review volume per 100 deliveries, missed obligations, overdue time, median and 95th-percentile time to first action, operator steps and queue age by channel. Require zero safety failures before considering a reduction in review volume. Use synthetic results to identify operational friction. Real conversion rates require separately authorized observations. Never apply a winning policy automatically.
