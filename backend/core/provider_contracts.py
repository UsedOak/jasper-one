"""Offline adapter boundaries. No I/O, credentials or authority issuance here."""

import base64
import binascii
from dataclasses import dataclass
from datetime import datetime

GMAIL_READ_SCOPE = "https://www.googleapis.com/auth/gmail.readonly"


class ReviewRequired(ValueError):
    """Safe reason only. Never include provider content or headers."""


@dataclass(frozen=True)
class HistoryBatch:
    message_ids: tuple[str, ...]
    checkpoint: str


def identifier(value):
    if (
        not isinstance(value, str)
        or not value
        or len(value) > 256
        or not value.isascii()
        or not value.isalnum()
    ):
        raise ReviewRequired("Invalid source identity.")
    return value


def gmail_additions(pages, start):
    """Consume ordered history pages supplied by a future authorized transport.

    This only extracts candidates for intake. Ignore duplicate summary entries,
    label changes and messages deleted before processing. The caller may advance
    its durable cursor only after committing the complete batch.
    """
    if not identifier(start).isdigit():
        raise ReviewRequired("Invalid initial Gmail checkpoint.")
    pending = {}
    tokens = set()
    cursor = None
    previous = int(start)
    for page in pages:
        if not isinstance(page, dict) or cursor == "":
            raise ReviewRequired("Invalid Gmail pagination.")
        end = identifier(page.get("historyId"))
        if not end.isdigit() or int(end) < previous:
            raise ReviewRequired("Invalid Gmail checkpoint.")
        events = page.get("history", [])
        if not isinstance(events, list):
            raise ReviewRequired("Invalid Gmail history.")
        for entry in events:
            if not isinstance(entry, dict):
                raise ReviewRequired("Invalid Gmail history entry.")
            seq = identifier(entry.get("id"))
            if not seq.isdigit() or not previous <= int(seq) <= int(end):
                raise ReviewRequired("Gmail history out of order.")
            previous = int(seq)
            for field in ("messagesAdded", "messagesDeleted"):
                changes = entry.get(field, [])
                if not isinstance(changes, list):
                    raise ReviewRequired("Invalid message changes.")
                for change in changes:
                    if not isinstance(change, dict) or not isinstance(
                        change.get("message"), dict
                    ):
                        raise ReviewRequired("Message identity missing.")
                    key = identifier(change["message"].get("id"))
                    if field == "messagesAdded":
                        pending[key] = None
                    else:
                        pending.pop(key, None)
        cursor = page.get("nextPageToken", "")
        if not isinstance(cursor, str) or cursor in tokens:
            raise ReviewRequired("Repeated or invalid Gmail page token.")
        tokens.add(cursor)
    if cursor != "":
        raise ReviewRequired(
            "Incomplete Gmail history. Retain the previous checkpoint."
        )
    return HistoryBatch(tuple(pending), end)


MAIL_LIMIT = 1024 * 1024


def gmail_fixture_bytes(message, expected_id, limit=65536):
    """Bounded RAW decoding for the provisional synthetic intake envelope only."""
    if not isinstance(message, dict) or identifier(message.get("id")) != expected_id:
        raise ReviewRequired("Message identity mismatch.")
    raw = message.get("raw")
    if not isinstance(raw, str) or not 0 < len(raw) <= 4 * ((limit + 2) // 3):
        raise ReviewRequired("Invalid fixture message size.")
    try:
        data = base64.b64decode(
            raw + "=" * (-len(raw) % 4), altchars=b"-_", validate=True
        )
    except (ValueError, binascii.Error):
        raise ReviewRequired("Invalid message encoding.") from None
    if len(data) > limit or base64.urlsafe_b64encode(data).decode().rstrip(
        "="
    ) != raw.rstrip("="):
        raise ReviewRequired("Invalid fixture envelope.")
    return data


def eligibility(
    provider, *, activation, created, authenticated, trusted_creation, matched
):
    """Classify normalized facts, never a raw webhook. Eligibility is not approval."""
    if provider not in ("inkvoice", "docuseal") or activation is None:
        return "disabled"
    if authenticated is not True or trusted_creation is not True:
        return "review"
    if any(
        not isinstance(t, datetime) or t.utcoffset() is None
        for t in (activation, created)
    ):
        return "review"
    if created < activation:
        return "excluded"
    return "eligible" if matched is True else "review"


@dataclass(frozen=True)
class Candidate:
    """A reference for later reconciliation. Never an approval or a payment."""

    provider: str
    kind: str
    source_id: str


def docuseal_candidate(event, *, activation, authenticated, trusted_creation, matched):
    """Only submission-level messages can identify a submission to recheck."""
    if not isinstance(event, dict) or event.get("event_type") not in (
        "submission.created",
        "submission.completed",
        "submission.archived",
        "submission.expired",
    ):
        raise ReviewRequired("Review the submission event type.")
    data = event.get("data")
    if not isinstance(data, dict) or type(data.get("id")) is not int or data["id"] <= 0:
        raise ReviewRequired("Invalid submission identity.")
    # Neither the webhook timestamp nor a participant's completion date proves eligibility.
    try:
        created = datetime.fromisoformat(data["created_at"])
    except (TypeError, KeyError, ValueError):
        raise ReviewRequired("Submission creation time unavailable.") from None
    decision = eligibility(
        "docuseal",
        activation=activation,
        created=created,
        authenticated=authenticated,
        trusted_creation=trusted_creation,
        matched=matched,
    )
    if decision == "review":
        raise ReviewRequired("Verify submission source, creation time and association.")
    if decision != "eligible":
        return None
    return Candidate("docuseal", "submission", str(data["id"]))


def inkvoice_candidate(
    kind, source_id, *, activation, created, authenticated, trusted_creation, matched
):
    """Use normalized evidence from scoped events only. Never list updated records."""
    if kind not in ("quote", "invoice"):
        raise ReviewRequired("Unsupported billing resource.")
    decision = eligibility(
        "inkvoice",
        activation=activation,
        created=created,
        authenticated=authenticated,
        trusted_creation=trusted_creation,
        matched=matched,
    )
    if decision == "review":
        raise ReviewRequired("Verify billing source, creation time and association.")
    if decision != "eligible":
        return None
    if (
        not isinstance(source_id, str)
        or not 0 < len(source_id) <= 128
        or not all(c.isascii() and (c.isalnum() or c in "_-") for c in source_id)
    ):
        raise ReviewRequired("Invalid billing reference.")
    return Candidate("inkvoice", kind, source_id)
