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

    def test_scheduled_discovery_and_review(self):
        from unittest.mock import patch

        from . import discovery_jobs as jobs
        from .models import DiscoveryScan

        self.enable()
        self.customer.email = "billing@example.test"
        self.customer.save()
        self.url = f"/api/provider-links/opportunity/{self.opp.pk}"
        self.send("inkvoice", "discover", 3)
        quote = dict(
            self.record,
            customer_email=self.customer.email,
            customer_name=self.customer.name,
            quote_number="Q-42",
            items=[{"description": self.opp.name}],
            total=400,
            currency="USD",
            status="draft",
        )
        invoice = dict(
            quote,
            id="b" * 32,
            invoice_number="INV-1",
            items=[{"description": "Deposit"}],
        )

        def fetch(host, path, headers):
            if path.endswith("/me"):
                return self.me
            if "?" in path:
                return self.billing(quote if "quotes" in path else invoice)(path)
            return {"success": True, "data": quote if "quotes" in path else invoice}

        with patch("core.connections.exchange", side_effect=fetch):
            sync.run("inkvoice")
            jobs.run("inkvoice")
        self.assertEqual(DiscoveryScan.objects.exclude(checked=None).count(), 2)
        self.assertEqual(ProviderLink.objects.get().target, self.opp.pk)
        response = self.client.get(self.url, secure=True).json()
        self.assertIn("Q-42", response["items"][0]["title"])
        self.assertEqual(len(response["candidates"]), 1)
        with patch("core.connections.exchange", side_effect=fetch):
            sync.run("inkvoice")
        self.assertFalse(ProviderLink.objects.get().problem)
        self.assertIsNotNone(ProviderLink.objects.get().checked)
        test_provider_sync.Opportunity.objects.create(
            customer=self.customer, name=self.opp.name, stage="New Inquiry"
        )
        ProviderLink.objects.update(due=now())
        with patch("core.connections.exchange", side_effect=fetch):
            sync.run("inkvoice")
        self.assertIn("Automatic match changed", ProviderLink.objects.get().problem)
        candidate = response["candidates"][0]
        self.assertIn("INV-1", candidate["title"])
        self.assertNotIn(invoice["id"], str(candidate))
        post = test_provider_sync.Monitoring.post
        post(self, 400, action="review", purpose="quote", candidate=candidate["id"])
        result = post(
            self, action="review", purpose="deposit", candidate=candidate["id"]
        )
        self.assertFalse(result["candidates"])
        item = result["items"][1]
        post(self, action="unlink", id=item["id"], revision=item["version"])
        post(self, 409, action="review", purpose="deposit", candidate=candidate["id"])
        self.assertFalse(
            jobs.pending([DiscoveryScan.objects.first().stream_id]).exists()
        )

    def test_scheduled_submission_and_cutoff(self):
        from unittest.mock import patch

        from . import discovery_jobs as jobs

        self.enable("docuseal")
        self.send("docuseal", "discover", 3)
        self.customer.kind = "Individual"
        self.customer.email = "example@example.test"
        self.customer.save()
        at = now().isoformat()
        row = {
            "created_at": at,
            "updated_at": at,
            "id": 42,
            "name": self.opp.name,
            "status": "pending",
            "submitters": [
                {
                    "name": self.customer.name,
                    "email": self.customer.email,
                    "role": "Buyer",
                    "submission_id": 42,
                    "id": 12,
                    "created_at": at,
                    "status": "pending",
                }
            ],
        }
        old = dict(row, id=1, created_at=(now() - timedelta(days=1)).isoformat())
        with patch(
            "core.connections.exchange",
            side_effect=[
                self.user,
                {"data": [old, row], "pagination": {"next": None}},
                row,
            ],
        ) as transport:
            jobs.run("docuseal")
        self.assertEqual(transport.call_count, 3)
        self.assertEqual(sync.binding(ProviderLink.objects.get())["key"], "42")

    def test_failed_discovery_is_bounded(self):
        from unittest.mock import patch

        from . import connections
        from . import discovery_jobs as jobs
        from .models import DiscoveryScan

        self.enable("docuseal")
        self.send("docuseal", "discover", 3)
        with patch(
            "core.connections.probe",
            side_effect=connections.RetryLater("Unavailable", 200),
        ) as probe:
            jobs.run("docuseal")
            jobs.run("docuseal")
            self.assertGreater(
                DiscoveryScan.objects.get().due, now() + timedelta(seconds=190)
            )
            DiscoveryScan.objects.update(due=now())
            jobs.run("docuseal")
            self.assertIsNone(DiscoveryScan.objects.get().due)
            self.assertEqual(probe.call_count, 2)
