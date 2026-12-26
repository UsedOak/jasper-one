"""Stage 8.1 Service proof scenario. Synthetic data only."""

import copy
import json
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from core.test_accounts import operator
from customers.models import Customer
from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.utils.timezone import now
from equipment.models import Asset
from foundation.ledger import verify
from workflows.models import Task

from .models import Event, Record


class ServiceScenario(TestCase):
    def setUp(self):
        self.admin = Client()
        self.admin.force_login(User.objects.create_superuser("ConfigOwner"))
        self.staff = operator()
        self.client.force_login(self.staff)
        self.customer = Customer.objects.create(
            name="Fictional Client", kind="Business", status="Client"
        )

    def post(self, action, row=None, code=200, **data):
        if row:
            data.update(id=row["id"], version=row["version"])
        response = self.client.post(
            "/api/service",
            dict(action=action, **data),
            content_type="application/json",
            secure=True,
        )
        self.assertEqual(response.status_code, code, response.content[:300])
        return response.json()

    def settings(self, action, code=200, **payload):
        response = self.admin.post(
            "/api/business/settings",
            json.dumps({"action": action, **payload}),
            content_type="application/json",
            secure=True,
        )
        self.assertEqual(response.status_code, code, response.content[:300])
        return response.json()

    def snapshot(self, row_id):
        row = Record.objects.get(pk=row_id)
        return {
            "reference": row.reference,
            "number": row.number,
            "numbering_revision": row.numbering_revision,
            "status": row.status,
            "version": row.version,
            "revision": row.revision,
            "details": copy.deepcopy(row.details),
            "ticket": row.ticket_id,
            "customer": row.customer_id,
            "updated": row.updated,
        }

    def test_multiple_orders_mixed_coverage_billing_review(self):
        ticket = self.post(
            "new",
            key=str(uuid4()),
            title="Synthetic switch outage",
            description="Synthetic only",
            customer=str(self.customer.pk),
            reason="Record request",
        )
        first = self.post(
            "order", ticket, key=str(uuid4()), description="Replace switch"
        )
        second = self.post(
            "order",
            first["parent"],
            key=str(uuid4()),
            description="Inspect cabling",
        )
        self.assertEqual(first["status"], "Draft")
        self.assertEqual(second["status"], "Draft")
        self.assertNotEqual(first["code"], second["code"])

        asset = Asset.objects.create(name="Synthetic switch", customer=self.customer)
        linked = self.post(
            "attach",
            first,
            relation="asset",
            target=str(asset.pk),
            targetVersion=1,
            reason="Link warranty evidence",
        )
        evidence = linked["references"][0]["link"]
        mixed = [
            {
                "item": "Labor",
                "billing": "Billable",
                "basis": "Synthetic quote",
            },
            {
                "item": "Switch",
                "billing": "Covered",
                "basis": "Synthetic warranty",
                "evidence": evidence,
            },
            {
                "item": "Inspection",
                "billing": "Non-billable",
                "basis": "Synthetic courtesy",
            },
        ]
        draft = self.post("coverage", linked, lines=mixed, reason="Review mixed scope")
        pending = self.post(
            "status",
            draft,
            status="Awaiting Authorization",
            reason="Request authorization",
        )
        proof = {
            "verified": True,
            "order": first["id"],
            "customer": str(self.customer.pk),
            "revision": draft["revision"],
            "signature": "fixture",
            "quote": "synthetic-quote",
            "covered": ["1"],
            "expires": now() + timedelta(days=1),
        }
        with (
            patch("service.execution.authority", return_value=proof),
            patch("service.execution.coverage_current", return_value=True),
        ):
            approved = self.post("approve", pending, reason="Proof checked")
            scheduled = self.post(
                "schedule",
                approved,
                deadline=(now() + timedelta(hours=2)).isoformat(),
                reason="Agreed slot",
            )
            running = self.post("start", scheduled, reason="Begin work")
            work = {
                "key": str(uuid4()),
                "performed": "Replaced switch",
                "outcome": "Connectivity restored",
                "reason": "Work finished",
            }
            done = self.post("complete", running, **work)
            replay = self.post("complete", running, **work)
            self.assertEqual(replay["version"], done["version"])
            closed = self.post("close", done, reason="Customer accepted")

        self.assertEqual(closed["status"], "Closed")
        tasks = Task.objects.filter(
            service_id=first["id"], config__title="Billing review"
        )
        self.assertEqual(tasks.count(), 1)
        task = tasks.get()
        self.assertEqual(task.state, "Ready")
        self.assertEqual(Task.objects.count(), 1)

        unresolved = self.post(
            "coverage",
            second,
            lines=[{"item": "Diagnostic", "billing": "Unresolved"}],
            reason="Coverage not decided",
        )
        waiting = self.post(
            "status",
            unresolved,
            status="Awaiting Authorization",
            reason="Review unresolved line",
        )
        unresolved_proof = {
            **proof,
            "order": second["id"],
            "revision": waiting["revision"],
        }
        with (
            patch("service.execution.authority", return_value=unresolved_proof),
            patch("service.execution.coverage_current", return_value=True),
        ):
            refused = self.client.post(
                "/api/service",
                {
                    "id": waiting["id"],
                    "version": waiting["version"],
                    "action": "approve",
                    "reason": "Try approval",
                },
                content_type="application/json",
                secure=True,
            )
            self.assertEqual(refused.status_code, 403)
        cancelled = self.post(
            "status", waiting, status="Cancelled", reason="Superseded"
        )
        self.assertEqual(cancelled["status"], "Cancelled")
        self.assertEqual(cancelled["details"]["lines"][0]["billing"], "Unresolved")

        detail = self.client.get(
            "/api/service", {"id": str(ticket["id"])}, secure=True
        ).json()
        resolved = self.post(
            "status", detail, status="Resolved", reason="Visit complete"
        )
        closed_ticket = self.post(
            "status", resolved, status="Closed", reason="Customer confirmed"
        )
        self.assertEqual(closed_ticket["status"], "Closed")

        order = Record.objects.get(pk=first["id"])
        self.assertEqual(order.details["billing"], "Pending invoice")
        task.refresh_from_db()
        self.assertEqual(task.state, "Ready")
        self.assertEqual(
            self.client.get("/api/service", secure=True).json()["counts"][
                "Billing review"
            ],
            1,
        )
        blocked = self.client.post(
            "/api/service",
            {
                "id": first["id"],
                "version": order.version,
                "action": "archive",
                "reason": "Try archive",
            },
            content_type="application/json",
            secure=True,
        )
        self.assertEqual(blocked.status_code, 400)
        blocked = self.client.post(
            "/api/service",
            {
                "id": first["id"],
                "version": order.version,
                "action": "done",
                "reason": "Try final done",
            },
            content_type="application/json",
            secure=True,
        )
        self.assertEqual(blocked.status_code, 400)

        before = {
            "ticket": self.snapshot(ticket["id"]),
            "first": self.snapshot(first["id"]),
            "second": self.snapshot(second["id"]),
            "events": list(
                Event.objects.order_by("id").values_list("id", "action", "created")
            ),
            "task": Task.objects.values("id", "state", "version")[0],
            "customer": Customer.objects.get(pk=self.customer.pk).reference,
        }
        document = copy.deepcopy(
            self.admin.get("/api/business/settings", secure=True).json()["document"]
        )
        document["defaults"]["terms"] = "Synthetic terms only."
        document["defaults"]["service"]["priority"] = "High"
        document["defaults"]["service"]["follow_up_days"] = 3
        document["hours"]["holidays"] = [
            {"date": "2026-12-25", "label": "Synthetic closure"}
        ]
        document["numbering"]["customer"] = {
            "prefix": "CLX",
            "min_width": 8,
        }
        base = self.admin.get("/api/business/settings", secure=True).json()["version"]
        reviewed = self.settings("preview", document=document, base_version=base)
        self.settings(
            "save",
            document=document,
            base_version=base,
            token=reviewed["token"],
            confirmed=True,
            reason="Change service settings after records exist",
        )
        after = {
            "ticket": self.snapshot(ticket["id"]),
            "first": self.snapshot(first["id"]),
            "second": self.snapshot(second["id"]),
            "events": list(
                Event.objects.order_by("id").values_list("id", "action", "created")
            ),
            "task": Task.objects.values("id", "state", "version")[0],
            "customer": Customer.objects.get(pk=self.customer.pk).reference,
        }
        self.assertEqual(after, before)
        task.refresh_from_db()
        self.assertEqual(task.state, "Ready")
        self.assertEqual(
            self.client.get("/api/service", secure=True).json()["counts"][
                "Billing review"
            ],
            1,
        )

        target = self.post(
            "done",
            closed,
            code=400,
            reason="Reason only",
        )
        self.assertIn("provider", str(target).lower())
        task.refresh_from_db()
        self.assertEqual(task.state, "Ready")
        self.assertEqual(
            Record.objects.get(pk=first["id"]).details["billing"],
            "Pending invoice",
        )

        payment = {
            "verified": True,
            "paid": True,
            "invoice": "INV-SYNTHETIC",
            "order": first["id"],
            "customer": str(self.customer.pk),
            "expires": now() + timedelta(hours=1),
        }
        for change in (
            {"verified": False},
            {"paid": False},
            {"invoice": ""},
            {"order": second["id"]},
            {"expires": now() - timedelta(hours=1)},
        ):
            with patch(
                "service.execution.payment",
                return_value={**payment, **change},
            ):
                self.post(
                    "done",
                    closed,
                    code=400,
                    reason="Try unverified payment",
                )
        task.refresh_from_db()
        self.assertEqual(task.state, "Ready")
        with patch("service.execution.payment", return_value=payment):
            completed = self.post(
                "done",
                closed,
                reason="Verified provider payment",
            )
        task.refresh_from_db()
        self.assertEqual(task.state, "Completed")
        self.assertEqual(completed["details"]["billing"], "Billing complete")
        self.assertEqual(Task.objects.count(), 1)
        self.assertEqual(
            self.client.get("/api/service", secure=True).json()["counts"][
                "Billing review"
            ],
            0,
        )
        archived = self.post("archive", completed, reason="Completed")
        self.assertTrue(archived["archived"])
        self.assertGreater(verify()[0], 0)
