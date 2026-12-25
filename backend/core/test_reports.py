"""Stage 8.3 chunk 1 reporting center checks. Synthetic data only."""

import json
import os
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from cryptography.exceptions import InvalidTag
from customers.models import Customer, Opportunity
from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings
from django.utils.timezone import now
from equipment.models import Asset, Warranty
from equipment.vault import cipher
from projects.models import Project
from service.models import Record as ServiceRecord
from workflows.models import Signal, Task

from core.inbox import digest, store
from core.models import InboxStream, IntegrationSetting, ProviderLink
from core.test_accounts import operator


@override_settings(ALLOWED_HOSTS=["testserver"])
class Reports(TestCase):
    def setUp(self):
        root = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, CREDENTIALS_DIRECTORY=root))
        (Path(root) / "vault.key").write_bytes(os.urandom(32))
        self.owner = User.objects.create_superuser("principal")
        self.staff = operator("Staff")
        self.client = Client()
        self.client.force_login(self.owner)
        self.staff_client = Client()
        self.staff_client.force_login(self.staff)
        self.customer = Customer.objects.create(
            name="Synthetic Client", kind="Business", status="Client"
        )

    def get_report(self, client=None):
        response = (client or self.client).get("/api/reports", secure=True)
        self.assertEqual(response.status_code, 200, response.content[:300])
        return response.json()

    def metric(self, key, data=None):
        data = data or self.get_report()
        for group in data["groups"]:
            for metric in group["metrics"]:
                if metric["key"] == key:
                    return metric
        raise AssertionError(f"Missing metric {key}")

    def configure(self, provider, stream):
        payload = {
            "settings": {"base": "https://example.test", "secret": "synthetic"}
            if provider != "gmail"
            else {"mailbox": "synthetic@example.test"},
            "verified": True,
            "monitor": {
                "stream": str(stream.pk),
                "account": str(stream.account),
                "actor": str(self.owner.pk),
                "utc": True,
                "since": stream.activation.isoformat(),
            },
        }
        row = IntegrationSetting.objects.create(provider=provider, version=0)
        nonce = os.urandom(12)
        key = f"jasper.integration.v1:{provider}:{row.pk}:1".encode()
        row.version = 1
        row.sealed = nonce + cipher().encrypt(nonce, json.dumps(payload).encode(), key)
        row.save(update_fields=["version", "sealed"])
        return row

    def stream(self, provider):
        return InboxStream.objects.create(
            provider=provider, account=uuid4(), activation=now() - timedelta(days=1)
        )

    def link(self, stream, target, purpose, facts, checked=None, problem="", key=None):
        kinds = {
            "invoice": "invoice",
            "deposit": "invoice",
            "balance": "invoice",
            "quote": "quote",
            "agreement": "submission",
            "coverage": "submission",
        }
        kind = kinds[purpose]
        job_id = uuid4()
        provider_key = key or uuid4().hex
        binding = store(
            stream,
            self.owner,
            "link:" + str(job_id),
            str(job_id),
            "Provider binding",
            {
                "summary": "Explicit development link",
                "key": provider_key,
                "purpose": purpose,
                "kind": kind,
                "customer": str(target.customer_id),
                "subject": "opportunity",
                "target": str(target.pk),
                "scope": "",
                "category": "auto",
                "title": "Synthetic",
            },
            "Archived",
        )
        snapshot = None
        if facts is not None:
            snapshot = store(
                stream,
                self.owner,
                f"link:{job_id}:1",
                str(job_id),
                "Provider change",
                {
                    "summary": "sync.observed",
                    "reason": "Scheduled provider read",
                    "binding": str(binding.pk),
                    "facts": facts,
                },
                "Archived",
            )
        return ProviderLink.objects.create(
            id=job_id,
            stream=stream,
            binding=binding,
            snapshot=snapshot,
            identity=digest(kind + ":" + provider_key),
            subject="opportunity",
            target=target.pk,
            checked=checked or now(),
            problem=problem,
        )

    def task(
        self,
        *,
        project=None,
        service=None,
        state="Ready",
        deadline=None,
        signal_name="synthetic",
        config=None,
    ):
        signal = Signal.objects.create(
            project=project,
            service=service,
            actor=self.owner,
            token=f"token-{uuid4()}",
            name=signal_name,
            occurred=now(),
            origin="Work orders" if service else "Projects",
            context={},
            recipes=[],
            chain=[],
        )
        return Task.objects.create(
            project=project,
            service=service,
            signal=signal,
            slot=f"slot-{uuid4()}",
            config=config
            or {"type": "Action", "party": "Operator", "priority": "Standard"},
            state=state,
            activated=now(),
            deadline=deadline,
        )

    def facts(self, state, total=None, applied=None, **extra):
        stamp = now().isoformat()
        result = {"created": stamp, "updated": stamp, "state": state, **extra}
        if total is not None:
            result.update(total=total, applied=applied or {}, detail="")
        return result

    def test_access_and_metric_metadata(self):
        anonymous = Client()
        self.assertEqual(anonymous.get("/api/reports", secure=True).status_code, 403)
        for client in (self.client, self.staff_client):
            data = self.get_report(client)
            self.assertEqual(data["timezone"], "America/New_York")
            self.assertTrue(data["businessDate"])
            self.assertTrue(data["generatedAt"])
            metrics = [
                metric for group in data["groups"] for metric in group["metrics"]
            ]
            self.assertGreaterEqual(len(metrics), 14)
            for metric in metrics:
                for field in (
                    "key",
                    "label",
                    "source",
                    "unit",
                    "dateBasis",
                    "timezone",
                    "exclusions",
                    "freshness",
                    "status",
                    "display",
                ):
                    self.assertIn(field, metric)
                self.assertEqual(metric["timezone"], data["timezone"], metric["key"])
                if metric["status"] == "unavailable":
                    self.assertIsNone(metric["value"], metric["key"])
                    self.assertEqual(metric["display"], "Unavailable")

    def test_business_metrics_and_exclusions(self):
        archived = Customer.objects.create(
            name="Archived Customer", kind="Business", status="Archived"
        )
        restricted = Customer.objects.create(
            name="Restricted Customer", kind="Business", status="Do Not Engage"
        )
        Opportunity.objects.create(
            customer=self.customer,
            name="Accepted deal",
            stage="Accepted",
            value="150.50",
        )
        Opportunity.objects.create(
            customer=self.customer, name="Open without value", stage="Quote Sent"
        )
        for stage, value in (("Deferred", 999), ("Lost", 5), ("Converted", 7)):
            Opportunity.objects.create(
                customer=self.customer, name=stage, stage=stage, value=value
            )
        Opportunity.objects.create(
            customer=self.customer,
            name="Archived deal",
            stage="Quote Sent",
            value=50,
            archived=True,
        )
        Opportunity.objects.create(
            customer=archived, name="Archived customer deal", stage="Accepted", value=20
        )
        Opportunity.objects.create(
            customer=restricted,
            name="Restricted customer deal",
            stage="Accepted",
            value=30,
        )
        active = Project.objects.create(
            customer=self.customer, name="Active project", kind="Infrastructure"
        )
        for status in ("Completed", "Cancelled"):
            Project.objects.create(
                customer=self.customer,
                name=status,
                kind="Infrastructure",
                status=status,
            )
        Project.objects.create(
            customer=self.customer,
            name="Archived project",
            kind="Infrastructure",
            archived=True,
        )
        Project.objects.create(
            customer=archived,
            name="Archived customer project",
            kind="Infrastructure",
        )
        Project.objects.create(
            customer=restricted,
            name="Restricted customer project",
            kind="Infrastructure",
        )
        overdue = now() - timedelta(hours=2)
        self.task(project=active, deadline=overdue)
        self.task(project=active, deadline=now() + timedelta(hours=2))
        self.task(project=active, deadline=overdue, state="Completed")
        completed = Project.objects.get(name="Completed")
        self.task(project=completed, deadline=overdue)

        ticket = ServiceRecord.objects.create(
            kind="ticket",
            intent=f"ticket-{uuid4()}",
            fingerprint="synthetic",
            title="Open ticket",
            source="Phone",
            status="New",
            customer=self.customer,
        )
        ServiceRecord.objects.create(
            kind="ticket",
            intent=f"ticket-{uuid4()}",
            fingerprint="synthetic",
            title="Resolved ticket",
            source="Phone",
            status="Resolved",
            customer=self.customer,
        )
        ServiceRecord.objects.create(
            kind="ticket",
            intent=f"ticket-{uuid4()}",
            fingerprint="synthetic",
            title="Archived ticket",
            source="Phone",
            status="New",
            archived=True,
            customer=self.customer,
        )
        ServiceRecord.objects.create(
            kind="ticket",
            intent=f"ticket-{uuid4()}",
            fingerprint="synthetic",
            title="Restricted ticket",
            source="Phone",
            status="New",
            customer=restricted,
        )
        ServiceRecord.objects.create(
            kind="order",
            intent=f"order-{uuid4()}",
            fingerprint="synthetic",
            title="Billing review order",
            source="Phone",
            status="Work Completed",
            ticket=ticket,
            customer=self.customer,
            details={"billing": "Pending invoice"},
        )
        ServiceRecord.objects.create(
            kind="order",
            intent=f"order-{uuid4()}",
            fingerprint="synthetic",
            title="Billing complete order",
            source="Phone",
            status="Work Completed",
            ticket=ticket,
            customer=self.customer,
            details={"billing": "Billing complete"},
        )
        self.task(
            service=ticket,
            state="Ready",
            deadline=overdue,
            signal_name="service.follow_up",
        )
        self.task(
            service=ticket,
            state="Ready",
            deadline=overdue,
            signal_name="service.billing_review",
        )
        from configuration.calendar import today as business_today

        today = business_today()
        cases = (
            (10, None, self.customer, False),
            (31, None, self.customer, False),
            (-1, None, self.customer, False),
            (20, today + timedelta(days=5), self.customer, False),
            (5, None, self.customer, True),
            (5, None, archived, False),
        )
        for index, (days, start, owner, retired) in enumerate(cases):
            asset = Asset.objects.create(
                customer=owner, name=f"Warranty asset {index}", serial=f"SYN-{index}"
            )
            if retired:
                asset.retired = now()
                asset.save(update_fields=["retired"])
            Warranty.objects.create(
                asset=asset,
                kind="Manufacturer",
                expires=today + timedelta(days=days),
                start=start,
            )

        data = self.get_report()
        self.assertEqual(self.metric("open_opportunities", data)["value"], 2)
        self.assertEqual(self.metric("open_pipeline_usd", data)["value"], "150.50")
        self.assertEqual(
            self.metric("open_pipeline_usd", data)["display"], "USD 150.50"
        )
        self.assertIn("no value", self.metric("open_opportunities", data)["detail"])
        self.assertEqual(self.metric("accepted_opportunities", data)["value"], 1)
        self.assertEqual(self.metric("converted_opportunities", data)["value"], 1)
        self.assertEqual(self.metric("active_projects", data)["value"], 1)
        self.assertEqual(self.metric("open_overdue_actions", data)["value"], 1)
        self.assertEqual(self.metric("open_workflow_actions", data)["value"], 4)
        self.assertEqual(self.metric("service_open_tickets", data)["value"], 1)
        self.assertEqual(self.metric("service_overdue_followups", data)["value"], 1)
        self.assertEqual(self.metric("service_billing_review", data)["value"], 1)
        self.assertEqual(self.metric("warranties_expiring_30_days", data)["value"], 1)

    def test_provider_metrics_unavailable_then_zero(self):
        for key in (
            "executed_agreements",
            "invoiced_usd",
            "paid_usd",
            "outstanding_usd",
        ):
            metric = self.metric(key)
            self.assertEqual(metric["status"], "unavailable", key)
            self.assertIsNone(metric["value"], key)
            self.assertEqual(metric["display"], "Unavailable", key)
            self.assertTrue(metric["unavailableReason"], key)
        health = self.metric("integration_health")
        self.assertEqual(health["status"], "unavailable")
        self.assertIsNone(health["value"])
        self.assertEqual(health["display"], "Unavailable")
        self.assertEqual(
            [provider["status"] for provider in health["providers"]],
            ["unavailable", "unavailable", "unavailable"],
        )

        self.configure("inkvoice", self.stream("inkvoice"))
        agreement_stream = self.stream("docuseal")
        self.configure("docuseal", agreement_stream)
        job = self.link(
            agreement_stream,
            Opportunity.objects.create(
                customer=self.customer, name="Agreement target", stage="Accepted"
            ),
            "agreement",
            self.facts("pending"),
        )
        metric = self.metric("executed_agreements")
        self.assertEqual(metric["status"], "available")
        self.assertEqual(metric["value"], 0)
        self.assertEqual(metric["display"], "0")
        self.assertEqual(metric["freshness"], job.checked.isoformat())
        for key in ("invoiced_usd", "paid_usd", "outstanding_usd"):
            metric = self.metric(key)
            self.assertEqual(metric["status"], "available", key)
            self.assertEqual(metric["value"], "0.00", key)
            self.assertEqual(metric["display"], "USD 0.00", key)
        health = self.metric("integration_health")
        self.assertEqual(health["status"], "ok")
        self.assertEqual(health["display"], "Healthy")

    def test_invoice_totals_net_partial_reversals_and_exclusions(self):
        stream = self.stream("inkvoice")
        self.configure("inkvoice", stream)
        target = Opportunity.objects.create(
            customer=self.customer, name="Billing target", stage="Accepted"
        )
        base = now() - timedelta(minutes=10)
        partial = self.link(
            stream,
            target,
            "invoice",
            self.facts("partially_paid", 20000, {"p1": 5000}),
            checked=base,
        )
        paid = self.link(
            stream,
            target,
            "balance",
            self.facts("paid", 10000, {"p2": 10000}),
            checked=base + timedelta(minutes=1),
        )
        reversed_payment = self.link(
            stream,
            target,
            "deposit",
            self.facts("sent", 6000, {}),
            checked=base + timedelta(minutes=2),
        )
        self.link(
            stream,
            target,
            "invoice",
            self.facts("voided", 4000, {"p3": 4000}),
            checked=base,
        )
        self.link(
            stream, target, "invoice", self.facts("draft", 7000, {}), checked=base
        )
        self.link(stream, target, "quote", self.facts("sent", 99900, {}), checked=base)

        data = self.get_report()
        invoiced = self.metric("invoiced_usd", data)
        paid_metric = self.metric("paid_usd", data)
        outstanding = self.metric("outstanding_usd", data)
        self.assertEqual(invoiced["value"], "360.00")
        self.assertEqual(invoiced["display"], "USD 360.00")
        self.assertEqual(paid_metric["value"], "150.00")
        self.assertEqual(outstanding["value"], "210.00")
        self.assertEqual(outstanding["display"], "USD 210.00")
        self.assertEqual(invoiced["unit"], "USD")
        self.assertEqual(invoiced["freshness"], reversed_payment.checked.isoformat())
        self.assertEqual(invoiced["status"], "available")
        self.assertGreaterEqual(paid.checked, partial.checked)
        self.assertIn("partial payments", invoiced["exclusions"])
        self.assertIn("never added", invoiced["exclusions"])

        reversed_payment.problem = "Invoice payment total needs review."
        reversed_payment.version += 1
        reversed_payment.save(update_fields=["problem", "version"])
        health = self.metric("integration_health", self.get_report())
        self.assertEqual(health["value"], "attention")
        inkvoice = next(
            provider
            for provider in health["providers"]
            if provider["name"] == "Inkvoice"
        )
        self.assertEqual(inkvoice["status"], "attention")
        self.assertEqual(inkvoice["openExceptions"], 1)
        self.assertEqual(
            inkvoice["lastSuccessfulSync"], reversed_payment.checked.isoformat()
        )

        with patch("core.inbox.reveal", side_effect=InvalidTag):
            data = self.get_report()
        for key in ("invoiced_usd", "paid_usd", "outstanding_usd"):
            metric = self.metric(key, data)
            self.assertEqual(metric["status"], "unavailable", key)
            self.assertIsNone(metric["value"], key)
            self.assertEqual(metric["display"], "Unavailable", key)

    def test_executed_agreements_count_only_completed_agreements(self):
        stream = self.stream("docuseal")
        self.configure("docuseal", stream)
        target = Opportunity.objects.create(
            customer=self.customer, name="Agreement target", stage="Accepted"
        )
        completed = self.link(
            stream,
            target,
            "agreement",
            self.facts("completed", detail="2 of 2 signed", signers={"1": "completed"}),
            checked=now() - timedelta(minutes=3),
        )
        self.link(
            stream,
            target,
            "agreement",
            self.facts("pending"),
            checked=now() - timedelta(minutes=4),
        )
        self.link(stream, target, "coverage", self.facts("completed"))
        archived = Opportunity.objects.create(
            customer=self.customer,
            name="Archived agreement target",
            stage="Accepted",
            archived=True,
        )
        self.link(stream, archived, "agreement", self.facts("completed"))

        metric = self.metric("executed_agreements")
        self.assertEqual(metric["status"], "available")
        self.assertEqual(metric["value"], 1)
        self.assertEqual(metric["display"], "1")
        self.assertEqual(metric["freshness"], completed.checked.isoformat())
        self.assertIn("service coverage", metric["exclusions"])
