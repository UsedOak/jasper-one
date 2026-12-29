"""Internal, normalized cash facts only. No client or trial ingestion path."""

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class CashFact:
    account: str
    invoice: str
    identity: str
    kind: str
    amount: int
    effective: date | None
    tax: int | None
    basis: str
    shares: tuple[tuple[str, int], ...] = ()
    currency: str = "USD"


def reconcile(facts, *, complete, project=None, first=None, until=None):
    """Gross activity less pass-through taxes and independently evidenced adjustments.

    Shares describe tax-exclusive amounts for this event only. Fees are posted
    expenses and never subtracted from a payout or a second time here.
    """
    unique = {}
    conflicts = set()
    for fact in facts:
        key = (fact.account, fact.invoice, fact.identity)
        if key in unique and unique[key] != fact:
            conflicts.add(key)
        unique[key] = fact
    reasons = set() if complete else {"cash_evidence_incomplete"}
    subtotal = None
    excluded = 0
    for key, fact in unique.items():
        if key in conflicts or not all(key):
            reasons.add("identity_review")
        elif fact.effective is None:
            reasons.add("payment_date_missing")
        elif (first and fact.effective < first) or (until and fact.effective >= until):
            continue
        elif fact.currency != "USD" or fact.basis != "gross":
            reasons.add("gross_usd_required")
        elif fact.kind not in ("receipt", "refund", "chargeback"):
            reasons.add("event_review")
        elif type(fact.amount) != int or type(fact.tax) != int or not 0 <= fact.tax <= fact.amount:
            reasons.add("tax_or_amount_review")
        else:
            net = fact.amount - fact.tax
            if project is not None:
                shares = dict(fact.shares)
                if (
                    len(shares) != len(fact.shares)
                    or any(type(n) != int or n < 0 for n in shares.values())
                    or sum(shares.values()) != net
                ):
                    reasons.add("allocation_review")
                    excluded += 1
                    continue
                net = shares.get(str(project), 0)
            subtotal = (subtotal or 0) + (net if fact.kind == "receipt" else -net)
            continue
        excluded += 1
    return dict(
        collections=None if reasons else (subtotal or 0),
        known=subtotal,
        excluded=excluded,
        reasons=sorted(reasons),
    )
