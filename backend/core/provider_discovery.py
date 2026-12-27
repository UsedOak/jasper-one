"""Bounded discovery for authenticated list responses. No live scheduler entry yet."""

import re
from collections import Counter
from dataclasses import dataclass
from uuid import UUID

from django.views.decorators.debug import sensitive_variables

from .provider_contracts import ReviewRequired
from .provider_reads import validate
from .provider_sync import PURPOSES, eligible, timestamp


@dataclass(frozen=True)
class Intent:
    """Trusted local request, never constructed from remote fields."""

    stream_id: UUID
    customer: UUID
    opportunity: UUID
    purpose: str
    reference: str
    # Verified billing customer ID or expected template role.
    party: str


@sensitive_variables()
def pages(kind, fetch):
    """fetch(path) is account-bound. Require a complete small window or defer."""
    validate(kind in ("quote", "invoice", "submission"))
    signing = kind == "submission"
    cursor = None
    rows = []
    total = None
    for page in range(1, 6):
        path = (
            "/api/submissions?limit=20" + (f"&after={cursor}" if cursor else "")
            if signing
            else f"/api/v1/{kind}s?page={page}&limit=20"
        )
        reply = fetch(path)
        validate(isinstance(reply, dict))
        data = reply.get("data")
        if signing:
            batch = data
        else:
            validate(reply.get("success") is True and isinstance(data, dict))
            batch = data.get("items")
            if total is None:
                total = data.get("total")
            validate(
                type(total) is int
                and 0 <= total <= 100
                and data.get("total") == total
                and data.get("page") == page
                and data.get("limit") == 20
            )
        validate(isinstance(batch, list) and len(batch) <= 20)
        validate(all(isinstance(row, dict) for row in batch))
        rows.extend(batch)
        if signing:
            if not batch:
                return rows
            meta = reply.get("pagination")
            validate(isinstance(meta, dict) and "next" in meta)
            nxt = meta["next"]
            if nxt is None:
                return rows
            validate(type(nxt) is int and nxt > 0 and (cursor is None or nxt < cursor))
            cursor = nxt
        else:
            if len(rows) == total:
                return rows
            validate(len(rows) < total and len(batch) == 20)
    raise ReviewRequired("Discovery window incomplete.")


def references(kind, row, stream, utc):
    if kind != "submission":
        tags = row.get("tags")
        validate(isinstance(tags, list) and all(isinstance(t, str) for t in tags))
        party = row.get("customer_id")
        validate(isinstance(party, str) and party)
        return [(tag, party) for tag in tags if tag.startswith("JO-")]
    parties = row.get("submitters")
    validate(isinstance(parties, list) and 0 < len(parties) <= 100)
    refs = []
    for signer in parties:
        validate(isinstance(signer, dict) and signer.get("submission_id") == row["id"])
        eligible(signer, stream, utc)
        ref = signer.get("external_id")
        if isinstance(ref, str) and ref.startswith("JO-"):
            refs.append((ref, signer.get("role")))
    return refs


@sensitive_variables()
def discover(kind, stream, utc, intents, fetch):
    """Return exact matches and review count. References assist routing only."""
    validate(
        stream.eligible_from
        and stream.provider == ("docuseal" if kind == "submission" else "inkvoice")
    )
    validate(not utc or stream.provider == "inkvoice")
    candidates = []
    counts = Counter()
    review = 0
    rows = pages(kind, fetch)
    ids = Counter(str(r.get("id")) for r in rows)
    for row in rows:
        try:
            if timestamp(row.get("created_at"), utc) < stream.eligible_from:
                continue
            eligible(row, stream, utc)
            key = row.get("id")
            if kind == "submission":
                validate(type(key) is int and 0 < key < 10**19)
            else:
                validate(
                    isinstance(key, str)
                    and re.fullmatch(
                        r"[a-f0-9]{32}|[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}", key
                    )
                )
            validate(not row.get("deleted_at") and not row.get("archived_at"))
            refs = references(kind, row, stream, utc)
            counts.update(ref for ref, _ in refs)
            validate(ids[str(key)] == 1)
            validate(len(refs) == 1)
            ref, party = refs[0]
            matches = [
                i for i in intents if i.stream_id == stream.pk and i.reference == ref
            ]
            validate(len(matches) == 1)
            intent = matches[0]
            validate(
                party and intent.party == party and PURPOSES.get(intent.purpose) == kind
            )
            candidates.append((str(key), intent))
        except ReviewRequired:
            review += 1
    matches = [(key, i) for key, i in candidates if counts[i.reference] == 1]
    return matches, review + len(candidates) - len(matches)
