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
