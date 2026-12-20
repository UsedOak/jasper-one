"""Read a linked set using public contract shapes. Never infer missing provenance."""

from dataclasses import replace
from datetime import datetime
from decimal import Decimal, InvalidOperation

from django.views.decorators.debug import sensitive_variables

from .connections import targeted_read
from .provider_contracts import ReviewRequired


def validate(ok):
    if not ok:
        raise ReviewRequired("Verify provider identity, timestamp and evidence.")


def cents(value):
    validate(type(value) in (int, float))
    try:
        amount = Decimal(str(value)) * 100
        validate(
            amount.is_finite()
            and 0 <= amount < 10**14
            and amount == amount.to_integral_value()
        )
        return int(amount)
    except InvalidOperation:
        raise ReviewRequired("Verify payment precision.") from None


def created(row):
    try:
        at = datetime.fromisoformat(row["created_at"])
    except (KeyError, TypeError, ValueError):
        raise ReviewRequired("Verify external creation time.") from None
    # Naive SQLite datetime strings require a separately proven timezone contract.
    validate(at.utcoffset() is not None)
    return at


@sensitive_variables()
def read_linked(billing, signing, proofs):
    """Cross-check independent facts from the same revision. No live proof issuer yet.

    Status, amount, signer IDs and payment allocation come from fresh targeted reads.
    Account, scope, acceptance provenance, effective times and precision require a
    verified edition-specific source. Only isolated tests supply those attestations.
    """
    quote, deposit, submission = proofs

    def read(kind, proof):
        result = targeted_read("inkvoice", billing, kind, proof.external_id)
        row = result.get("data")
        validate(
            result.get("success") is True
            and isinstance(row, dict)
            and row.get("id") == proof.external_id
            and not row.get("deleted_at")
            and created(row) == proof.created
            and row.get("updated_at") == proof.revision
            and proof.revision
        )
        return replace(
            proof,
            customer_ref=row.get("customer_id"),
            currency=row.get("currency"),
            cents=cents(row.get("total")),
            state=row.get("status"),
        ), row

    quote, _ = read("quote", quote)
    invoice, first = read("invoice", deposit)
    payments = targeted_read("inkvoice", billing, "payments", deposit.external_id)
    validate(payments.get("success") is True and isinstance(payments.get("data"), list))
    applied = []
    for row in payments["data"]:
        validate(
            isinstance(row, dict)
            and row.get("invoice_id") == invoice.external_id
            and isinstance(row.get("id"), str)
            and invoice.occurred is not None
            and invoice.created <= created(row) <= invoice.occurred
        )
        applied.append((row["id"], cents(row.get("amount"))))
    _, last = read("invoice", deposit)
    validate(
        sorted(applied) == sorted(deposit.applied)
        and first == last
        and not last.get("payment_processing")
        and not last.get("cash_discount_applied")
        and sum(a for _, a in applied) == cents(last.get("amount_paid"))
    )
    invoice = replace(invoice, applied=tuple(sorted(applied)))
    doc = targeted_read("docuseal", signing, "submission", submission.external_id)
    validate(
        str(doc.get("id")) == submission.external_id
        and created(doc) == submission.created
        and doc.get("updated_at") == submission.revision
        and submission.revision
        and not doc.get("archived_at")
        and isinstance(doc.get("submitters"), list)
    )
    parties = []
    for party in doc["submitters"]:
        validate(
            isinstance(party, dict)
            and type(party.get("id")) is int
            and isinstance(party.get("role"), str)
            and created(party) >= submission.created
        )
        if party.get("status") == "completed":
            parties.append((party["role"], str(party["id"])))
    return (
        quote,
        invoice,
        replace(submission, state=doc.get("status"), parties=tuple(parties)),
    )
