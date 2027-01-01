from datetime import timedelta
from unittest.mock import patch

from customers.models import Customer, Opportunity
from django.core.management import call_command
from django.utils.timezone import now
from foundation.ledger import verify
from projects.models import Project
from service.models import Record
from workflows.models import Signal, Task

from . import connections
from . import provider_sync as sync
from . import test_connections as fixtures
from .models import InboxItem, InboxStream, ProviderLink
from .test_accounts import operator


class Monitoring(fixtures.Protected):
    send = fixtures.Connections.send

    def setUp(self):
        super().setUp()
        self.customer = Customer.objects.create(
            name="Synthetic Studio", kind="Business", status="Prospect"
        )
        self.opp = Opportunity.objects.create(
            customer=self.customer, name="Site", stage="Accepted"
        )
        self.url = f"/api/provider-links/opportunity/{self.opp.pk}"
        self.user = {"id": 1, "email": "test@fixture.test"}
        self.me = {"success": True, "data": self.user}
        self.key = "a" * 32
        self.record = {
            "id": self.key,
            "customer_id": "fixture",
            "total": 200,
            "currency": "USD",
            "amount_paid": 100,
            "status": "partially_paid",
        }

    def enable(self, provider="inkvoice"):
        self.send(
            provider,
            "save",
            0,
            {"base": "https://" + connections.destination(provider), "secret": self.secret},
        )
        with patch(
            "core.connections.exchange",
            return_value=self.me if provider == "inkvoice" else self.user,
        ):
            self.send(provider, "connect", 1)
            self.assertTrue(self.send(provider, "enable", 2)["monitor"])
        self.record.update(created_at=now().isoformat(), updated_at=now().isoformat())

    def post(self, status=200, **body):
        r = self.client.post(
            self.url,
            {"version": 1, "reason": "Verified synthetic assignment", **body},
            secure=True,
            content_type="application/json",
        )
        self.assertEqual(r.status_code, status, r.content[:200])
        return r.json()

    def link(self, status=200, **values):
        return self.post(
            status,
            **{"action": "link", "purpose": "deposit", "key": self.key, **values},
        )

    def rows(self):
        return self.client.get(self.url, secure=True).json()["items"]

    def poll(self, amount):
        self.record.update(
            amount_paid=amount,
            status="paid" if amount == 200 else "partially_paid",
            updated_at=now().isoformat(),
        )
        invoice = {"success": True, "data": self.record}
        payment = {
            "invoice_id": self.key,
            "amount": amount,
            "id": "p",
            "created_at": now().isoformat(),
        }
        ProviderLink.objects.update(due=now())
        with patch(
            "core.connections.exchange",
            side_effect=[
                self.me,
                invoice,
                {"success": True, "data": [payment]},
                invoice,
            ],
        ) as get:
            call_command("process_workflows")
            self.assertEqual(
                [x.args[1] for x in get.call_args_list],
                [
                    "/api/v1/auth/me",
                    f"/api/v1/invoices/{self.key}",
                    f"/api/v1/invoices/{self.key}/payments",
                    f"/api/v1/invoices/{self.key}",
                ],
            )

    def test_stored_readiness(self):
        url = self.url + "?view=readiness"

        def read():
            with (
                patch("core.connections.exchange") as external,
                patch("core.provider_sync.history") as history,
                patch("core.discovery_jobs.choices") as choices,
            ):
                response = self.client.get(url, secure=True)
                external.assert_not_called()
                history.assert_not_called()
                choices.assert_not_called()
            self.assertEqual(response.status_code, 200)
            self.assertIn("no-store", response["Cache-Control"])
            self.assertNotIn(self.key.encode(), response.content)
            return response.json()["items"]

        self.enable()
        self.client.force_login(operator())
        self.assertEqual(read(), [])
        self.link()
        self.assertNotIn("credited", read()[0])
        for amount in (0, 75, 200):
            self.poll(amount)
            row = read()[0]
            self.assertEqual(
                (row["total"], row["credited"], row["remaining"]),
                (20000, 100 * amount, 20000 - 100 * amount),
            )
        ProviderLink.objects.update(checked=now() - timedelta(hours=1))
        row = read()[0]
        self.assertTrue(row["stale"])
        self.assertNotIn("remaining", row)
        self.assertNotIn("state", row)
        self.opp.archived = True
        self.opp.save()
        self.assertEqual(self.client.get(url, secure=True).status_code, 403)
        self.assertFalse(Task.objects.exists() or Signal.objects.exists())
        verify()

    def test_finance_reads_only_current_undated_observations(self):
        from finance.calculations import read_evidence
        self.enable()
        self.client.force_login(operator())
        self.link()
        self.poll(100)
        with patch("core.connections.exchange") as external:
            result = read_evidence(now())
            external.assert_not_called()
        self.assertEqual(result["undated"],10000)
        self.assertIsNone(result["collections"])
        self.assertIn("payment_date_missing",result["reasons"])
        self.assertNotIn(self.key,str(result))
        self.poll(100)
        self.assertEqual(read_evidence(now())["undated"],10000)
        import uuid
        self.client.force_login(self.owner)
        projects=[Project.objects.create(customer=self.customer,name=n,kind="Infrastructure") for n in ("Lab","Field")]
        payment=read_evidence(now())["payments"][0]
        def allocate(amount,version=0):
            return self.client.post("/api/finance",dict(action="paymentReview",intent=str(uuid.uuid4()),
                identity=payment["identity"],snapshot=str(payment["snapshot"]),version=version,reason="Reviewed invoice",
                splits=[dict(kind="project",id=str(projects[0].pk),amount=amount),
                        dict(kind="project",id=str(projects[1].pk),amount="40")]),secure=True,content_type="application/json")
        self.assertEqual(allocate("61").status_code,400)
        self.assertEqual(allocate("50").status_code,200)
        self.assertEqual(allocate("60").status_code,409)
        self.assertEqual(read_evidence(now())["payments"][0]["remainder"],1000)
        response=self.client.post("/api/finance",dict(action="summary",project=str(projects[0].pk)),secure=True,content_type="application/json")
        self.assertEqual(response.json()["evidence"]["undated"],5000)
        self.assertIsNone(response.json()["contribution"])
        self.assertEqual(allocate("60",1).status_code,200)
        self.assertEqual(read_evidence(now())["undated"],10000)
        self.assertEqual(read_evidence(now())["payments"][0]["remainder"],0)
        from django.test import Client
        self.client = Client()
        self.client.force_login(self.owner)
        with patch("core.connections.exchange") as exchange:
            def report(**body):
                return self.client.post("/api/finance",body,secure=True,content_type="application/json")
            business=report(action="summary").json()
            self.assertEqual(business["evidence"]["undated"],10000)
            self.assertIsNone(business["evidence"]["collections"])
            csv=report(action="download",preview=business["preview"])
            self.assertEqual(csv.status_code,200)
            self.assertIn(b"100.00",csv.content)
            self.assertIn(b"payment_date_missing",csv.content)
            exchange.assert_not_called()

    def test_lifecycle(self):
        self.link(400)
        self.enable()
        self.client.force_login(operator())
        self.link(400, key="https://fixture.test")
        self.link(409, version=9)
        self.link()
        self.link()
        self.link(409, purpose="balance")
        self.assertEqual(ProviderLink.objects.count(), 1)
        self.poll(100)
        self.assertIn("100.00", self.rows()[0]["detail"])
        self.assertEqual(self.rows()[0]["payments"], ["USD 100.00"])
        self.assertEqual(self.rows()[0]["provider"], "inkvoice")
        self.assertEqual(self.rows()[0]["kind"], "invoice")
        self.poll(200)
        row = self.rows()[0]
        self.assertEqual(row["state"], "paid")
        self.post(409, action="refresh", id=row["id"], revision=1)
        self.post(action="refresh", id=row["id"], revision=row["version"])
        self.poll(100)
        self.assertEqual(self.rows()[0]["state"], "partially_paid")
        self.assertFalse(Task.objects.exists() or Signal.objects.exists())
        self.assertFalse(InboxStream.objects.filter(provider="gmail").exists())
        self.assertNotIn(
            self.key.encode(), bytes(ProviderLink.objects.get().binding.original)
        )
        self.assertFalse(InboxItem.objects.exclude(status="Archived").exists())
        self.assertEqual(self.client.get(fixtures.URL, secure=True).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(self.url, secure=True).status_code, 403)
        verify()

    def test_cutoff_account_and_pause(self):
        self.enable()
        row = self.link(purpose="quote")["items"][0]
        self.record.update(
            created_at=(now() - timedelta(days=1)).isoformat(), status="accepted"
        )
        with patch(
            "core.connections.exchange",
            side_effect=[self.me, {"success": True, "data": self.record}],
        ):
            sync.tick("inkvoice")
        self.assertIn("window", self.rows()[0]["problem"])
        self.assertIsNone(ProviderLink.objects.get().snapshot)
        self.post(action="refresh", id=row["id"], revision=2)
        with patch(
            "core.connections.exchange",
            return_value={"success": True, "data": {**self.user, "id": 2}},
        ) as calls:
            sync.tick("inkvoice")
            self.assertEqual(calls.call_count, 1)
        self.assertIn("account changed", self.rows()[0]["problem"])
        self.send("inkvoice", "pause", 3)
        self.assertFalse(self.rows()[0]["enabled"])
        sync.tick("inkvoice")
        self.transport.assert_not_called()
        self.post(action="unlink", id=row["id"], revision=4)
        self.assertEqual(self.rows(), [])
        verify()

    def test_concurrent_removal(self):
        self.enable()
        row = self.link()["items"][0]
        cfg = sync.configuration("inkvoice")
        job = sync.claim(cfg[1])
        self.assertIsNone(sync.claim(cfg[1]))
        self.post(action="unlink", id=row["id"], revision=row["version"])
        sync.commit(cfg, job, {"state": "paid"}, "", None)
        self.assertIsNone(ProviderLink.objects.get().snapshot)
        self.assertFalse(ProviderLink.objects.get().active)

    def test_independent_retries_and_signature(self):
        self.enable()
        self.enable("docuseal")
        self.link()
        self.link(key="123", purpose="agreement")
        doc = {
            "id": 123,
            "status": "completed",
            "submitters": [
                {"id": 2, "status": "completed", "created_at": now().isoformat()}
            ],
            "created_at": self.record["created_at"],
            "updated_at": now().isoformat(),
        }
        with patch(
            "core.connections.exchange",
            side_effect=[connections.RetryLater("Busy", 300), self.user, doc],
        ):
            call_command("process_workflows")
        self.assertIn("1 of 1", self.rows()[1]["detail"])
        self.assertTrue(self.rows()[0]["problem"])
        job = ProviderLink.objects.get(stream__provider="inkvoice")
        self.assertGreater(job.due, now() + timedelta(minutes=4))
        ProviderLink.objects.update(due=now())
        with patch(
            "core.connections.exchange",
            side_effect=[connections.RetryLater("Busy"), self.user, doc],
        ):
            call_command("process_workflows")
        job.refresh_from_db()
        self.assertGreater(job.due, now() + timedelta(seconds=230))
        self.assertEqual(job.failures, 2)
        self.assertEqual(
            ProviderLink.objects.get(stream__provider="docuseal").version, 2
        )
        self.assertFalse(Task.objects.exists())
        verify()

    def test_scoped_records(self):
        self.enable()
        project = Project.objects.create(
            customer=self.customer, name="Studio", kind="Infrastructure"
        )
        ticket = Record.objects.create(
            customer=self.customer,
            kind="ticket",
            number=1,
            status="New",
            priority="High",
            intent="t",
        )
        order = Record.objects.create(
            customer=self.customer,
            kind="order",
            ticket=ticket,
            number=2,
            status="Draft",
            priority="High",
            intent="o",
        )
        for index, (kind, row) in enumerate(
            [("ticket", ticket), ("order", order), ("project", project)]
        ):
            self.url = f"/api/provider-links/{kind}/{row.pk}"
            self.link(key=str(index) * 32)
        order.revision += 1
        order.version += 1
        order.save()
        self.customer.status = "Do Not Engage"
        self.customer.save()
        for _ in range(3):
            sync.tick("inkvoice")
        self.transport.assert_not_called()
        self.assertEqual(ProviderLink.objects.filter(problem=sync.STALE).count(), 3)

    def test_quote_replay_and_outage(self):
        self.enable()
        self.link(purpose="quote")
        self.record.update(
            status="accepted", items=[{"description": "Synthetic scope"}]
        )

        def poll(result):
            ProviderLink.objects.update(due=now())
            with patch("core.connections.exchange", side_effect=[self.me, result]):
                sync.tick("inkvoice")
            return self.rows()[0]

        source = {"success": True, "data": self.record}
        row = poll(source)
        self.assertEqual(row["state"], "accepted")
        self.assertEqual(len(poll(source)["history"]), 1)
        self.assertNotIn("Synthetic scope", str(row))
        self.record["items"][0]["description"] = "Revised"
        self.assertEqual(len(poll(source)["history"]), 2)
        failed = poll(connections.RetryLater("Unavailable"))
        self.assertEqual(failed["state"], "accepted")
        self.assertTrue(failed["stale"])
        poll(connections.RetryLater("Unavailable"))
        job = ProviderLink.objects.get()
        self.assertIsNotNone(job.due)
        with patch("core.provider_sync.now", return_value=job.due), patch(
            "core.connections.exchange", side_effect=[self.me, source]
        ):
            self.assertTrue(sync.tick("inkvoice"))
        job.refresh_from_db()
        self.assertEqual((job.failures, job.problem), (0, ""))
        self.assertEqual(job.due, job.checked + timedelta(minutes=1))
        self.record["customer_id"] = "Different"
        self.assertIn("identity", poll(source)["problem"])
        self.assertFalse(Signal.objects.exists())
        verify()

    def test_expired_worker_and_resume(self):
        self.enable()
        self.link()
        stream = InboxStream.objects.get()
        previous = sync.claim(stream)
        ProviderLink.objects.update(due=now())
        self.poll(200)
        sync.commit(
            sync.configuration("inkvoice"), previous, None, "Late failure", None
        )
        self.assertEqual(self.rows()[0]["problem"], "")
        self.send("inkvoice", "pause", 3)
        with patch("core.connections.exchange", return_value=self.me):
            self.send("inkvoice", "enable", 4)
        self.assertEqual(InboxStream.objects.get().activation, stream.activation)
        self.assertTrue(self.rows()[0]["enabled"])
        self.customer.status = "Archived"
        self.customer.save()
        self.assertEqual(self.rows()[0]["history"], [])
        self.assertNotIn(self.key, str(self.rows()))

    def test_timestamp_policy(self):
        from .provider_contracts import ReviewRequired

        with self.assertRaises(ReviewRequired):
            sync.timestamp("2026-01-01 00:00:00", False)
        value = sync.timestamp("2026-01-01 00:00:00", True)
        self.assertEqual(value.isoformat(), "2026-01-01T00:00:00+00:00")
        with self.assertRaises(ReviewRequired):
            sync.timestamp("2026-01-01", True)

    def test_website_payment_first(self):
        self.website_trial(payment_first=True)

    def test_website_signatures_first(self):
        self.website_trial(payment_first=False)

    def website_trial(self, *, payment_first):
        """Feed synthetic independent evidence to the real scheduled reconciler."""
        from base64 import b64encode
        from uuid import uuid4

        from workflows.models import Recipe
        from workflows.test_rules import outcome, spec

        from . import kickoff as gate
        from .inbox import store

        self.enable()
        self.enable("docuseal")
        quote_id = "b" * 32
        self.link(key=quote_id, purpose="quote")
        self.link()
        self.link(key="73", purpose="agreement")
        ink = InboxStream.objects.get(provider="inkvoice")
        doc = InboxStream.objects.get(provider="docuseal")
        stamp = self.record["created_at"]
        quote = {
            **self.record,
            "id": quote_id,
            "items": [{"description": "JO7-01 static website"}],
            "total": 400,
            "status": "draft",
        }
        invoice = {**self.record, "amount_paid": 0, "status": "draft"}
        parties = [{"id": i, "status": "pending", "created_at": stamp} for i in (1, 2)]
        agreement = {
            "id": 73,
            "status": "pending",
            "submitters": parties,
            "created_at": stamp,
            "updated_at": stamp,
        }
        payments = []

        def fetch(host, path, headers):
            if path == "/api/user":
                return self.user
            if path == "/api/submissions/73":
                return agreement
            if path == "/api/v1/auth/me":
                return self.me
            return {
                "success": True,
                "data": {
                    f"/api/v1/quotes/{quote_id}": quote,
                    f"/api/v1/invoices/{self.key}": invoice,
                    f"/api/v1/invoices/{self.key}/payments": payments,
                }[path],
            }

        def cycle():
            ProviderLink.objects.update(due=now())
            with patch("core.connections.exchange", side_effect=fetch) as reads:
                call_command("process_workflows")
                self.assertEqual(reads.call_count, 8)
            jobs = ProviderLink.objects.all()
            self.assertTrue(all(j.snapshot_id and not j.problem for j in jobs))
            return {
                sync.binding(j)["purpose"]: sync.reveal(
                    j.snapshot, j.snapshot.original
                )["facts"]
                for j in jobs
            }

        baseline = cycle()
        self.assertEqual(
            [baseline[k]["state"] for k in ("quote", "deposit", "agreement")],
            ["draft", "draft", "pending"],
        )
        rev = baseline["quote"]["revision"]
        customer = baseline["quote"]["customer"]
        roles = (("Buyer", "1"), ("Supplier", "2"))
        scope = gate.Scope(
            quote_id,
            rev,
            self.key,
            "73",
            customer,
            "Site",
            roles,
            40000,
            20000,
            "Static",
            False,
            False,
            "eligible",
        )
        self.opp.stage = "Quote Sent"
        self.opp.save()
        self.gate = gate.bind(self.owner, self.opp, ink, doc, scope)
        Recipe.objects.create(
            actor=self.owner,
            series=uuid4(),
            version=1,
            spec=spec(
                outcome("domain", title="Buy domain", condition="Needs domain"),
                outcome("hosting", title="Buy hosting", condition="Needs hosting"),
                outcome(
                    "preview",
                    title="First design preview",
                    unit="Hours",
                    amount=72,
                    anchor="Event",
                ),
                trigger="Website release verified",
            ),
        )

        def evaluate(*, accepted=True, captured=True):
            rows = cycle()
            for link in ProviderLink.objects.all():
                purpose = sync.binding(link)["purpose"]
                row = rows[purpose]
                proof = {
                    "summary": "Synthetic independent verification",
                    "gate": str(self.gate.pk),
                    "snapshot": str(link.snapshot_id),
                    "at": row["updated"],
                    "scope": "Site",
                    "accepted": accepted,
                    "allocated": True,
                    "parties": roles,
                    "signed": b64encode(b"fixture").decode() if captured else "",
                    "audit": b64encode(b"audit").decode(),
                }
                store(
                    link.stream,
                    self.owner,
                    str(uuid4()),
                    f"authority:{self.gate.pk}:{purpose}",
                    "Qualification",
                    proof,
                    "Archived",
                )
            call_command("process_workflows")
            self.gate.refresh_from_db()
            return self.gate.state

        quote.update(status="accepted", updated_at=now().isoformat())
        invoice.update(
            status="partially_paid", amount_paid=100, updated_at=now().isoformat()
        )
        payments.append(
            {"id": "first", "invoice_id": self.key, "amount": 100, "created_at": stamp}
        )
        parties[0]["status"] = "completed"
        cycle()
        self.opp.refresh_from_db()
        self.assertEqual(self.opp.stage, "Quote Sent")
        self.assertFalse(Task.objects.exists())
        self.assertIn("deposit", evaluate())
        self.opp.refresh_from_db()
        self.assertEqual(self.opp.stage, "Agreement Pending")
        self.assertFalse(Task.objects.exists())

        def paid():
            payments.append({**payments[0], "id": "second"})
            invoice.update(status="paid", amount_paid=200, updated_at=now().isoformat())

        def signed():
            parties[1]["status"] = "completed"
            agreement.update(status="completed", updated_at=now().isoformat())

        first, last = (paid, signed) if payment_first else (signed, paid)
        first()
        self.assertIn("signers" if payment_first else "deposit", evaluate())
        last()
        self.assertIn("acceptance", evaluate(accepted=False))
        self.assertIn("audit", evaluate(captured=False))
        self.assertEqual(evaluate(), gate.READY)
        self.opp.refresh_from_db()
        self.assertEqual(self.opp.stage, "Accepted")
        self.assertFalse(Task.objects.exists())
        response = self.client.post(
            "/api/projects",
            {
                "action": "create",
                "name": "JO7-01",
                "customer": str(self.customer.pk),
                "kind": "Website",
                "status": "Planning",
                "origin": str(self.opp.pk),
                "confirmed": True,
                "domain": "example.org",
                "siteName": "Studio",
                "platform": "Static",
                "scope": "Site",
                "milestones": [],
            },
            secure=True,
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200)
        self.gate.refresh_from_db()
        self.assertEqual(evaluate(), gate.RELEASED)
        self.assertEqual(Signal.objects.count(), 1)
        self.assertEqual(Task.objects.count(), 3)
        self.assertEqual(
            Task.objects.get(config__key="preview").deadline,
            self.gate.eligible + timedelta(hours=72),
        )
        self.assertEqual(
            self.client.get(self.url, secure=True).json()["workflow"], gate.RELEASED
        )
        version = self.gate.version
        call_command("process_workflows")
        self.gate.refresh_from_db()
        self.assertEqual(self.gate.version, version)
        if payment_first:
            agreement.update(status="declined", updated_at=now().isoformat())
            self.assertIn("signers", evaluate())
            self.assertEqual(Task.objects.filter(state="On hold").count(), 3)
            signed()
            self.assertIn("Review", evaluate())
        payments.pop()
        invoice.update(
            status="partially_paid", amount_paid=100, updated_at=now().isoformat()
        )
        self.assertIn("deposit", evaluate())
        self.assertEqual(Task.objects.filter(state="On hold").count(), 3)
        ProviderLink.objects.filter(stream=doc).update(
            checked=now() - timedelta(minutes=6)
        )
        call_command("process_workflows")
        self.gate.refresh_from_db()
        self.assertIn("Refresh", self.gate.state)
        self.send("docuseal", "pause", 3)
        call_command("process_workflows")
        self.gate.refresh_from_db()
        self.assertIn("access", self.gate.state)
        self.assertEqual(Task.objects.filter(state="On hold").count(), 3)
        self.assertEqual(Signal.objects.count(), 1)
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.status, "Prospect")
        self.transport.assert_not_called()
        verify()

    def test_verified_inkvoice_reconciliation(self):
        from . import discovery_jobs as jobs
        from .models import DiscoveryScan

        with patch("core.provider_sync.now", return_value=now() - timedelta(hours=1)):
            self.enable()
        self.send("inkvoice", "discover", 3)
        self.link(purpose="quote")
        self.link(purpose="invoice", key="b" * 32)
        with patch(
            "core.connections.exchange",
            side_effect=[self.me, connections.Missing("Not found")],
        ):
            sync.tick("inkvoice")
        with patch(
            "core.connections.exchange",
            side_effect=[
                self.me,
                {
                    "success": True,
                    "data": dict(
                        self.record, id="b" * 32, created_at="2026-01-01 00:00:00"
                    ),
                },
                {"success": True, "data": {}},
            ],
        ):
            sync.tick("inkvoice")
        self.assertEqual(ProviderLink.objects.filter(due=None).count(), 2)
        stamp = now().strftime("%Y-%m-%d %H:%M:%S")
        quote = dict(self.record, created_at=stamp, updated_at=stamp, status="draft")
        invoice = dict(quote, id="b" * 32, amount_paid=0)

        def transport(host, path, headers=None):
            if path.endswith("/me"):
                return self.me
            if path.endswith("/config"):
                self.assertIsNone(headers)
                return {
                    "success": True,
                    "data": {"server": {"version": "0.7.1", "api_level": 1}},
                }
            row = quote if "/quotes" in path else invoice
            if "?" in path:
                return {
                    "success": True,
                    "data": {"items": [row], "total": 1, "page": 1, "limit": 20},
                }
            return {"success": True, "data": [] if path.endswith("/payments") else row}

        with patch("core.connections.exchange", side_effect=transport):
            jobs.run("inkvoice")
            jobs.run("inkvoice")
            self.assertFalse(DiscoveryScan.objects.exclude(problem="").exists())
            self.assertEqual(ProviderLink.objects.filter(due__isnull=False).count(), 2)
            sync.run("inkvoice")
        self.assertEqual([row["state"] for row in self.rows()], ["draft", "draft"])
        self.assertFalse(ProviderLink.objects.exclude(problem="").exists())

    def test_missing_quote_never_reassigned(self):
        from . import discovery_jobs as jobs

        self.enable()
        self.send("inkvoice", "discover", 3)
        self.link(purpose="quote")
        with patch(
            "core.connections.exchange",
            side_effect=[self.me, connections.Missing("404")],
        ):
            sync.tick("inkvoice")
        with patch(
            "core.connections.exchange",
            side_effect=[
                self.me,
                {
                    "success": True,
                    "data": {"items": [], "total": 0, "page": 1, "limit": 20},
                },
            ],
        ):
            jobs.run("inkvoice")
        job = ProviderLink.objects.get()
        self.assertEqual(job.problem, jobs.ABSENT)
        self.assertEqual(sync.binding(job)["key"], self.key)
        self.assertIsNone(job.due)

    def test_agreement_titles_and_classification(self):
        self.enable("docuseal")
        project = Project.objects.create(
            customer=self.customer, name="Second site", kind="Infrastructure"
        )
        url = f"/api/customer-agreements/{self.customer.pk}"
        for index in range(2):
            if index:
                self.url = f"/api/provider-links/project/{project.pk}"
            self.link(key=str(index + 1), purpose="agreement")
            stamp = now().isoformat()
            data = {
                "id": index + 1,
                "name": None,
                "template": {"name": "Scope of Work"},
                "created_at": stamp,
                "updated_at": stamp,
                "status": "pending",
                "submitters": [
                    {
                        "id": 42,
                        "created_at": stamp,
                        "status": "pending",
                        "documents": [
                            {"name": "Site.pdf", "url": "https://hidden.test/private"}
                        ],
                    }
                ],
            }
            with patch("core.connections.exchange", side_effect=[self.user, data]):
                sync.tick("docuseal")

        def items():
            return self.client.get(url, secure=True).json()["items"]

        rows = items()
        self.assertEqual({r["context"] for r in rows}, {"Site", "Second site"})
        self.assertEqual([r["group"] for r in rows], ["Scope of work"] * 2)
        self.assertEqual(rows[0]["documents"], ["Site.pdf"])
        self.assertNotIn("hidden.test", str(rows))
        item = self.rows()[0]
        change = {
            "action": "classify",
            "id": item["id"],
            "revision": item["version"],
            "category": "acceptance",
        }
        self.post(**change)
        self.post(409, **change)
        self.assertEqual(items()[0]["group"], "Project acceptance")
        data.update(name="Updated scope of work", updated_at=now().isoformat())
        ProviderLink.objects.filter(pk=item["id"]).update(due=now())
        with patch("core.connections.exchange", side_effect=[self.user, data]):
            sync.tick("docuseal")
        self.assertEqual(items()[0]["title"], "Updated scope of work")
        self.assertEqual(items()[0]["group"], "Project acceptance")
        self.customer.status = "Do Not Engage"
        self.customer.save()
        self.assertEqual(self.client.get(url, secure=True).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(url, secure=True).status_code, 403)
        verify()

    def test_checked_invoice_anchors_new_quote_and_retires_only_empty_pointer(self):
        from . import discovery_jobs as jobs
        from .models import DiscoveryScan

        self.customer.name = "JO7-01 Studio"
        self.customer.save()
        self.enable()
        self.link()
        self.poll(100)
        invoice = ProviderLink.objects.get()
        self.link(purpose="quote", key="b" * 32)
        old = ProviderLink.objects.exclude(pk=invoice.pk).get()
        with patch(
            "core.connections.exchange",
            side_effect=[self.me, connections.Missing("404")],
        ):
            sync.tick("inkvoice")
        self.send("inkvoice", "discover", 3)
        quote = dict(
            self.record,
            id="c" * 32,
            status="draft",
            quote_number="QT-1",
            customer_name="J07-01 Studio",
            customer_email="buyer@example.test",
            items=[{"description": self.opp.name}],
            total=400,
        )
        listing = {
            "success": True,
            "data": {"items": [quote], "total": 1, "page": 1, "limit": 20},
        }
        detail = {"success": True, "data": quote}

        def scan(*extra):
            DiscoveryScan.objects.filter(kind="quote").update(
                due=now() - timedelta(minutes=1)
            )
            with patch(
                "core.connections.exchange", side_effect=[self.me, listing, *extra]
            ):
                jobs.run("inkvoice")

        scan(detail)
        old.refresh_from_db()
        self.assertEqual(old.problem, jobs.ABSENT)
        replacement = ProviderLink.objects.exclude(pk__in=[invoice.pk, old.pk]).get()
        self.assertTrue(sync.binding(replacement)["automatic"])
        scan()
        old.refresh_from_db()
        self.assertTrue(old.active)
        with patch("core.connections.exchange", side_effect=[self.me, detail]):
            sync.tick("inkvoice")
        replacement.refresh_from_db()
        self.assertIsNotNone(replacement.checked)
        scan()
        old.refresh_from_db()
        self.assertTrue(sync.present(replacement, {invoice.stream_id})["nameWarning"])
        self.assertFalse(old.active)
        self.assertEqual(sync.binding(old)["key"], "b" * 32)
        self.assertEqual(sync.history(old)[0]["action"], "unlink")
        self.assertEqual(ProviderLink.objects.filter(active=True).count(), 2)
        from . import billing_sync

        self.send("inkvoice", "publishCustomers", 4)
        self.customer.status = "Client"
        self.customer.email = "changed@example.test"
        self.customer.save()
        billing_sync.enqueue(
            self.customer, self.owner, {"status": ["Prospect", "Client"]}
        )
        with patch(
            "core.connections.exchange",
            side_effect=[
                self.me,
                {
                    "success": True,
                    "data": {"server": {"version": "0.7.1", "api_level": 1}},
                },
                {"success": True, "data": {"items": [], "total": 0, "page": 1}},
            ],
        ) as transport:
            billing_sync.run()
        self.assertIn("already links", billing_sync.BillingSync.objects.get().problem)
        self.assertEqual(transport.call_count, 3)
        self.assertIsNone(
            jobs.assess("quote", dict(quote, customer_id="unrelated"), invoice.stream)[
                0
            ]
        )
        Customer.objects.create(name="Other", kind="Business", status="Client")
        self.assertIsNone(
            jobs.assess("quote", dict(quote, customer_name="Other"), invoice.stream)[0]
        )
        Customer.objects.create(
            name="Another",
            kind="Business",
            status="Prospect",
            email=quote["customer_email"],
        )
        self.assertIn(
            "different customers", jobs.assess("quote", quote, invoice.stream)[1]
        )
        verify()

    def test_synthetic_evidence(self):
        self.synthetic_evidence()

    def test_synthetic_kickoff(self):
        self.synthetic_evidence("passed")

    def test_synthetic_stages(self):
        self.synthetic_evidence("draft")

    def test_template_infrastructure(self):
        self.synthetic_evidence("draft", "Infrastructure")

    def test_template_website(self):
        self.synthetic_evidence("draft", "Website")

    def test_project_execution(self):
        self.synthetic_evidence("draft", "Infrastructure", delivery=True)

    def synthetic_evidence(self, enable_at=None, category=None, delivery=False):
        from customers.models import Contact, Person
        from files.tests import picture

        from . import evidence_trial as trial
        from .models import BillingSync, WebsiteGate

        self.enable()
        self.enable("docuseal")

        def workflow(action, status=200, **fields):
            response = self.client.post(
                "/api/workflows",
                {"action": action, **fields},
                secure=True,
                content_type="application/json",
            )
            self.assertEqual(response.status_code, status, response.content[:200])
            return response.json()

        email = "signer@example.test" if category else trial.EMAIL
        self.customer.email = (
            "studio@example.test" if category else "jo7-02@example.com"
        )
        self.customer.save()
        Contact.objects.create(
            customer=self.customer,
            person=Person.objects.create(name="Taylor Example", email=email),
        )
        self.opp.stage = "New Inquiry"
        self.opp.name = "Synthetic install" if category else trial.JOB
        self.opp.save()
        BillingSync.objects.create(
            customer=self.customer,
            stream=InboxStream.objects.get(provider="inkvoice"),
            identity=sync.digest("fixture"),
            checked=now(),
        )
        stamp = self.record["created_at"]
        invoice = {
            **self.record,
            "status": "draft",
            "amount_paid": 0,
            "items": [{"description": self.opp.name}],
            "customer_name": self.customer.name,
            "customer_email": self.customer.email,
        }
        quote = {**invoice, "id": "b" * 32, "total": 400}
        if category:
            quote["total"] = 800
            invoice["items"] = [{"description": self.opp.name + " [Deposit]"}]
        party = {
            "id": 1,
            "name": "Taylor Example",
            "role": "Taylor Example",
            "email": email,
            "status": "pending",
            "created_at": stamp,
        }
        doc = {
            "id": 73,
            "name": "Scope of Work - " + self.opp.name,
            "created_at": stamp,
            "updated_at": stamp,
            "submitters": [party],
            "status": "pending",
        }
        payments = []
        for purpose, row in (
            ("deposit" if category else "invoice", invoice),
            ("quote", quote),
            ("agreement", doc),
        ):
            sync.add(
                self.opp,
                "opportunity",
                {"purpose": purpose, "key": str(row["id"]), "automatic": True},
                self.owner,
                "Test discovery",
            )

        extra = {}

        def fetch(host, path, headers):
            if path in extra:
                return (
                    extra[path]
                    if "submissions" in path
                    else {"success": True, "data": extra[path]}
                )
            if path == "/api/user":
                return self.user
            if path == "/api/submissions/73":
                return doc
            if path == "/api/v1/auth/me":
                return self.me
            return {
                "success": True,
                "data": {
                    "/api/v1/quotes/" + quote["id"]: quote,
                    "/api/v1/invoices/" + self.key: invoice,
                    "/api/v1/invoices/" + self.key + "/payments": payments,
                }[path],
            }

        self.enterContext(patch("core.connections.exchange", side_effect=fetch))

        def cycle(expected):
            ProviderLink.objects.filter(active=True).update(due=now())
            call_command("process_workflows")
            response = self.client.get(self.url, secure=True)
            self.assertNotIn(b"/file/", response.content)
            self.assertNotIn(b"JVBER", response.content)
            self.assertIn(
                expected,
                response.json()["trial"],
                list(ProviderLink.objects.values_list("problem", flat=True)),
            )

        def enable():
            if enable_at == "draft":
                self.client.force_login(operator())
            fields = {}
            if category:
                from .synthetic_kickoff import plan

                spec = plan()
                spec.update(
                    category=category,
                    trigger="Synthetic project kickoff",
                    condition="Always",
                    kickoff={
                        "percent": 25,
                        "platform": "WordPress" if category == "Website" else category,
                    },
                )
                for row in spec["rows"]:
                    row["condition"] = "Always"
                if delivery:
                    spec["rows"][1]["deps"] = ["domain"]
                spec["rows"][-1]["amount"] = 48

                def save(version, **kwargs):
                    return workflow(
                        "save",
                        version=version,
                        spec=spec,
                        confirmed=True,
                        reason="Fixture",
                        **kwargs,
                    )

                spec["kickoff"]["percent"] = 50
                old = save(0)
                self.assertEqual(
                    self.client.get(self.url, secure=True).json()["templates"], []
                )
                spec["kickoff"]["percent"] = 25
                new = save(1, series=old["series"])
            revision = self.client.get(self.url, secure=True).json()["activation"]
            self.assertTrue(revision)
            self.post(409, action="synthetic", revision="stale")
            self.post(400, action="synthetic", revision=revision, accepted=True)
            if category:
                self.post(
                    409, action="synthetic", revision=revision, template=old["id"]
                )
                fields["template"] = new["id"]
                self.assertEqual(
                    self.client.get(self.url, secure=True).json()["templates"][0]["id"],
                    new["id"],
                )
            result = self.post(action="synthetic", revision=revision, **fields)
            if category:
                spec["enabled"] = False
                save(2, series=old["series"])
            self.assertIn("deposit", [i["purpose"] for i in result["items"]])
            self.post(409, action="synthetic", revision=revision)
            self.client.force_login(self.owner)

        cycle("Drafts recorded")
        if enable_at == "draft":
            enable()
            quote["status"] = "sent"
            cycle("Drafts recorded")
            self.opp.refresh_from_db()
            self.assertEqual(self.opp.stage, "Quote Sent")
        quote["status"] = "accepted"
        cycle("Quote accepted")
        payments.append(
            {"id": "first", "amount": 100, "invoice_id": self.key, "created_at": stamp}
        )
        invoice.update(status="partially_paid", amount_paid=100)
        cycle("deposit paid" if category else "$100 recorded")
        if enable_at == "draft":
            self.opp.refresh_from_db()
            self.assertEqual(self.opp.stage, "Agreement Pending")
            self.assertFalse(Project.objects.exists())
        doc.update(
            status="completed",
            completed_at=stamp,
            audit_log_url="https://sign.example.test/file/id/audit.pdf",
            documents=[{"url": "https://sign.example.test/file/id/signed.pdf"}],
        )
        party.update(status="completed", completed_at=stamp)
        with patch("core.evidence_trial.HTTPSConnection") as conn:
            response = conn.return_value.getresponse.return_value
            response.status = 302
            cycle("Waiting for a readable signed PDF")
            response.status = 200
            response.getheader.return_value = "application/pdf"
            pdf = picture("PDF")
            response.read.side_effect = [pdf, pdf + b"\n"]
            cycle("deposit paid" if category else "audit PDF archived")
            conn.return_value.request.assert_called_with("GET", "/file/id/audit.pdf")
            payments.append({**payments[0], "id": "second"})
            invoice.update(status="paid", amount_paid=200)
            cycle("rehearsal passed")
            cycle("rehearsal passed")
            self.assertEqual(response.read.call_count, 2)
            self.assertEqual(
                InboxItem.objects.filter(kind__startswith="Trial ").count(),
                4 if category else 5,
            )
            if enable_at:
                if enable_at == "passed":
                    enable()
                    with patch(
                        "core.synthetic_kickoff.emit", side_effect=ValueError("Fixture")
                    ):
                        cycle("rehearsal passed")
                    self.assertFalse(Project.objects.exists())
                    self.assertFalse(Task.objects.exists())
                    self.opp.refresh_from_db()
                    self.assertEqual(self.opp.stage, "New Inquiry")
                cycle("rehearsal passed")
                cycle("rehearsal passed")
                self.opp.refresh_from_db()
                gate = WebsiteGate.objects.get()
                self.assertEqual(gate.state, "Synthetic kickoff complete")
                self.assertEqual(self.opp.stage, "Accepted")
                self.assertEqual(Project.objects.get().origin, self.opp)
                self.assertEqual(Signal.objects.count(), 1)
                self.assertEqual(Task.objects.count(), 3)
                self.assertEqual(
                    Task.objects.get(config__key="preview").deadline,
                    gate.eligible + timedelta(hours=48 if category else 72),
                )
                from workflows import engine

                info = self.client.get(self.url, secure=True).json()
                self.assertEqual(
                    info["syntheticProject"], str(Project.objects.get().pk)
                )
                summary = self.client.get(
                    self.url + "?view=readiness", secure=True
                ).json()
                self.assertEqual(summary["project"]["id"], info["syntheticProject"])
                self.assertTrue(summary["testOnly"])
                self.assertEqual(summary["workflow"], info["workflow"])
                self.assertIsNone(info["activation"])
                self.assertEqual(info["customerVersion"], self.opp.customer.version)
                if delivery:
                    from .inbox import store

                    project = Project.objects.get()
                    self.client.force_login(operator("Delivery"))

                    def act(action, status=200, **fields):
                        return workflow(
                            action,
                            status,
                            project=str(project.pk),
                            reason="Synthetic execution",
                            confirmed=True,
                            **fields,
                        )

                    def control(operation, status=200, opened=True):
                        project.refresh_from_db()
                        return act(
                            "execution",
                            status,
                            operation=operation,
                            version=project.version,
                            open=opened,
                        )

                    def complete(key, status=200):
                        item = Task.objects.get(config__key=key)
                        return act(
                            "edit",
                            status,
                            id=str(item.pk),
                            version=item.version,
                            state="Completed",
                        )

                    self.assertFalse(act("list")["execution"]["enabled"])
                    control("start")
                    act("execution", 409, operation="approval", open=True, version=1)
                    self.assertEqual(
                        Task.objects.get(config__key="hosting").state,
                        "Pending prerequisites",
                    )
                    complete("hosting", 400)
                    self.assertEqual(
                        complete("domain")["execution"]["status"], "In progress"
                    )
                    self.assertEqual(
                        Task.objects.get(config__key="hosting").state, "Ready"
                    )
                    control("change")
                    control("approval")
                    complete("hosting", 400)
                    control("change", opened=False)
                    self.assertEqual(act("list")["execution"]["status"], "On hold")
                    cycle("rehearsal passed")
                    control("approval", opened=False)

                    def dates(rows):
                        project.refresh_from_db()
                        result = self.client.post(
                            "/api/projects",
                            {
                                "action": "edit",
                                "id": str(project.pk),
                                "version": project.version,
                                "status": project.status,
                                "name": project.name,
                                "scope": project.details["scope"],
                                "network": [],
                                "milestones": rows,
                                "checklist": [],
                            },
                            secure=True,
                            content_type="application/json",
                        )
                        self.assertEqual(result.status_code, 200, result.content[:160])
                        return result.json()["milestones"]

                    rows = dates([{"name": "Verify delivery"}])
                    complete("hosting")
                    self.assertEqual(
                        complete("preview")["execution"]["status"], "In progress"
                    )
                    rows[0]["actual"] = now().date().isoformat()
                    rows[0]["expected"] = ""
                    dates(rows)
                    cycle("rehearsal passed")
                    project.refresh_from_db()
                    self.assertEqual(project.status, "In review")
                    self.assertEqual(
                        len(workflow("kickoffs")["rows"][0]["execution"]["issues"]), 2
                    )
                    forged = self.client.post(
                        "/api/projects",
                        {
                            "action": "edit",
                            "id": str(project.pk),
                            "version": project.version,
                            "milestones": [],
                            "checklist": [],
                            "network": [],
                            "name": project.name,
                            "status": "Completed",
                            "scope": project.details["scope"],
                        },
                        secure=True,
                        content_type="application/json",
                    )
                    self.assertEqual(forged.status_code, 400)
                    stamp2 = now().isoformat()
                    acceptance = {
                        **doc,
                        "id": 74,
                        "name": "Project Acceptance - " + self.opp.name,
                        "created_at": stamp2,
                        "updated_at": stamp2,
                        "completed_at": stamp2,
                        "submitters": [
                            {
                                **party,
                                "id": 2,
                                "created_at": stamp2,
                                "completed_at": stamp2,
                            }
                        ],
                    }
                    balance = {
                        **invoice,
                        "id": "d" * 32,
                        "items": [{"description": self.opp.name + " [Balance]"}],
                        "created_at": stamp2,
                        "updated_at": stamp2,
                        "total": 600,
                        "amount_paid": 300,
                        "status": "partially_paid",
                    }
                    final_payments = [
                        {
                            "id": "settlement",
                            "invoice_id": balance["id"],
                            "amount": 300,
                            "created_at": stamp2,
                        }
                    ]
                    extra.update(
                        {
                            "/api/submissions/74": acceptance,
                            "/api/v1/invoices/" + balance["id"]: balance,
                            "/api/v1/invoices/"
                            + balance["id"]
                            + "/payments": final_payments,
                        }
                    )
                    discovery = store(
                        gate.signing,
                        self.owner,
                        "test-acceptance",
                        "test",
                        "Discovery",
                        {
                            "summary": "Test",
                            "documentTitle": acceptance["name"],
                            "key": "74",
                            "kind": "submission",
                        },
                        "Archived",
                    )
                    for purpose, row in (
                        ("agreement", acceptance),
                        ("balance", balance),
                    ):
                        sync.add(
                            self.opp,
                            "opportunity",
                            {
                                "purpose": purpose,
                                "key": str(row["id"]),
                                "automatic": True,
                                "evidence": str(discovery.pk)
                                if purpose == "agreement"
                                else None,
                            },
                            self.owner,
                            "Test discovery",
                        )
                    self.assertFalse(act("list")["execution"]["held"])
                    self.assertIn(
                        "rehearsal passed",
                        self.client.get(self.url, secure=True).json()["trial"],
                    )
                    response.read.side_effect = [pdf + b"\n\n", pdf + b"\n\n\n"]
                    cycle("rehearsal passed")
                    self.assertEqual(
                        InboxItem.objects.filter(kind="Acceptance PDFs").count(), 1
                    )
                    result = act("list")["execution"]
                    self.assertEqual(result["status"], "In review")
                    self.assertEqual(len(result["issues"]), 1, result)
                    balance.update(status="paid", amount_paid=600)
                    final_payments.append({**final_payments[0], "id": "remaining"})
                    cycle("rehearsal passed")
                    cycle("rehearsal passed")
                    self.assertEqual(act("list")["execution"]["status"], "Completed")
                    self.assertEqual(
                        InboxItem.objects.filter(kind="Synthetic closeout").count(), 1
                    )
                    self.assertFalse(act("list")["execution"]["held"])
                    final_payments[0]["id"] = "replacement"
                    cycle("rehearsal passed")
                    self.assertTrue(act("list")["execution"]["held"])
                    changed = workflow("kickoffs")["rows"][0]
                    self.assertNotIn("token", changed)
                    self.assertTrue(changed.get("issue"))
                    self.assertEqual(Task.objects.filter(state="Completed").count(), 3)
                    final_payments[0]["id"] = "settlement"
                    cycle("rehearsal passed")
                    entry = workflow("kickoffs")["rows"][0]
                    self.assertIn("token", entry)
                    workflow(
                        "resume",
                        id=entry["id"],
                        token=entry["token"],
                        reason="Restored original balance payment",
                    )
                    self.assertFalse(act("list")["execution"]["held"])
                    self.assertEqual(act("list")["execution"]["status"], "Completed")
                    self.assertEqual(
                        InboxItem.objects.filter(kind="Synthetic closeout").count(), 1
                    )
                    verify()
                    return
                task = Task.objects.get(config__key="domain")
                with (
                    patch("core.provider_sync.configuration", return_value=None),
                    self.assertRaises(ValueError),
                ):
                    engine.edit(
                        task,
                        self.owner,
                        {"version": task.version, "state": "Completed"},
                        "Disconnected",
                    )
                engine.edit(
                    task,
                    self.owner,
                    {"version": task.version, "state": "Completed"},
                    "Synthetic task complete",
                )
                manual = category == "Website"
                if manual:
                    preview = Task.objects.get(config__key="preview")
                    engine.edit(
                        preview,
                        self.owner,
                        {"version": preview.version, "state": "On hold"},
                        "Manual hold",
                    )
                payments[0]["id"] = "other"
                if category:
                    self.assertEqual(Project.objects.get().kind, category)
                cycle("changed since" if category else "changed or missing")
                self.assertNotIn("token", workflow("kickoffs")["rows"][0])
                self.assertEqual(Task.objects.filter(state="On hold").count(), 2)
                self.assertEqual(Task.objects.filter(state="Completed").count(), 1)
                payments[0]["id"] = "first"
                cycle("changed since verification")
                self.assertEqual(Task.objects.filter(state="On hold").count(), 2)
                held = Task.objects.get(config__key="hosting")
                with self.assertRaises(ValueError):
                    engine.edit(
                        held,
                        self.owner,
                        {"version": held.version, "state": "Completed"},
                        "Attempt after hold",
                    )
                entry = workflow("kickoffs")["rows"][0]
                self.assertEqual(entry["count"], 1 if manual else 2)
                workflow(
                    "resume", 400, id=entry["id"], token=entry["token"], reason=42
                )
                if category:
                    self.customer.refresh_from_db()
                    self.customer.status = "Do Not Engage"
                    self.customer.version += 1
                    self.customer.save()
                    self.assertEqual(workflow("kickoffs")["rows"], [])
                    workflow(
                        "resume",
                        403,
                        id=entry["id"],
                        token=entry["token"],
                        reason="Restricted",
                    )
                    self.customer.status = "Prospect"
                    self.customer.version += 1
                    self.customer.save()
                    workflow(
                        "resume",
                        409,
                        id=entry["id"],
                        token=entry["token"],
                        reason="Expired review",
                    )
                    entry = workflow("kickoffs")["rows"][0]
                fields = {"id": entry["id"], "reason": "Reviewed restored payment"}
                workflow("resume", 409, token="stale", **fields)
                workflow("resume", token=entry["token"], **fields)
                workflow("resume", 409, token=entry["token"], **fields)
                call_command("process_workflows")
                self.assertEqual(
                    Task.objects.filter(state="Ready").count(), 1 if manual else 2
                )
                if manual:
                    preview.refresh_from_db()
                    self.assertEqual(preview.state, "On hold")
                    self.assertEqual(
                        preview.deadline, gate.eligible + timedelta(hours=48)
                    )
                self.assertEqual(Task.objects.filter(state="Completed").count(), 1)
                self.assertEqual(Project.objects.count(), 1)
                self.assertEqual(Signal.objects.count(), 1)
                verify()
                return
            payments[0]["id"] = "other"
            cycle("changed or missing")
            quote["items"] = [{"description": self.opp.name, "changed": True}]
            cycle("changed test documents")
            link = ProviderLink.objects.get(stream__provider="docuseal")
            self.post(action="unlink", id=str(link.pk), revision=link.version)
            cycle("exactly one")
        verify()
        self.assertFalse(WebsiteGate.objects.exists())
        self.assertFalse(Task.objects.exists())
        self.assertFalse(Project.objects.exists())

    def test_pdf_boundary(self):
        from . import evidence_trial as trial

        with patch("core.evidence_trial.HTTPSConnection") as conn:
            for url in (
                "https://example.com/file/id/a.pdf",
                "https://sign.example.test/api/user",
                "https://sign.example.test/file/id/%2F",
                "https://sign.example.test/file/id/name?key=x",
                "http://sign.example.test/file/id/name",
            ):
                with self.assertRaises(ValueError):
                    trial.download(url)
            conn.assert_not_called()
            res = conn.return_value.getresponse.return_value
            res.status = 200
            res.getheader.return_value = "application/pdf"
            res.read.return_value = b"%PDF-" + bytes(trial.LIMIT)
            with self.assertRaises(ValueError):
                trial.download("https://sign.example.test/file/id/a.pdf")
            res.read.assert_called_once_with(trial.LIMIT + 1)
