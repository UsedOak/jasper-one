import base64
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from django.test import SimpleTestCase, TestCase
from service.intake import receive
from service.tests import synthetic

from .provider_contracts import (
    ReviewRequired,
    eligibility,
    gmail_additions,
    gmail_fixture_bytes,
)
from .test_accounts import operator


class ProviderContracts(SimpleTestCase):
    def test_cursors(self):
        for pages in (
            [],
            [{"historyId": "17", "nextPageToken": "pending"}],
            [{"historyId": "17", "nextPageToken": "loop"}] * 2,
            [{"historyId": "9"}],
            [{"historyId": "18", "history": [{"id": "19"}]}],
            [{"historyId": "20", "history": [{"id": "15", "messagesAdded": [{}]}]}],
        ):
            with self.assertRaises(ReviewRequired):
                gmail_additions(pages, "10")
        for raw in ("", "%%%", "A" * 87385):
            with self.assertRaises(ReviewRequired):
                gmail_fixture_bytes({"id": "ab", "raw": raw}, "ab")

    def test_ten_thousand_history_changes(self):
        pages = []
        for page in range(100):
            entries = []
            for i in range(page * 100, (page + 1) * 100):
                key = str(i // 5 + 1)
                action = (
                    "messagesAdded",
                    "messagesAdded",
                    "labelsAdded",
                    "labelsRemoved",
                    "messagesDeleted" if i // 5 % 2 else "labelsAdded",
                )[i % 5]
                msg = {"id": key}
                entries.append(
                    {"id": str(i + 2), "messages": [msg], action: [{"message": msg}]}
                )
            pages.append(
                {
                    "historyId": "10001",
                    "history": entries,
                    "nextPageToken": str(page + 1) if page < 99 else "",
                }
            )
        expected = tuple(str(i) for i in range(1, 2001, 2))
        batch = gmail_additions(pages, "1")
        self.assertEqual(batch.message_ids, expected)
        self.assertEqual(batch.checkpoint, "10001")
        self.assertEqual(batch, gmail_additions(pages, "1"))

    def test_cutoff_and_uncertainty(self):
        at = datetime(2030, 1, 1, tzinfo=UTC)
        for provider in ("inkvoice", "docuseal"):

            def result(provider=provider, **values):
                args = {
                    "activation": at,
                    "created": at,
                    "authenticated": True,
                    "trusted_creation": True,
                    "matched": True,
                }
                return eligibility(provider, **{**args, **values})

            self.assertEqual(result(activation=None), "disabled")
            self.assertEqual(result(created=at - timedelta(microseconds=1)), "excluded")
            self.assertEqual(result(), "eligible")
            self.assertEqual(result(created=at + timedelta(seconds=1)), "eligible")
            for fields in (
                {"created": None},
                {"created": at.replace(tzinfo=None)},
                {"matched": False},
                {"authenticated": False},
                {"trusted_creation": False},
            ):
                self.assertEqual(result(**fields), "review")


class IntakeBridge(TestCase):
    def test_raw_email_identity_does_not_verify_source(self):
        message = {
            "id": "abc",
            "raw": base64.urlsafe_b64encode(synthetic(uuid4())).decode().rstrip("="),
        }
        with self.assertRaises(ReviewRequired):
            gmail_fixture_bytes(message, "def")
        request = receive(gmail_fixture_bytes(message, "abc"), operator())
        self.assertEqual(request.status, "Needs review")
        self.assertIsNone(request.customer)


class ReconciliationCandidates(SimpleTestCase):
    def test_provider_references(self):
        from .provider_contracts import docuseal_candidate, inkvoice_candidate

        cutoff = datetime(2030, 1, 1, tzinfo=UTC)
        facts = {
            "activation": cutoff,
            "authenticated": True,
            "trusted_creation": True,
            "matched": True,
        }
        old = cutoff - timedelta(seconds=1)
        event = {
            "event_type": "submission.completed",
            "timestamp": cutoff.isoformat(),
            "data": {
                "id": 7,
                "created_at": old.isoformat(),
                "updated_at": cutoff.isoformat(),
            },
        }
        self.assertIsNone(docuseal_candidate(event, **facts))
        event["data"]["created_at"] = cutoff.isoformat()
        self.assertEqual(docuseal_candidate(event, **facts).source_id, "7")
        event["event_type"] = "form.completed"
        with self.assertRaises(ReviewRequired):
            docuseal_candidate(event, **facts)
        for kind in ("quote", "invoice"):
            self.assertIsNone(inkvoice_candidate(kind, "abc-7", created=old, **facts))
            self.assertEqual(
                inkvoice_candidate(kind, "abc-7", created=cutoff, **facts).kind, kind
            )
            with self.assertRaises(ReviewRequired):
                inkvoice_candidate(kind, "abc-7", created=None, **facts)
            with self.assertRaises(ReviewRequired):
                inkvoice_candidate(kind, "../other", created=cutoff, **facts)
