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
