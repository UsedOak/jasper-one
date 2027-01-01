"""Stage 8.3 chunk 1 reporting center checks. Synthetic data only."""

import json
import os
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4
from zoneinfo import ZoneInfo

from configuration import calendar as business_calendar
from cryptography.exceptions import InvalidTag
from customers.api import audit as customer_audit
from customers.models import Customer, Opportunity
from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings
from django.utils.timezone import now
from equipment.models import Asset, Warranty
from equipment.models import Event as EquipmentEvent
from equipment.vault import cipher
from foundation.ledger import record_history
from projects.models import Event as ProjectEvent
from projects.models import Project
from service.models import Event as ServiceEvent
from service.models import Record as ServiceRecord
from workflows.models import Log, Signal, Task

from core.inbox import digest, store
from core.models import InboxStream, IntegrationSetting, ProviderLink
from core.test_accounts import operator


@override_settings(ALLOWED_HOSTS=["testserver"])
class Reports(TestCase):
    def test_scope_loads_only_selected_metrics(self):
        with patch("foundation.reporting._pipeline_metrics") as pipeline:
            response = self.client.get("/api/reports?scope=equipment", secure=True)
            pipeline.assert_not_called()
        self.assertEqual([g["key"] for g in response.json()["groups"] if g["metrics"]], ["equipment"])
        self.assertEqual(self.client.get("/api/reports?scope=unknown", secure=True).status_code, 400)

    def test_unknown_invoice_and_contributing_freshness(self):
        stream = self.stream("inkvoice")
        self.configure("inkvoice", stream)
        target = Opportunity.objects.create(customer=self.customer, name="Synthetic billing", stage="Accepted")
        first = self.link(stream, target, "invoice", None, problem="Check unavailable")
        first.checked = None
        first.save(update_fields=["checked"])
        self.assertEqual(self.metric("outstanding_usd")["status"], "unavailable")
        old = self.link(stream, target, "invoice", self.facts("partially_paid", 20000, {"p1":5000}), checked=now()-timedelta(days=7))
        self.link(stream, target, "invoice", self.facts("draft", 500, {}), checked=now())
        metric = self.metric("outstanding_usd")
        self.assertEqual(metric["freshness"], old.checked.isoformat())
        self.assertIn("Partial", metric["display"])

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
        self.assertEqual(invoiced["freshness"], partial.checked.isoformat())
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

    def history(self, client=None, **params):
        response = (client or self.client).get(
            "/api/reports/history", params, secure=True
        )
        self.assertEqual(response.status_code, 200, response.content[:300])
        return response.json()

    def history_section(self, key, data):
        for section in data["sections"]:
            if section["key"] == key:
                return section
        raise AssertionError(f"Missing history section {key}")

    def history_metric(self, key, data):
        for section in data["sections"]:
            for metric in section["metrics"]:
                if metric["key"] == key:
                    return metric
        raise AssertionError(f"Missing history metric {key}")

    def business_date(self, value):
        zone = business_calendar.current()["timezone"]
        return value.astimezone(ZoneInfo(zone)).date().isoformat()

    def test_history_access_range_validation_and_sections(self):
        anonymous = Client()
        self.assertEqual(
            anonymous.get("/api/reports/history", secure=True).status_code, 403
        )
        for client in (self.client, self.staff_client):
            data = self.history(client=client)
            self.assertEqual(
                [section["key"] for section in data["sections"]],
                [
                    "customers",
                    "pipeline",
                    "projects",
                    "service",
                    "warranties",
                    "obligations",
                    "financial",
                    "integrations",
                ],
            )
            self.assertEqual(data["days"], 30)
            self.assertEqual(data["maxDays"], 366)
            self.assertEqual(data["timezone"], "America/New_York")
            self.assertTrue(data["from"] <= data["to"])
            for section in data["sections"]:
                for field in (
                    "key",
                    "label",
                    "source",
                    "dateBasis",
                    "exclusions",
                    "note",
                    "status",
                    "metrics",
                    "events",
                    "totalEvents",
                ):
                    self.assertIn(field, section, section["key"])
                for metric in section["metrics"]:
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
                        self.assertIn(field, metric, metric["key"])
                    self.assertEqual(metric["timezone"], data["timezone"])
                    if metric["status"] == "unavailable":
                        self.assertIsNone(metric["value"])
                        self.assertEqual(metric["display"], "Unavailable")
            self.assertEqual(
                self.history_metric("history_invoiced_usd", data)["status"],
                "unavailable",
            )
            integrations = self.history_section("integrations", data)
            self.assertEqual(integrations["status"], "unavailable")
            self.assertEqual(
                [row["currentStatus"] for row in integrations["providers"]],
                ["unavailable", "unavailable", "unavailable"],
            )
        explicit = self.history(**{"from": "2026-12-01", "to": "2026-12-10"})
        self.assertEqual(explicit["from"], "2026-12-01")
        self.assertEqual(explicit["to"], "2026-12-10")
        self.assertEqual(explicit["days"], 10)
        for params in (
            {"from": "2026/01/01"},
            {"to": "not-a-date"},
            {"from": "2026-02-02", "to": "2026-02-01"},
            {"from": "2024-01-01", "to": "2025-01-01"},
        ):
            response = self.client.get("/api/reports/history", params, secure=True)
            self.assertEqual(response.status_code, 400, params)
            self.assertIn("detail", response.json())
        same_day = self.history(**{"from": "2026-12-25", "to": "2026-12-25"})
        self.assertEqual(same_day["days"], 1)

    def test_history_internal_domains_and_range_filter(self):
        customer_audit(
            self.customer,
            self.owner,
            self.customer.id,
            "Customer created",
            {"status": [None, "Client"]},
            initial=True,
        )
        old_time = now() - timedelta(days=60)
        with patch("django.utils.timezone.now", return_value=old_time):
            old_customer = Customer.objects.create(
                name="Old customer", kind="Business", status="Client"
            )
            archived = Customer.objects.create(
                name="Archived customer", kind="Business", status="Archived"
            )
            customer_audit(
                old_customer,
                self.owner,
                old_customer.id,
                "Customer updated",
                {"phone": True},
            )
        deal = Opportunity.objects.create(
            customer=self.customer, name="Deal", stage="Quote Sent", value="100.00"
        )
        customer_audit(
            self.customer,
            self.owner,
            deal.id,
            "Opportunity added",
            {"stage": [None, "Quote Sent"]},
        )
        with patch("django.utils.timezone.now", return_value=old_time):
            Opportunity.objects.create(
                customer=self.customer, name="Old deal", stage="Quote Sent"
            )
        archived_deal = Opportunity.objects.create(
            customer=archived, name="Archived deal", stage="Quote Sent"
        )
        self.assertTrue(archived_deal.pk)
        project = Project.objects.create(
            customer=self.customer, name="Project", kind="Infrastructure"
        )
        record_history(
            ProjectEvent,
            project=project,
            actor=self.owner,
            customer=self.customer,
            version=1,
            action="created",
            changes={},
        )
        ticket = ServiceRecord.objects.create(
            kind="ticket",
            intent=f"ticket-{uuid4()}",
            fingerprint="synthetic",
            title="History ticket",
            source="Phone",
            status="Resolved",
            customer=self.customer,
        )
        record_history(
            ServiceEvent,
            record=ticket,
            customer=self.customer,
            actor=self.owner,
            action="ticket_created",
            version=1,
            snapshot={},
        )
        order = ServiceRecord.objects.create(
            kind="order",
            intent=f"order-{uuid4()}",
            fingerprint="synthetic",
            title="History order",
            source="Phone",
            status="Work Completed",
            ticket=ticket,
            customer=self.customer,
            details={},
        )
        record_history(
            ServiceEvent,
            record=order,
            customer=self.customer,
            actor=self.owner,
            action="order_created",
            version=1,
            snapshot={},
        )
        asset = Asset.objects.create(
            customer=self.customer, name="Warranty asset", serial="HIST-1"
        )
        today = business_calendar.today()
        Warranty.objects.create(
            asset=asset,
            kind="Manufacturer",
            start=today - timedelta(days=10),
            expires=today - timedelta(days=1),
        )
        record_history(
            EquipmentEvent,
            asset=asset,
            customer=self.customer,
            actor=self.owner,
            action="Manufacturer warranty saved",
            changes={},
        )
        task = self.task(project=project)
        Task.objects.filter(pk=task.pk).update(
            completed=now(), escalated=now() - timedelta(hours=1)
        )
        record_history(
            Log,
            project=project,
            customer=self.customer,
            subject=task.pk,
            actor=self.owner,
            action="workflow.generated",
            reason="Synthetic",
            changes={},
        )
        customer_audit(
            self.customer,
            self.owner,
            self.customer.id,
            "Customer updated",
            {"phone": True},
        )

        data = self.history()
        self.assertEqual(self.history_metric("history_new_customers", data)["value"], 1)
        self.assertEqual(
            self.history_metric("history_new_opportunities", data)["value"], 1
        )
        self.assertEqual(self.history_metric("history_new_projects", data)["value"], 1)
        self.assertEqual(self.history_metric("history_new_tickets", data)["value"], 1)
        self.assertEqual(self.history_metric("history_new_orders", data)["value"], 1)
        self.assertEqual(
            self.history_metric("history_warranties_expiring", data)["value"], 1
        )
        self.assertEqual(
            self.history_metric("history_actions_created", data)["value"], 1
        )
        self.assertEqual(
            self.history_metric("history_actions_completed", data)["value"], 1
        )
        self.assertEqual(
            self.history_metric("history_actions_escalated", data)["value"], 1
        )
        customers = self.history_section("customers", data)
        self.assertEqual(
            [event["action"] for event in customers["events"]],
            ["customer.updated", "customer.created"],
        )
        self.assertEqual(customers["totalEvents"], 2)
        pipeline = self.history_section("pipeline", data)
        self.assertEqual(
            [event["action"] for event in pipeline["events"]],
            ["opportunity.added"],
        )
        self.assertEqual(
            pipeline["events"][0]["url"],
            f"/customers/{self.customer.pk}?tab=opportunities",
        )
        self.assertEqual(
            self.history_section("projects", data)["events"][0]["action"],
            "project.created",
        )
        service = self.history_section("service", data)
        self.assertEqual(
            [event["action"] for event in service["events"]],
            ["service.order_created", "service.ticket_created"],
        )
        self.assertEqual(
            self.history_section("warranties", data)["events"][0]["action"],
            "warranty.updated",
        )
        self.assertEqual(
            self.history_section("obligations", data)["events"][0]["action"],
            "workflow.generated",
        )
        self.assertNotIn("customer", [e["action"] for e in customers["events"]])
        old_range = self.history(**{"from": "2026-01-01", "to": "2026-01-31"})
        self.assertEqual(
            self.history_metric("history_new_customers", old_range)["value"], 0
        )
        self.assertEqual(self.history_section("customers", old_range)["totalEvents"], 0)

    def test_history_provider_snapshots_as_of_range_end(self):
        invoice_stream = self.stream("inkvoice")
        self.configure("inkvoice", invoice_stream)
        agreement_stream = self.stream("docuseal")
        self.configure("docuseal", agreement_stream)
        target = Opportunity.objects.create(
            customer=self.customer, name="Billing target", stage="Accepted"
        )
        old_at = now() - timedelta(days=10)
        new_at = now() - timedelta(days=2)
        old_date = self.business_date(old_at)
        new_date = self.business_date(new_at)

        with patch("django.utils.timezone.now", return_value=old_at):
            job = self.link(
                invoice_stream,
                target,
                "invoice",
                self.facts("partially_paid", 20000, {"p1": 5000}),
                checked=old_at,
            )
        with patch("django.utils.timezone.now", return_value=new_at):
            second = store(
                invoice_stream,
                self.owner,
                f"link:{job.pk}:second",
                str(job.pk),
                "Provider change",
                {
                    "summary": "sync.observed",
                    "reason": "Scheduled provider read",
                    "binding": str(job.binding_id),
                    "facts": self.facts("paid", 30000, {"p1": 12000}),
                },
                "Archived",
            )
        job.snapshot = second
        job.checked = new_at
        job.version += 1
        job.save(update_fields=["snapshot", "checked", "version"])
        with patch("django.utils.timezone.now", return_value=old_at):
            agreement = self.link(
                agreement_stream,
                target,
                "agreement",
                self.facts(
                    "completed",
                    detail="2 of 2 signed",
                    signers={"1": "completed"},
                ),
                checked=old_at,
            )
            self.assertTrue(agreement.pk)

        earlier = self.history(**{"from": old_date, "to": old_date})
        self.assertEqual(
            self.history_metric("history_invoiced_usd", earlier)["value"], "200.00"
        )
        self.assertEqual(
            self.history_metric("history_paid_usd", earlier)["value"], "50.00"
        )
        self.assertEqual(
            self.history_metric("history_outstanding_usd", earlier)["value"], "150.00"
        )
        self.assertEqual(
            self.history_metric("history_executed_agreements", earlier)["value"], 1
        )
        financial = self.history_section("financial", earlier)
        self.assertEqual(financial["status"], "available")
        self.assertIn("saved observation", financial["dateBasis"])
        self.assertEqual(financial["events"][0]["action"], "provider.observation")
        self.assertNotIn("synthetic", json.dumps(earlier))

        latest = self.history(**{"from": old_date, "to": new_date})
        self.assertEqual(
            self.history_metric("history_invoiced_usd", latest)["value"], "300.00"
        )
        self.assertEqual(
            self.history_metric("history_paid_usd", latest)["value"], "120.00"
        )
        self.assertEqual(
            self.history_metric("history_outstanding_usd", latest)["value"], "180.00"
        )
        integration = self.history_section("integrations", latest)
        self.assertEqual(integration["status"], "available")
        inkvoice = next(
            row for row in integration["providers"] if row["name"] == "Inkvoice"
        )
        self.assertEqual(inkvoice["currentStatus"], "ok")
        self.assertEqual(inkvoice["observationsInRange"], 2)
        self.assertTrue(inkvoice["lastObservationAt"])

        with patch("core.inbox.reveal", side_effect=InvalidTag):
            broken = self.history(**{"from": old_date, "to": new_date})
        for key in (
            "history_executed_agreements",
            "history_invoiced_usd",
            "history_paid_usd",
            "history_outstanding_usd",
        ):
            metric = self.history_metric(key, broken)
            self.assertEqual(metric["status"], "unavailable", key)
            self.assertEqual(metric["display"], "Unavailable", key)
            self.assertTrue(metric["unavailableReason"], key)

        target.archived = True
        target.save(update_fields=["archived"])
        archived_data = self.history(**{"from": old_date, "to": new_date})
        self.assertEqual(
            self.history_metric("history_invoiced_usd", archived_data)["value"],
            "0.00",
        )
        self.assertEqual(
            self.history_metric("history_executed_agreements", archived_data)["value"],
            0,
        )
