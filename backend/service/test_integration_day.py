"""Synthetic only. The installed adapter cannot authorize work."""

from base64 import urlsafe_b64encode
from datetime import timedelta
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import UUID

from core.provider_contracts import (
    ReviewRequired,
    docuseal_candidate,
    gmail_fixture_bytes,
    inkvoice_candidate,
)
from core.test_accounts import operator
from customers.models import Customer, Opportunity
from django.test import TestCase
from django.utils.timezone import now
from files.models import Revision
from files.storage import read
from foundation.ledger import verify
from foundation.policy import Conflict
from workflows.models import Task

from .intake import receive
from .models import Context, Event, Record
from .tests import synthetic


class IntegrationDay(TestCase):
    def setUp(self):
        self.actor = operator()
        self.client.force_login(self.actor)
        self.contact = {"business": "Fixture Studio", "email": "studio@fixture.test"}

    def post(self, row, action, expected=200, **values):
        response = self.client.post(
            "/api/service",
            {
                "id": row["id"],
                "version": row["version"],
                "action": action,
                "reason": "Synthetic day review",
                **values,
            },
            content_type="application/json",
            secure=True,
        )
        self.assertEqual(response.status_code, expected)
        return response.json()

    def submit(self, request, delivery, channel="Project", **values):
        raw = synthetic(
            UUID(int=request),
            "Network installation" if channel == "Project" else "Switch outage",
            channel=channel,
            **self.contact,
            **values,
        )
        envelope = {
            "id": str(delivery),
            "raw": urlsafe_b64encode(raw).decode().rstrip("="),
        }
        return receive(
            gmail_fixture_bytes(envelope, str(delivery)),
            self.actor,
            delivery=UUID(int=delivery),
            verified=True,
        )

    def test_day_and_replay(self):
        with (
            TemporaryDirectory(prefix="jo-fixture-", dir="/tmp") as root,
            self.settings(JASPER_STORAGE=root),
        ):
            files = [("plan.txt", b"Fictional floor plan")]
            intake = self.submit(1, 11, attachments=files)
            self.assertEqual(self.submit(1, 12, attachments=files).pk, intake.pk)
            self.assertEqual(intake.source, "Synthetic email")
            self.assertEqual(intake.customer.status, "Prospect")
            self.assertEqual(intake.opportunity.stage, "New Inquiry")
            self.assertIn(intake.code, intake.opportunity.notes)
            self.assertTrue(intake.opportunity.follow_up)
            self.assertEqual(
                read(Context.objects.get(record=intake).revision.blob), files[0][1]
            )
            service = self.submit(2, 13, "Service")
            self.assertEqual(service.customer_id, intake.customer_id)
            self.assertTrue(Task.objects.get(service=service.ticket).deadline)
            self.assertEqual(Customer.objects.count(), 1)
            self.assertFalse(Record.objects.filter(kind="order").exists())

            # Operator decisions through the normal permission and revision checks.
            customer = Customer.objects.get()
            self.assertEqual(customer.status, "Prospect")
            base = f"/api/customers/{customer.pk}"
            for path, data in [
                (f"/opportunities/{intake.opportunity_id}", {"stage": "Consultation"}),
                ("", {"status": "Client"}),
            ]:
                response = self.client.patch(
                    base + path,
                    {
                        "data": data,
                        "version": customer.version,
                        "reason": "Operator confirmed relationship",
                    },
                    content_type="application/json",
                    secure=True,
                )
                self.assertEqual(response.status_code, 200)
                customer.refresh_from_db()
            ticket = service.ticket
            self.post(
                {"id": str(ticket.pk), "version": ticket.version},
                "status",
                status="In Review",
            )
            Customer.objects.create(
                name="Other studio",
                kind="Business",
                status="Lead",
                email=customer.email,
            )
            held = self.submit(3, 14)
            self.assertEqual(held.status, "Needs review")
            self.assertIsNone(held.customer_id)
            before = verify()
            self.assertEqual(self.submit(1, 15, attachments=files).pk, intake.pk)
            self.assertEqual(self.submit(2, 13, "Service").pk, service.pk)
            with self.assertRaises(Conflict):
                self.submit(1, 16, attachments=[("plan.txt", b"Edited content")])
            self.assertEqual(verify(), before)
            customer.refresh_from_db()
            self.assertEqual(customer.status, "Client")
            self.assertEqual(Opportunity.objects.get().stage, "Consultation")
            self.assertEqual(Record.objects.get(kind="ticket").status, "In Review")
            self.assertEqual(Revision.objects.count(), 1)
            self.assertEqual(Task.objects.count(), 1)

    def test_scope_and_late_billing_evidence(self):
        ticket = self.submit(2, 13, "Service").ticket
        order = self.post(
            {"id": str(ticket.pk), "version": ticket.version},
            "order",
            key=str(UUID(int=41)),
            description="Replace switch",
        )
        lines = [
            {"item": item, "billing": "Billable", "basis": "Quote review"}
            for item in ("Hardware", "Labor")
        ]
        draft = self.post(order, "coverage", lines=lines)
        pending = self.post(draft, "status", status="Awaiting Authorization")
        cutoff = now()
        facts = {
            "activation": cutoff,
            "authenticated": True,
            "trusted_creation": True,
            "matched": True,
        }
        quote = inkvoice_candidate("quote", "quote7", created=cutoff, **facts)
        submission = docuseal_candidate(
            {
                "event_type": "submission.completed",
                "data": {"id": 7, "created_at": cutoff.isoformat()},
            },
            **facts,
        )
        self.post(pending, "approve", 403)
        # Only the fake verifier has access to these normalized decisions.
        evidence = {"items": ["Hardware", "Labor"], "decision": "accepted"}
        proof = {
            "quote": quote.source_id,
            "signature": submission.source_id,
            "order": order["id"],
            "customer": str(ticket.customer_id),
            "revision": draft["revision"],
            "expires": cutoff + timedelta(days=1),
        }

        def mock_authority(row):
            approved = evidence["decision"] == "accepted" and evidence["items"] == [
                line["item"] for line in row.details["lines"]
            ]
            return {**proof, "verified": approved}

        with patch("service.execution.authority", side_effect=mock_authority):
            for decision in ("refused", "cancelled", "revoked"):
                evidence["decision"] = decision
                self.post(pending, "approve", 403)
            evidence["decision"] = "accepted"
            with patch.dict(evidence, items=["Hardware"]):
                self.post(pending, "approve", 403)
            for mismatch in (
                {"expires": cutoff},
                {"customer": str(UUID(int=3))},
                {"revision": 0},
                {"order": str(UUID(int=4))},
            ):
                with patch.dict(proof, mismatch):
                    self.post(pending, "approve", 403)
            approved = self.post(pending, "approve")
            scheduled = self.post(approved, "schedule", deadline="2099-01-01T10:00")
            with patch.dict(evidence, decision="revoked"):
                self.post(scheduled, "start", 403)
            running = self.post(scheduled, "start")
            work = {
                "key": str(UUID(int=42)),
                "performed": "Installed",
                "outcome": "Tested",
            }
            done = self.post(running, "complete", **work)
            self.assertEqual(
                self.post(running, "complete", **work)["version"], done["version"]
            )
            closed = self.post(done, "close")
        self.assertEqual(closed["status"], "Closed")
        before = verify()
        old = cutoff - timedelta(microseconds=1)
        self.assertIsNone(inkvoice_candidate("invoice", "old", created=old, **facts))
        with self.assertRaises(ReviewRequired):
            inkvoice_candidate(
                "invoice", "unknown", created=cutoff, **{**facts, "matched": False}
            )
        references = {
            inkvoice_candidate("invoice", "bill7", created=cutoff, **facts)
            for _ in range(3)
        }
        self.assertEqual(len(references), 1)
        self.post(closed, "done", 400)
        self.assertEqual(Event.objects.filter(action="order_complete").count(), 1)
        self.assertEqual(
            Task.objects.get(service_id=order["id"]).config["title"], "Billing review"
        )
        self.assertEqual(
            Record.objects.get(pk=order["id"]).details["billing"], "Pending invoice"
        )
        self.assertEqual(verify(), before)
