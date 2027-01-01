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

    def test_explicit_invoice_purpose(self):
        from . import discovery_jobs as jobs

        self.customer.email = "billing@example.test"
        self.customer.save()
        for suffix, purpose in [
            ("", "invoice"),
            (" [Deposit]", "deposit"),
            (" [Balance]", "balance"),
        ]:
            data = {
                "customer_name": self.customer.name,
                "customer_email": self.customer.email,
                "items": [{"description": self.opp.name + suffix}],
            }
            self.assertEqual(jobs.match("invoice", data, None, None), self.opp)
            self.assertEqual(jobs.invoice_purpose(data, self.opp), purpose)
        test_provider_sync.Opportunity.objects.create(
            customer=self.customer,
            name=self.opp.name + " [Balance]",
            stage="New Inquiry",
        )
        self.assertIsNone(jobs.match("invoice", data, None, None))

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
        self.assertEqual(candidate["provider"], "inkvoice")
        self.assertEqual(candidate["purposes"], ["invoice", "deposit", "balance"])
        for purpose in ("quote", "agreement", "coverage", "payment"):
            post(self, 400, action="review", purpose=purpose, candidate=candidate["id"])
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

    def test_inkvoice_outage_recovers_without_resetting_discovery(self):
        from unittest.mock import patch

        from . import connections, discovery_jobs as jobs
        from .models import DiscoveryScan

        self.enable()
        self.send("inkvoice", "discover", 3)
        start = now()
        invoice_due = start + timedelta(days=2)
        DiscoveryScan.objects.filter(kind="invoice").update(due=invoice_due)
        scan = DiscoveryScan.objects.get(kind="quote")
        with patch("core.discovery_jobs.now", return_value=start) as clock, patch(
            "core.discovery_jobs.fetch_batch", return_value=([], "", [], set())
        ) as fetch:
            jobs.run("inkvoice")
            scan.refresh_from_db()
            self.assertEqual(scan.checked, start)
            for count, minutes in enumerate([2, 4, 8, 16, 32, 60, 60, 120], 1):
                clock.return_value = scan.due
                fetch.side_effect = connections.RetryLater("Busy", 7200 if count == 8 else 0)
                jobs.run("inkvoice")
                scan.refresh_from_db()
                self.assertEqual(scan.checked, start)
                self.assertEqual(scan.failures, count)
                self.assertEqual(scan.due, clock() + timedelta(minutes=minutes))
                jobs.run("inkvoice")
                self.assertEqual(fetch.call_count, count + 1)
            clock.return_value = scan.due
            fetch.side_effect = None
            jobs.run("inkvoice")
            scan.refresh_from_db()
            self.assertEqual((scan.problem, scan.failures, scan.checked), ("", 0, clock()))
            self.assertEqual(scan.due, clock() + timedelta(minutes=2))
            clock.return_value = scan.due
            fetch.side_effect = connections.Unavailable("Access denied")
            jobs.run("inkvoice")
            scan.refresh_from_db()
            self.assertIsNone(scan.due)
            self.assertEqual(DiscoveryScan.objects.get(kind="invoice").due, invoice_due)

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

    def test_confirm_utc_keeps_stream_and_retries_only_timestamp_errors(self):
        from unittest.mock import patch

        self.enable()
        initial = self.send("inkvoice", "discover", 3)
        self.url = f"/api/provider-links/opportunity/{self.opp.pk}"
        post = test_provider_sync.Monitoring.post
        post(self, action="link", key=self.key, purpose="invoice")
        with patch(
            "core.connections.exchange",
            side_effect=[
                self.me,
                {
                    "success": True,
                    "data": dict(self.record, created_at="2026-01-01 00:00:00"),
                },
                {
                    "success": True,
                    "data": {"server": {"version": "unverified", "api_level": 1}},
                },
            ],
        ):
            sync.tick("inkvoice")
        self.assertEqual(ProviderLink.objects.get().problem, sync.TIMEZONE)
        self.send("inkvoice", "confirmUTC", 4, status=400)
        self.send("docuseal", "confirmUTC", 4, {"utc": "on"}, status=400)
        self.send("inkvoice", "confirmUTC", 3, {"utc": "on"}, status=409)
        from .connections import Unavailable

        with patch("core.connections.exchange", side_effect=Unavailable("offline")):
            self.send("inkvoice", "confirmUTC", 4, {"utc": "on"}, status=400)
        self.assertFalse(sync.configuration("inkvoice")[3]["monitor"]["utc"])
        with patch("core.connections.exchange", return_value=self.me):
            result = self.send("inkvoice", "confirmUTC", 4, {"utc": "on"})
        self.assertTrue(result["monitor"]["utc"])
        self.assertEqual(initial["monitor"]["since"], result["monitor"]["since"])
        self.assertEqual(len(result["monitor"]["discovery"]["scans"]), 2)
        self.assertIsNotNone(ProviderLink.objects.get().due)
        with patch(
            "core.connections.exchange",
            side_effect=[
                self.me,
                {
                    "success": True,
                    "data": dict(self.record, created_at="2026-01-01 00:00:00"),
                },
            ],
        ):
            sync.tick("inkvoice")
        self.assertIn(
            "Outside the development window", ProviderLink.objects.get().problem
        )

    def test_missing_quote_is_not_mailbox_error(self):
        from unittest.mock import patch

        from . import connections

        self.enable()
        self.url = f"/api/provider-links/opportunity/{self.opp.pk}"
        test_provider_sync.Monitoring.post(
            self, action="link", key=self.key, purpose="quote"
        )
        with patch(
            "core.connections.exchange",
            side_effect=[self.me, connections.Missing("legacy")],
        ):
            sync.tick("inkvoice")
        job = ProviderLink.objects.get()
        self.assertIn("404 for the linked quote", job.problem)
        self.assertNotIn("mailbox", job.problem)
        self.assertIsNone(job.due)
        job.problem = sync.LEGACY_MISSING
        self.assertNotIn("mailbox", sync.present(job, {job.stream_id})["problem"])

    def test_unchanged_agreement_reconsidered_after_contact_correction(self):
        from unittest.mock import patch

        from customers.models import Contact, Person

        from . import discovery_jobs as jobs
        from .models import DiscoveryScan

        self.enable("docuseal")
        self.send("docuseal", "discover", 3)
        at = now().isoformat()
        row = {
            "created_at": at,
            "updated_at": at,
            "id": 42,
            "name": self.opp.name,
            "status": "pending",
            "submitters": [
                {
                    "name": "Example",
                    "email": "buyer@example.test",
                    "role": "Buyer",
                    "submission_id": 42,
                    "id": 12,
                    "created_at": at,
                    "status": "pending",
                }
            ],
        }

        def scan():
            DiscoveryScan.objects.update(due=now())
            with patch(
                "core.connections.exchange",
                side_effect=[
                    self.user,
                    {"data": [row], "pagination": {"next": None}},
                    row,
                ],
            ):
                jobs.run("docuseal")

        scan()
        scan()
        stream = DiscoveryScan.objects.get().stream_id
        self.assertIn("email", jobs.choices([stream])[0]["why"])
        agreement = jobs.choices([stream])[0]
        self.assertEqual(agreement["provider"], "docuseal")
        self.assertEqual(tuple(agreement["purposes"]), ("agreement", "coverage"))
        self.url = f"/api/provider-links/opportunity/{self.opp.pk}"
        for purpose in ("invoice", "deposit", "quote", "balance", "payment"):
            test_provider_sync.Monitoring.post(
                self,
                400,
                action="review",
                purpose=purpose,
                candidate=str(agreement["id"]),
            )
        self.assertFalse(ProviderLink.objects.exists())
        Contact.objects.create(
            customer=self.customer,
            person=Person.objects.create(name="Example", email="buyer@example.test"),
        )
        scan()
        self.assertEqual(ProviderLink.objects.get().target, self.opp.pk)
        self.assertFalse(jobs.choices([stream]))

    def test_docuseal_case_variants_require_one_job(self):
        from unittest.mock import patch

        from . import discovery_jobs as jobs

        self.enable("docuseal")
        self.send("docuseal", "discover", 3)
        self.customer.kind = "Individual"
        self.customer.email = "buyer@example.test"
        self.customer.save()
        self.opp.name = "JO7-02 Static website"
        self.opp.save()
        at = now().isoformat()
        title = "Scope of Work - JO7-02 Static Website"
        row = {
            "id": 42,
            "template": {"name": title},
            "created_at": at,
            "updated_at": at,
            "status": "pending",
            "submitters": [
                {
                    "id": 1,
                    "submission_id": 42,
                    "role": "Buyer",
                    "name": self.customer.name,
                    "email": self.customer.email,
                    "created_at": at,
                    "status": "pending",
                }
            ],
        }
        self.assertEqual(
            jobs.assess("submission", dict(row, name="jo7-02"))[0], self.opp
        )
        self.assertIsNone(
            jobs.assess("submission", dict(row, name=title + " redesign"))[0]
        )
        with patch(
            "core.connections.exchange",
            side_effect=[self.user, {"data": [row], "pagination": {"next": None}}, row],
        ):
            jobs.run("docuseal")
        url = f"/api/provider-links/opportunity/{self.opp.pk}"
        (item,) = self.client.get(url, secure=True).json()["items"]
        self.assertEqual(item["group"], "Scope of work")
        self.assertIn(title, item["title"])
        test_provider_sync.Opportunity.objects.create(
            customer=self.customer, name="JO7-02 Static Website", stage="New Inquiry"
        )
        for variant in (title, "JO7-02"):
            match, why = jobs.assess("submission", dict(row, name=variant))
            self.assertIsNone(match)
            self.assertIn("Multiple", why)

    def test_signer_configuration_and_review_category(self):
        from unittest.mock import patch

        from . import discovery_jobs as jobs

        self.enable("docuseal")
        self.send("docuseal", "roles", 3, {"roles": "Client, client"}, status=400)
        saved = self.send("docuseal", "roles", 3, {"roles": "Principal, Client"})
        self.assertEqual(saved["roles"], ["Principal", "Client"])
        self.send("docuseal", "roles", 3, {"roles": "Other"}, status=409)
        self.send("docuseal", "discover", 4)
        self.customer.kind = "Individual"
        self.customer.email = "buyer@example.test"
        self.customer.save()
        at = now().isoformat()
        party = {
            "id": 1,
            "submission_id": 42,
            "name": self.customer.name,
            "email": self.customer.email,
            "role": "principal",
            "created_at": at,
            "status": "pending",
        }
        row = {
            "id": 42,
            "name": self.opp.name,
            "created_at": at,
            "updated_at": at,
            "status": "pending",
            "submitters": [party],
            "documents": [{"name": "Sample scope.pdf"}],
        }
        self.assertIsNone(jobs.assess("submission", row)[0])
        self.assertEqual(
            jobs.assess("submission", row, roles=saved["roles"])[0], self.opp
        )
        self.assertIn(
            "Multiple",
            jobs.assess(
                "submission",
                dict(row, submitters=[party, dict(party, id=2)]),
                roles=saved["roles"],
            )[1],
        )
        self.assertEqual(
            jobs.assess(
                "submission",
                dict(row, name="Scope of Work - Site.pdf"),
                roles=saved["roles"],
            )[0],
            self.opp,
        )
        self.assertIsNone(
            jobs.assess("submission", dict(row, name="Site 2"), roles=saved["roles"])[0]
        )
        row["name"] = "Different project"
        with patch(
            "core.connections.exchange",
            side_effect=[self.user, {"data": [row], "pagination": {"next": None}}, row],
        ):
            jobs.run("docuseal")
        self.url = f"/api/provider-links/opportunity/{self.opp.pk}"
        candidate = self.client.get(self.url, secure=True).json()["candidates"][0]
        self.assertEqual(candidate["documents"], ["Sample scope.pdf"])
        body = {
            "action": "review",
            "purpose": "agreement",
            "candidate": candidate["id"],
        }
        post = test_provider_sync.Monitoring.post
        post(self, 400, category="invoice", **body)
        result = post(self, category="acceptance", **body)
        self.assertEqual(result["items"][0]["group"], "Project acceptance")
