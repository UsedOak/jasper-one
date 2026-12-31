# Private operational reporting

## Inkvoice observation contract

Read only the active verified Inkvoice stream and active invoice, deposit and balance links accepted by the Reporting Center. Use stored encrypted provider items and current subject validation. Exclude trials, drafts and voids. No report initiates a request. Preserve observation reporting and activation boundaries.

| Fact | Evidence and limits |
|---|---|
| Provider account | InboxStream.account, matched to the active monitor |
| Invoice | ProviderLink.identity, derived from the external invoice key |
| Payment | Each key in facts.applied, scoped to account and invoice. Use a keyed digest in reconciliation. New observations and recreated links do not create new payment identities. |
| Amount | Applied integer cents checked against amount_paid and a second invoice read. USD validation occurs in provider_sync.observe. |
| Effective and settlement dates | Unavailable. eligible reads created_at for eligibility. Only trial fixtures persist paymentTimes. Neither identifies cash movement. |
| Gross, net, fees, refunds, chargebacks and pass-through taxes | No verified breakdown or dated adjustment identities in these facts. Removed applications do not establish refunds. |
| Verification | ProviderLink.checked and snapshot identity. Flag stale values using the provider review window. |
| Project | Direct validated project or exactly one project from the linked opportunity with matching customer. Other records require review. |

Dated and gross-based collection, contribution, margin and hourly calculations remain open. Require authoritative dated payment events with currency, basis, tax and adjustment evidence through an authorized contract before enabling them. Never use a paid flag, signed document, invoice date, observation timestamp or synthetic fixture to fill gaps. No permission changes or historical backfill.

Dollar inputs use exact cents. Contribution deducts posted allocations once. Negative contributions are allowed. Display margin only for positive collections and hourly results only with complete elapsed time. The business calendar determines monthly boundaries. Timed entries use elapsed UTC seconds. Anchored periods clamp to the last valid day without changing their anchor.

## Storage and recovery

The finance app uses protected UUID references. A posted correction or allocation creates the next version with new allocations. Retain the original revision and the previous allocation rows. Credit entries have their own dates and reference the original. Shared customer merge and storage locks serialize mutations. Account timers use an additional partial unique index. Occurrences follow the original month anchor and enter review from the workflow pass. Paused schedules preserve their cursor. Nothing posts on the timer.

Receipt points directly to files.Blob with its own identity and per-expense revision number. No Node, ordinary Revision, link or shared streaming URL exists. All uploads and downloads require Administration. Check the content digest before publication. Object validation, orphan checks and backup use the same blob inventory. Include finance tables with files and object storage in a consistent recovery. A matching digest never authorizes access. Exclude this namespace from universal discovery, operational events and customer handover.

Use the same code and grants to retry interrupted additive migrations. Populated reversal is prohibited. Preserve the database, object storage and keys together. Older code cannot maintain these histories. Do not install the development branch as a release.

## Reviewed payment shares

Finance 0003 binds a versioned review to the original encrypted InboxItem. Every change requires Administration, current eligibility, a fresh snapshot, matching customer and an assignment reason. Lock the link and check the source again on save. The database caps project shares at the verified application amount. Recreated links retain the same scoped identity. A changed amount invalidates the assignment. Remaining cents stay unallocated. This internal assignment does not establish cash flow.

## Working with the register

Open Reports → Profitability. Choose a business month. Review posted costs, categories, website shares, overhead and unallocated amounts. Open Expenses to inspect drafts and revisions, add a receipt or correct an entry. Record credits with the date money came back. Use Upcoming for recurring payment reviews and website forecasts. For a shared hosting charge of 48.00, enter two project shares of 30.00 and 12.00. The remaining 6.00 stays unallocated until reviewed.

Use a project summary for lifetime results. Add costs deliberately, start a timer or log work, then review Labor and mileage. Mileage affects distance only. Open Evidence to inspect missing information and assign verified undated applications. The reporting download rechecks its calculation before streaming. A changed result requires another review.

After a Jasper-paid provider renewal, open Dates and coverage in the website. Use Record Expense or Link existing expense on the saved renewal. Confirm the actual amount and payment date. The initial allocation targets ongoing website operations. Changing the allocation requires explicit input. Cancelling leaves the recorded renewal intact.

## 1.2.3 evidence matrix

The authorized Inkvoice v1 invoice reads in core/provider_sync.observe and the sanitized core.test_provider_sync.Monitoring.poll fixture establish the following contract. Test A is test_finance_reads_only_current_undated_observations, B is test_cutoff_account_and_pause, C is finance.tests.Evidence.test_snapshot_is_never_a_cash_date. The fresh observation window is five minutes for open states and 35 for CLOSED. Recheck source and customer eligibility on every read. Stale observations are historical and require review.

| Fact | Verified source and scope | Use and failure rule | Test |
|---|---|---|---|
| Provider account and stream | configuration("inkvoice"), InboxStream.account and snapshot.stream_id, active monitor | Scope identities, unavailable when disconnected | A, B |
| Activation floor | InboxStream.eligible_from vs invoice and application created_at in eligible | Eligibility only. Unknown or early records excluded | B |
| Invoice | v1 invoices/{key} data.id, ProviderLink.identity, repeat read equality | Active deposit, invoice or balance only. Review changes, exclude draft and void | A |
| Application | v1 invoices/{key}/payments data[].invoice_id and nonempty unique id | Digest of account, invoice and ID. Cross-invoice payment scope is undocumented. Flag reuse for review and never infer receipt count | A, C |
| Currency and applied amount | invoice currency USD, total, amount_paid and sum of application amount in cents | Undated applied subtotal only. Conflicting amounts excluded, disappeared application does not imply refund | A, C |
| Freshness | ProviderLink.checked plus encrypted InboxItem snapshot | Oldest verification and stale flag. Recheck review on snapshot change | A, C |
| Attribution | Validated subject, matching customer, direct project or unique opportunity origin and reviewed shares | Unmatched amount stays unallocated. Never infer attribution from customer alone | A, C |
| Cash event and effective date | No production event contract. paymentTimes is trial-only eligibility time | No dated collections, project contribution, margin, hourly or monthly result | A, C |
| Settlement and gross/net basis | No verified settlement date or basis field | No payout or gross inference | A, C |
| Taxes and fees | No verified pass-through or processing breakdown | No inferred zero or extra fee deduction | A, C |
| Adjustments and completeness | No verified refund or chargeback identity, date, original payment relationship or completeness cursor | No verified empty period or adjustment inference | A, C |

To qualify cash, supply a versioned sanitized example describing a single USD receipt split across two invoice applications, with stable account, receipt and application keys, gross and net cents, tax and fee amounts, effective and settlement times with offsets, one linked dated partial refund and chargeback treatment, plus authoritative period completeness and revision semantics. This describes required facts, not proposed provider field names. Require parser, atomic encrypted snapshot, replay, replacement, partial-read, eligibility, cross-invoice conservation, split refund, period boundary, summary and CSV tests before enabling a new adapter. Keep historical undated observations and the existing Reporting Center basis unchanged.

## 1.2.3 payment review

One expense can have one active renewal claim and one active occurrence claim. Partial unique indexes protect both sides. The storage lock serializes actor and intent checks, source revalidation, allocations, immutable history and occurrence changes. The database accepts only the first release timestamp on a claim. Legacy single-source columns remain as original evidence. A draft can reserve a review but never contributes posted cents. A credit adjusts its own payment period. Discard or reversal releases the claim without changing the website renewal. Never merge vendor matches automatically.

A single untouched suggestion follows the actual amount. Changing a split ends automatic allocation. Explicit shared mode permits multiple customers. Related links alone allocate no cost. For a renewal, allocations must belong to covered sites or their projects. Posting requires positive integer cents, payment confirmation and acknowledgement of any remainder.

The report uses a signed preview bound to the project, period, timezone, complete posted sources, evidence and scoped labor and mileage identities. The CSV request recalculates those inputs before producing a file. Changed facts require a fresh preview. Pages select rows after calculation. Scope defaults to project lifetime or current business month. Internal expense references and receipts are Administrator-only.

## Customer evidence

Administrator only. Scope by explicit current project, order, ticket or opportunity binding before reading protected observations. Verify the active provider account, activation floor, source creation and check times. Standard freshness is five minutes, or 35 minutes for terminal states. Exclude draft, trial, voided, contested or stale invoices. Count each eligible invoice once. Subtract verified application cents from total cents, withhold inconsistent or shared identities and label known partial subtotals. No verified due dates or cash time series are present in the current contract. Quote estimates never enter the invoice total.

Costs use posted current-revision project or website allocations, signed by credit link on the expense payment date. Exclude conflicting explicit customers. Overhead and unallocated remainders stay outside direct costs. Labor uses project seconds and separately identifies running entries. Mileage uses hundredths of a mile. The cost trend shows recent months with entries, with gaps left unknown.
