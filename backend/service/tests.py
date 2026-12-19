import json
from concurrent.futures import ThreadPoolExecutor
from email.message import EmailMessage
from uuid import uuid4

from core.test_accounts import operator
from customers.models import Customer
from django.contrib.auth.models import User
from django.db import DatabaseError, connections, transaction
from django.test import TestCase, TransactionTestCase
from foundation.ledger import verify
from foundation.models import Business
from foundation.policy import Conflict
from foundation.search import results
from rest_framework.exceptions import ValidationError
from workflows.models import Task

from .intake import receive
from .models import Event, Record


def synthetic(key, title="Synthetic switch failure"):
    m = EmailMessage()
    m.set_content("Synthetic only")
    payload = dict(
        schema="synthetic-v1",
        request=str(key),
        title=title,
        requester="Synthetic caller",
        email="example@fixture.test",
        description="Lost connectivity",
    )
    m.add_attachment(
        json.dumps(payload).encode(),
        maintype="application",
        subtype="json",
        filename="service-request.json",
    )
    return m.as_bytes()


class ServiceTests(TestCase):
    def setUp(self):
        self.staff = operator()
        self.client.force_login(self.staff)
        self.c = Customer.objects.create(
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
        self.assertEqual(response.status_code, code, response.content[:220])
        return response.json()

    def ticket(self, **kw):
        return self.post(
            "new",
            key=str(uuid4()),
            title="Test switch",
            description="Private diagnostic",
            **kw,
        )

    def test_orders(self):
        row = self.ticket()
        self.post("order", row, 403, key=str(uuid4()), description="Scope")
        row = self.post("match", row, reason="Phone confirmed", customer=str(self.c.pk))
        first = dict(key=str(uuid4()), description="Replace switch")
        order = self.post("order", row, **first)
        self.assertEqual(order["status"], "Draft")
        self.assertEqual(self.post("order", row, **first)["id"], order["id"])
        self.post("order", row, 409, key=str(uuid4()), description="Stale")
        ticket = order["parent"]
        self.assertEqual(ticket["status"], "Work Order Created")
        second = self.post(
            "order", ticket, key=str(uuid4()), description="Separate visit"
        )
        self.assertNotEqual(second["code"], order["code"])
        pending = self.post(
            "status", order, status="Awaiting Authorization", reason="Review"
        )
        for status in ("Approved", "Scheduled", "In Progress", "Work Completed"):
            self.post("status", pending, 403, status=status, reason="Attempt")
        self.post("status", pending, 400, status="Approved", role="Administrator")
        revised = self.post(
            "revise", pending, reason="New scope", description="New hardware"
        )
        self.assertEqual(revised["revision"], 2)
        self.assertEqual(revised["history"][-1]["scope"], "Replace switch")
        cancel = self.post("status", revised, status="Cancelled", reason="Duplicate")
        self.post("status", cancel, 400, status="Draft")
        self.post("status", cancel, status="Draft", reason="Correction")
        self.assertEqual(
            results(order["code"])[0]["items"][0]["url"], "/service/" + order["id"]
        )
        self.assertNotIn(
            "Private diagnostic", str(list(Business.objects.values("metadata")))
        )
        self.assertGreater(verify()[0], 0)
        with self.assertRaises(DatabaseError), transaction.atomic():
            Event.objects.update(reason="erase")

    def test_blocked_order_is_not_an_action(self):
        ticket = self.ticket(priority="Critical", customer=str(self.c.pk))
        order = self.post(
            "order", ticket, key=str(uuid4()), description="Proposed scope"
        )
        self.post("status", order, status="Awaiting Authorization", reason="Waiting")
        self.assertFalse(
            self.client.get("/api/overview", secure=True).json()["service"]
        )
        counts = self.client.get("/api/service", secure=True).json()["counts"]
        self.assertEqual(counts["Awaiting authorization"], 1)
        self.assertEqual(counts["Needs action"], 0)

    def test_waiting(self):
        ticket = self.ticket(priority="Critical")
        waiting = self.post(
            "status", ticket, status="Awaiting Customer", reason="Call back"
        )
        self.assertFalse(
            self.client.get("/api/overview", secure=True).json()["service"]
        )
        due = self.post("follow", waiting, deadline="2026-01-01T08:00")
        self.assertTrue(self.client.get("/api/overview", secure=True).json()["service"])
        self.assertEqual(
            Task.objects.get().service_id.hex, waiting["id"].replace("-", "")
        )
        done = self.post("done", due, reason="Spoke to requester")
        self.post("status", done, 400, status="Resolved")
        resolved = self.post("status", done, status="Resolved", reason="Reset switch")
        closed = self.post("status", resolved, status="Closed", reason="Confirmed")
        self.post("status", closed, 400, status="In Review")
        self.post("status", closed, status="In Review", reason="Returned")

    def test_review(self):
        key = uuid4()
        req = receive(synthetic(key), self.staff)
        self.assertEqual(req.pk, receive(synthetic(key), self.staff).pk)
        with self.assertRaises(Conflict):
            receive(synthetic(key, "Changed"), self.staff)
        for raw in (b"bad", b"x" * 65537):
            with self.assertRaises(ValidationError):
                receive(raw, self.staff)
        self.assertFalse(results("Synthetic switch"))
        data = dict(id=str(req.pk), version=1)
        ticket = self.post("convert", data, key=str(uuid4()))
        self.assertIsNone(ticket["customer"])
        self.post("convert", data, 409, key=str(uuid4()))
        self.assertEqual(Record.objects.count(), 2)

    def test_restrictions(self):
        ticket = self.ticket(customer=str(self.c.pk))
        self.c.status = "Do Not Engage"
        self.c.save()
        self.post("note", ticket, 403, reason="restricted")
        self.post("order", ticket, 403, key=str(uuid4()), description="Blocked")
        admin = User.objects.create_superuser("Admin")
        self.client.force_login(admin)
        self.assertEqual(self.client.get("/api/service", secure=True).status_code, 200)
        self.client.force_login(User.objects.create_user("bare", is_staff=True))
        self.assertEqual(self.client.get("/api/service", secure=True).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get("/api/service", secure=True).status_code, 403)

    def test_ticket_cancellation_and_history(self):
        ticket = self.ticket()
        self.post("status", ticket, 400, status="Cancelled", reason="")
        cancelled = self.post("status", ticket, status="Cancelled", reason="Duplicate")
        archived = self.post("archive", cancelled, reason="Confirmed")
        self.post("status", archived, 400, status="In Review", reason="Reopen")
        restored = self.post("restore", archived, reason="New evidence")
        reopened = self.post(
            "status", restored, status="In Review", reason="Issue returned"
        )
        self.assertEqual(reopened["history"][-2]["reason"], "Duplicate")
        self.assertEqual(len(reopened["history"]), 5)
        self.post("status", reopened, 400, status="Work Order Created", reason="Bypass")
        with self.assertRaises(DatabaseError), transaction.atomic():
            Record.objects.filter(pk=ticket["id"]).update(number=999, version=6)

    def test_existing_ticket_and_disposition(self):
        ticket = self.ticket()
        first = receive(synthetic(uuid4()), self.staff)
        req = dict(id=str(first.pk), version=1)
        self.post(
            "link", req, 409, ticket=ticket["id"], ticketVersion=9, reason="Incorrect"
        )
        self.post(
            "link", req, ticket=ticket["id"], ticketVersion=1, reason="Phone match"
        )
        self.post("dismiss", req, 409, reason="Second write")
        other = receive(synthetic(uuid4()), self.staff)
        req = dict(id=str(other.pk), version=1)
        self.post("dismiss", req, 400)
        self.post("dismiss", req, reason="Confirmed duplicate")
        self.assertEqual(Record.objects.filter(kind="ticket").count(), 1)

    def test_merge_and_stale_preview(self):
        target = Customer.objects.create(
            name="Synthetic survivor", kind="Business", status="Client"
        )
        ticket = self.ticket(customer=str(self.c.pk))
        order = self.post("order", ticket, key=str(uuid4()), description="Test scope")

        def merge(action, status=200, **kw):
            response = self.client.post(
                f"/api/customers/{target.pk}/merge",
                {
                    "action": action,
                    "version": target.version,
                    "source": self.c.number,
                    **kw,
                },
                content_type="application/json",
                secure=True,
            )
            self.assertEqual(response.status_code, status, response.content[:120])
            return response.json()

        preview = merge("preview")
        self.assertEqual(len(preview["move"]["service"]), 2)
        self.post("note", order, reason="New note")
        confirm = dict(confirmed=True, reason="Duplicate", choices={"name": "keep"})
        merge("confirm", 409, token=preview["token"], **confirm)
        merge("confirm", token=merge("preview")["token"], **confirm)
        self.assertEqual(Record.objects.filter(customer=target).count(), 2)
        self.assertTrue(
            Event.objects.filter(customer=self.c, action="ticket_created").exists()
        )
        self.assertGreater(verify()[0], 0)

    def test_competing_operators_and_subjects(self):
        original = self.ticket()
        second = self.ticket()
        self.client.force_login(operator("Second"))
        taken = self.post("claim", original, reason="Shift change")
        self.assertEqual(taken["owner"], "Second")
        self.client.force_login(self.staff)
        self.post("note", original, 409, reason="Out of date")
        self.post("follow", taken, deadline="2027-02-01T10:00")
        with self.assertRaises(DatabaseError), transaction.atomic():
            Task.objects.update(service_id=second["id"])
        self.assertEqual(
            Task.objects.get().signal.service_id, Task.objects.get().service_id
        )


class ConcurrentIntake(TransactionTestCase):
    def test_replay(self):
        actor = operator()
        raw = synthetic(uuid4())

        def attempt(_):
            try:
                return receive(raw, User.objects.get(pk=actor.pk)).pk
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(len(set(pool.map(attempt, range(2)))), 1)
        self.assertEqual(Event.objects.count(), 1)
