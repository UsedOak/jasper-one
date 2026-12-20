from dataclasses import replace
from datetime import timedelta
from unittest.mock import Mock
from uuid import uuid4

from django.utils.timezone import now

from . import provider_sync as sync
from . import test_connections, test_provider_sync
from .models import ProviderLink
from .provider_contracts import ReviewRequired
from .provider_discovery import Intent, discover


class Discovery(test_connections.Protected):
    def setUp(self):
        super().setUp()
        self.customer = test_provider_sync.Customer.objects.create(
            name="Studio", kind="Business", status="Prospect"
        )
        self.opp = test_provider_sync.Opportunity.objects.create(
            customer=self.customer, name="Site", stage="New Inquiry"
        )
        self.user = {"id": 1, "email": "test@fixture.test"}
        self.me = {"success": True, "data": self.user}
        self.key = "a" * 32
        self.record = {"id": self.key, "customer_id": "fixture"}

    send = test_connections.Connections.send
    enable = test_provider_sync.Monitoring.enable

    def billing(self, *items):
        return Mock(
            return_value={
                "success": True,
                "data": {
                    "page": 1,
                    "limit": 20,
                    "items": list(items),
                    "total": len(items),
                },
            }
        )

    def setup_intent(self, purpose="deposit"):
        provider = "docuseal" if purpose == "agreement" else "inkvoice"
        self.enable(provider)
        _, self.stream, self.actor, _ = sync.configuration(provider)
        self.intent = Intent(
            self.stream.pk,
            self.customer.pk,
            self.opp.pk,
            purpose,
            "JO-" + uuid4().hex,
            "Buyer" if provider == "docuseal" else "fixture",
        )
        self.record["tags"] = [self.intent.reference]

    def test_billing(self):
        self.setup_intent()
        for kind, purpose in (("quote", "quote"), ("invoice", "deposit")):
            intent = replace(self.intent, purpose=purpose)
            fetch = self.billing(self.record)
            for _ in range(2):
                matches, review = discover(kind, self.stream, False, [intent], fetch)
                self.assertEqual(review, 0)
                self.assertEqual(matches, [(self.key, intent)])
                for key, target in matches:
                    # Isolated stand-in for independently verified identity and scope.
                    sync.add(
                        self.opp,
                        "opportunity",
                        {"key": key, "purpose": target.purpose},
                        self.actor,
                        "Synthetic verified request",
                    )
            fetch.assert_called_with(f"/api/v1/{kind}s?page=1&limit=20")
        self.assertEqual(ProviderLink.objects.count(), 2)

    def test_discover_submission_not_signer_or_template(self):
        self.setup_intent("agreement")
        at = now().isoformat()
        submission = {
            "id": 42,
            "template": {"id": 200},
            "created_at": at,
            "submitters": [
                {
                    "id": 88,
                    "role": "Buyer",
                    "submission_id": 42,
                    "created_at": at,
                    "external_id": self.intent.reference,
                }
            ],
        }
        fetch = Mock(
            side_effect=[
                {"data": [submission], "pagination": {"next": 42}},
                {"data": []},
            ]
        )
        self.assertEqual(
            discover("submission", self.stream, False, [self.intent], fetch),
            ([("42", self.intent)], 0),
        )
        fetch.assert_called_with("/api/submissions?limit=20&after=42")
        submission["submitters"][0]["role"] = "Supplier"
        self.assertEqual(
            discover(
                "submission",
                self.stream,
                False,
                [self.intent],
                lambda path: {"data": [submission], "pagination": {"next": None}},
            ),
            ([], 1),
        )

    def test_uncertain(self):
        self.setup_intent()

        def scan(*rows, intents=None):
            return discover(
                "invoice",
                self.stream,
                False,
                intents or [self.intent],
                self.billing(*rows),
            )

        old = (self.stream.activation - timedelta(days=1)).isoformat()
        self.assertEqual(scan(dict(self.record, created_at=old)), ([], 0))
        for change in (
            {"tags": []},
            {"created_at": None},
            {"customer_id": "other"},
            {"id": "INV-123"},
        ):
            self.assertEqual(scan(dict(self.record, **change)), ([], 1))
        self.assertEqual(scan(self.record, dict(self.record, id="b" * 32)), ([], 2))
        self.assertEqual(scan(self.record, self.record), ([], 2))
        self.assertEqual(
            scan(
                self.record,
                intents=[self.intent, replace(self.intent, opportunity=uuid4())],
            ),
            ([], 1),
        )
        self.assertEqual(
            scan(self.record, intents=[replace(self.intent, stream_id=uuid4())]),
            ([], 1),
        )
        self.assertFalse(ProviderLink.objects.exists())

    def test_bad_cursor(self):
        self.setup_intent("agreement")
        with self.assertRaises(ReviewRequired):
            discover(
                "submission",
                self.stream,
                False,
                [self.intent],
                lambda path: {"data": [{}], "pagination": {"next": "../../"}},
            )
