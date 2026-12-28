"""Normalized synthetic facts. No installed provider or credential access."""

from dataclasses import replace
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from customers.models import Customer, Opportunity
from django.test import TransactionTestCase
from django.utils.timezone import now
from foundation.ledger import verify
from foundation.overview import dashboard
from foundation.policy import Conflict
from workflows import engine
from workflows.models import Recipe, Signal, Task
from workflows.test_rules import outcome, spec

from . import connections
from . import kickoff as k
from .models import InboxItem, InboxStream
from .provider_contracts import ReviewRequired
from .test_connections import Protected


class WebsiteFixture(Protected):
    def setUp(self):
        super().setUp()
        self.make_opportunity()
        start = now() - timedelta(days=7)
        ink, doc = [
            InboxStream.objects.create(provider=name, account=uuid4(), activation=start)
            for name in ("inkvoice", "docuseal")
        ]
        scope = k.Scope(
            "q1",
            "r2",
            "i2",
            "33",
            "customer",
            "Site",
            (("Buyer", "1"), ("Supplier", "2")),
            40000,
            20000,
            "Static",
            False,
            False,
            "eligible",
        )
        self.gate = k.bind(self.owner, self.opp, ink, doc, scope)
        self.quote = k.Fact(
            str(ink.account),
            "q1",
            start,
            "Site",
            "accepted",
            start,
            "customer",
            "r2",
            "USD",
            40000,
            authenticated=True,
            precise=True,
            customer_accepted=True,
        )
        self.invoice = replace(
            self.quote,
            external_id="i2",
            state="paid",
            occurred=start + timedelta(hours=1),
            cents=20000,
            applied=(("p", 20000),),
        )
        self.agreement = k.Fact(
            str(doc.account),
            "33",
            start,
            "Site",
            "completed",
            start + timedelta(hours=2),
            parties=scope.parties,
            authenticated=True,
            precise=True,
        )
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

    def poll(self, q=None, i=None, a=None, document=b"Synthetic agreement"):
        self.gate = k.reconcile(
            self.gate.pk,
            self.owner,
            self.gate.version,
            (q or self.quote, i or self.invoice, a or self.agreement),
            document,
            b"Synthetic audit",
        )

    def convert(self):
        r = self.client.post(
            "/api/projects",
            {
                "action": "create",
                "name": "Garden",
                "customer": str(self.customer.pk),
                "kind": "Website",
                "status": "Planning",
                "origin": str(self.opp.pk),
                "confirmed": True,
                "domain": "example.org",
                "siteName": "Garden",
                "platform": "Static",
                "scope": "Site",
                "milestones": [],
            },
            secure=True,
            content_type="application/json",
        )
        self.assertEqual(r.status_code, 200, r.content[:200])
        self.gate.refresh_from_db()

    def check_tasks(self):
        self.assertEqual(Signal.objects.count(), 1)
        self.assertEqual(Task.objects.count(), 3)
        self.assertEqual(
            Task.objects.get(config__key="preview").deadline,
            self.agreement.occurred + timedelta(hours=72),
        )
        for key in ("domain", "hosting"):
            task = Task.objects.get(config__key=key)
            self.assertEqual(task.deadline, task.activated)
            self.assertEqual(task.config["priority"], "High")
        self.assertEqual(len(dashboard()["actions"]["urgent"]), 3)
        self.customer.refresh_from_db()
        self.assertEqual(self.customer.status, "Prospect")
        self.assertFalse(InboxStream.objects.filter(provider="gmail").exists())
        self.transport.assert_not_called()
        verify()


class Kickoff(WebsiteFixture):
    def make_opportunity(self):
        self.customer = Customer.objects.create(
            name="Garden", kind="Business", status="Prospect"
        )
        self.opp = Opportunity.objects.create(
            customer=self.customer, name="Website", stage="Accepted"
        )

    def test_paid_first_then_convert_and_replay(self):
        self.poll(a=replace(self.agreement, parties=self.agreement.parties[:1]))
        self.assertIn("signers", self.gate.state)
        self.poll(document=None)
        self.assertIn("audit", self.gate.state)
        self.poll()
        self.assertEqual(dashboard()["verification"][0]["state"], k.READY)
        self.assertFalse(Task.objects.exists())
        self.convert()
        self.poll()
        engine.drain()
        self.assertEqual(self.gate.paid, self.invoice.occurred)
        self.assertEqual(self.gate.eligible, self.agreement.occurred)
        self.assertNotIn(b"Synthetic agreement", bytes(self.gate.snapshot.original))
        self.check_tasks()

    def test_signature_first_missed_payment_then_reversal(self):
        self.convert()
        self.poll(i=replace(self.invoice, applied=(("half", 10000),)))
        self.assertFalse(Task.objects.exists())
        self.invoice = replace(
            self.invoice, occurred=self.agreement.occurred + timedelta(hours=1)
        )
        self.poll()
        self.assertEqual(self.gate.eligible, self.invoice.occurred)
        self.assertEqual(len(dashboard()["actions"]["urgent"]), 3)
        engine.finish(Task.objects.get(config__key="domain"), self.owner, "Done", now())
        self.poll(i=replace(self.invoice, state="reversed"))
        self.assertEqual(Task.objects.filter(state="On hold").count(), 2)
        self.assertEqual(Task.objects.filter(state="Completed").count(), 1)
        self.poll()
        self.assertIn("Review prior", self.gate.state)
        self.assertEqual(Task.objects.count(), 3)
        verify()

    def test_replacement_payment_and_same_total_requires_review(self):
        self.convert()
        self.poll()
        self.poll(i=replace(self.invoice, applied=(("replacement", 20000),)))
        self.assertIn("changed evidence", self.gate.state)
        self.assertEqual(Task.objects.filter(state="On hold").count(), 3)
        self.poll()
        self.assertEqual(Task.objects.filter(state="On hold").count(), 3)
        self.assertEqual(Signal.objects.count(), 1)
        verify()

    def test_project_scope_change(self):
        self.convert()
        self.poll()
        project = self.gate.signal.project
        project.details["scope"] = "Revised"
        project.save()
        k.project_changed(project, self.owner)
        self.assertEqual(Task.objects.filter(state="On hold").count(), 3)
        with self.assertRaises(ValueError):
            engine.edit(
                Task.objects.first(),
                self.owner,
                {"state": "Completed", "version": 2},
                "Blocked",
            )
        self.assertIn("scope", dashboard()["verification"][0]["state"])
        verify()

    def test_no_release(self):
        self.convert()
        for key, delta in [
            ("q", {"revision": "r3"}),
            ("q", {"customer_accepted": False}),
            ("q", {"external_id": "other"}),
            ("a", {"state": "declined"}),
            ("a", {"scope": "Different"}),
            ("a", {"precise": False}),
            ("a", {"authenticated": False}),
            ("i", {"created": self.invoice.created - timedelta(microseconds=1)}),
            ("i", {"account": "wrong"}),
            ("i", {"currency": "EUR"}),
            ("i", {"state": "void"}),
            ("i", {"external_id": "other"}),
            ("i", {"applied": (("p", 10000), ("p", 10000))}),
        ]:
            self.poll(
                **{
                    key: replace(
                        {"q": self.quote, "i": self.invoice, "a": self.agreement}[key],
                        **delta,
                    )
                }
            )
            self.assertNotIn(self.gate.state, (k.READY, k.RELEASED))
        self.assertFalse(Task.objects.exists())
        with self.assertRaises(Conflict):
            k.reconcile(self.gate.pk, self.owner, 1, [])
        self.assertTrue(InboxItem.objects.exists())
        verify()

    def test_bounded_reads(self):
        with patch("core.connections.exchange", return_value={}) as get:
            for provider, kind, key, path in [
                ("inkvoice", "quote", "q1", "/api/v1/quotes/q1"),
                ("inkvoice", "invoice", "i2", "/api/v1/invoices/i2"),
                ("docuseal", "submission", "33", "/api/submissions/33"),
            ]:
                host = connections.destination(provider)
                values = {"base": "https://" + host, "secret": self.secret}
                connections.targeted_read(provider, values, kind, key)
                self.assertEqual(get.call_args.args[:2], (host, path))
                with self.assertRaises(ReviewRequired):
                    connections.targeted_read(provider, values, kind, "../other")
            self.assertEqual(get.call_count, 3)

    def test_targeted_reconciliation_without_notification(self):
        from .provider_reads import read_linked

        self.convert()
        billing, signing = [
            {"base": "https://" + connections.destination(name), "secret": self.secret}
            for name in ("inkvoice", "docuseal")
        ]
        created = self.quote.created.isoformat()
        base = {
            "created_at": created,
            "updated_at": "r2",
            "currency": "USD",
            "customer_id": "customer",
        }
        quote = {**base, "id": "q1", "total": 400, "status": "accepted"}
        deposit = {
            **base,
            "id": "i2",
            "total": 200,
            "amount_paid": 100,
            "status": "partially_paid",
        }
        payment = {
            "invoice_id": "i2",
            "id": "p",
            "created_at": self.invoice.occurred.isoformat(),
            "amount": 100,
        }
        doc = {
            "id": 33,
            "created_at": created,
            "updated_at": "r2",
            "status": "completed",
            "submitters": [
                {"role": role, "id": i, "created_at": created, "status": "completed"}
                for role, i in (("Buyer", 1), ("Supplier", 2))
            ],
        }
        submission = replace(self.agreement, revision="r2")
        scope = k.reveal(self.gate, self.gate.binding, "scope")
        self.assertEqual(scope["total"], 40000)

        def poll(amount):
            proof = replace(self.invoice, applied=(("p", amount * 100),))
            responses = [
                {"success": True, "data": d}
                for d in (quote, deposit, [payment], deposit)
            ] + [doc]
            with patch("core.connections.exchange", side_effect=responses) as transport:
                facts = read_linked(billing, signing, (self.quote, proof, submission))
                self.assertEqual(
                    [call.args[1] for call in transport.call_args_list],
                    [
                        "/api/v1/quotes/q1",
                        "/api/v1/invoices/i2",
                        "/api/v1/invoices/i2/payments",
                        "/api/v1/invoices/i2",
                        "/api/submissions/33",
                    ],
                )
            self.poll(*facts)

        poll(100)
        self.assertFalse(Task.objects.exists())
        deposit.update(status="paid", amount_paid=200)
        payment.update(amount=200)
        poll(200)
        poll(200)
        self.check_tasks()
        payment.update(amount=100)
        with self.assertRaises(ReviewRequired):
            poll(200)


class CompetingPolls(TransactionTestCase):
    def test_same_version(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier

        from django.db import connections as databases

        case = Kickoff()
        case.client = self.client
        self.addCleanup(case.doCleanups)
        case.setUp()
        case.convert()
        barrier = Barrier(2)

        def worker():
            try:
                barrier.wait(timeout=10)
                k.reconcile(
                    case.gate.pk,
                    case.owner,
                    1,
                    (case.quote, case.invoice, case.agreement),
                    b"signed",
                    b"audit",
                )
                return "committed"
            except Conflict:
                return "refetch"
            finally:
                databases.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(worker) for _ in range(2)]
            self.assertEqual(
                sorted(f.result(timeout=20) for f in futures), ["committed", "refetch"]
            )
        case.check_tasks()


class BusinessDay(WebsiteFixture):
    """Follow one verified fictional inquiry across module boundaries."""

    def make_opportunity(self):
        from service.intake import receive
        from service.tests import synthetic

        raw = synthetic(uuid4(), "Garden website", channel="Project", business="Garden")
        inquiry = receive(raw, self.owner, verified=True, delivery=uuid4())
        self.assertEqual(
            receive(raw, self.owner, verified=True, delivery=uuid4()).pk, inquiry.pk
        )
        self.assertEqual(Opportunity.objects.count(), 1)
        self.customer = inquiry.customer
        self.opp = inquiry.opportunity
        self.assertEqual(self.opp.stage, "New Inquiry")
        path = f"/api/customers/{self.customer.pk}"
        version = self.client.get(path, secure=True).json()["version"]
        result = self.client.patch(
            f"{path}/opportunities/{self.opp.pk}",
            {"version": version, "data": {"stage": "Accepted"}},
            content_type="application/json",
            secure=True,
        )
        self.assertEqual(result.status_code, 200)
        self.opp.refresh_from_db()
        self.assertEqual(self.opp.stage, "Accepted")

    def active_projects(self):
        response = self.client.get("/api/reports?scope=work", secure=True)
        self.assertEqual(response.status_code, 200)
        return next(
            metric["value"]
            for group in response.json()["groups"]
            for metric in group["metrics"]
            if metric["key"] == "active_projects"
        )

    def test_inquiry_to_archive(self):
        from projects.models import Project
        from service.intake import receive
        from service.tests import synthetic

        self.convert()
        project = Project.objects.get(origin=self.opp)
        self.assertEqual(project.customer_id, self.customer.pk)
        self.assertEqual(self.active_projects(), 1)
        for evidence in [
            {"q": replace(self.quote, state="declined")},
            {"i": replace(self.invoice, applied=(("partial", 19999),))},
            {"i": replace(self.invoice, applied=(("same", 10000), ("same", 10000)))},
            {"a": replace(self.agreement, state="expired")},
            {"document": None},
        ]:
            self.poll(**evidence)
            engine.drain()
            self.assertFalse(Task.objects.filter(project=project).exists())
        self.poll()
        engine.drain()
        self.check_tasks()
        identities = set(Task.objects.values_list("pk", flat=True))
        for task in Task.objects.filter(project=project):
            engine.finish(task, self.owner, "Fictional delivery checked", now())
        self.poll()
        engine.drain()
        self.assertSetEqual(
            set(
                Task.objects.filter(project=project, state="Completed").values_list(
                    "pk", flat=True
                )
            ),
            identities,
        )
        ticket = receive(
            synthetic(uuid4(), business="Garden", method="Remote", location="Studio"),
            self.owner,
            verified=True,
        )
        self.assertEqual(ticket.ticket.customer_id, project.customer_id)
        project.refresh_from_db()
        result = self.client.post(
            "/api/projects",
            {
                "action": "archive",
                "id": str(project.pk),
                "version": project.version,
                "reason": "Fictional handover",
            },
            content_type="application/json",
            secure=True,
        )
        self.assertEqual(result.status_code, 200)
        self.assertEqual(self.active_projects(), 0)
        self.assertEqual(
            Task.objects.filter(project=project, state="Completed").count(), 3
        )
        self.transport.assert_not_called()
        verify()
