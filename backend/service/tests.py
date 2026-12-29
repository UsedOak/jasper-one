import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from email.message import EmailMessage
from unittest.mock import patch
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


def synthetic(key, title="Synthetic switch failure", **values):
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
    supporting = values.pop("attachments", [])
    payload.update(values)
    m.add_attachment(
        json.dumps(payload).encode(),
        maintype="application",
        subtype="json",
        filename="service-request.json",
    )
    for name, body in supporting:
        m.add_attachment(body, maintype="text", subtype="plain", filename=name)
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
        from .api import listing
        scoped = listing(dict(customer=str(self.c.pk), orders="1"))
        self.assertEqual({r["code"] for r in scoped["rows"]}, {order["code"], second["code"]})
        self.assertEqual(listing(dict(customer=str(uuid4()), orders="1"))["counts"]["All"], 0)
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

    def test_field_note_request_key_and_fail_closed(self):
        ticket = self.ticket(customer=str(self.c.pk))
        key = str(uuid4())
        first = self.post("note", ticket, reason="Field note", key=key)
        replay = self.post("note", ticket, reason="Field note", key=key)
        self.assertEqual(replay["version"], first["version"])
        self.assertEqual(replay["history"][0]["reason"], "Field note")
        self.post("note", first, 409, reason="Changed text", key=key)
        self.assertEqual(
            Event.objects.filter(action="note_added").count(), 1
        )
        self.c.status = "Do Not Engage"
        self.c.save()
        self.post("note", replay, 403, reason="Blocked", key=str(uuid4()))
        other = self.ticket()
        cancelled = self.post(
            "status", other, status="Cancelled", reason="Duplicate"
        )
        archived = self.post("archive", cancelled, reason="Confirmed")
        self.post("note", archived, 400, reason="Blocked", key=str(uuid4()))
        self.assertEqual(
            Event.objects.filter(action="note_added").count(), 1
        )

    def test_field_photo_links_to_active_order_without_scope_reset(self):
        from datetime import timedelta
        from unittest.mock import patch

        from django.utils.timezone import now
        from files.models import Blob, Link, Node, Revision

        ticket = self.ticket(customer=str(self.c.pk))
        order = self.post("order", ticket, key=str(uuid4()), description="Inspect")
        draft = self.post(
            "coverage",
            order,
            lines=[dict(item="Inspect", billing="Non-billable", basis="Courtesy")],
            reason="Review",
        )
        pending = self.post(
            "status", draft, status="Awaiting Authorization", reason="Verify"
        )
        proof = dict(
            verified=True,
            order=order["id"],
            customer=str(self.c.pk),
            revision=draft["revision"],
            signature="fixture",
            expires=now() + timedelta(days=1),
        )
        node = Node.objects.create(name="field-photo.jpg", current=1)
        blob = Blob.objects.create(
            digest=uuid4().hex * 2, size=10, kind="JPEG", pages=0
        )
        revision = Revision.objects.create(
            node=node, blob=blob, number=1, original="field-photo.jpg",
            actor=self.staff,
        )
        Link.objects.create(node=node, customer=self.c)
        with patch("service.execution.authority", return_value=proof):
            approved = self.post("approve", pending, reason="Verified")
            scheduled = self.post(
                "schedule", approved, deadline="2099-01-01T10:00", reason="Agreed"
            )
            running = self.post("start", scheduled, reason="Begin")
            attached = self.post(
                "attach",
                running,
                relation="revision",
                target=str(revision.identity),
                targetVersion=node.generation,
                reason="Field photo from quick note.",
            )
        self.assertEqual(attached["status"], "In Progress")
        self.assertEqual(attached["revision"], running["revision"])
        self.assertIn(
            str(revision.identity),
            [item["id"] for item in attached["references"]],
        )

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

    def test_prospect_routes_and_delivery(self):
        from customers.models import Opportunity

        from .models import Delivery

        delivery = uuid4()
        raw = synthetic(uuid4(), channel="Project", business="Synthetic Lab")
        routed = receive(raw, self.staff, verified=True, delivery=delivery)
        self.assertEqual(routed.status, "Routed")
        self.assertEqual(routed.customer.status, "Prospect")
        self.assertEqual(routed.customer.acquisition, "Business website")
        self.assertEqual(routed.opportunity.stage, "New Inquiry")
        self.assertIn(routed.code, routed.opportunity.notes)
        self.assertLess(routed.opportunity.follow_up.weekday(), 5)
        self.assertEqual(
            receive(raw, self.staff, verified=True, delivery=uuid4()).pk, routed.pk
        )
        self.assertEqual(Delivery.objects.count(), 2)
        self.assertEqual(Opportunity.objects.count(), 1)
        with self.assertRaises(Conflict):
            receive(synthetic(uuid4()), self.staff, delivery=delivery, verified=True)
        service = receive(
            synthetic(
                uuid4(), business="Synthetic Lab", method="Remote", location="Studio"
            ),
            self.staff,
            verified=True,
        )
        self.assertEqual(service.ticket.customer_id, routed.customer_id)
        self.assertEqual(service.ticket.details["location"], "Studio")
        self.assertEqual(Task.objects.get().service_id, service.ticket_id)
        contact = synthetic(uuid4(), business="Synthetic Lab", channel="Contact")
        self.assertEqual(
            receive(contact, self.staff, verified=True, qualified=True).status, "Routed"
        )
        self.assertEqual(Customer.objects.count(), 2)
        self.assertEqual(Opportunity.objects.count(), 2)
        self.assertGreater(verify()[0], 0)
        self.assertNotIn(
            "example@fixture.test", str(list(Business.objects.values("metadata")))
        )

    def test_intake_follow_up_uses_current_business_calendar(self):
        from configuration.calendar import WEEKDAYS

        from . import routing

        week = {day: [{"start": "00:00", "end": "24:00"}] for day in WEEKDAYS}
        base = {
            "settings": None,
            "timezone": "America/Los_Angeles",
            "label": "Pacific time",
            "week": week,
            "holidays": [],
        }
        created = datetime(2026, 6, 18, 4, 0, tzinfo=UTC)
        cases = (
            ([], date(2026, 6, 18), datetime(2026, 6, 19, 4, 0, tzinfo=UTC)),
            (
                ["2026-06-18"],
                date(2026, 6, 19),
                datetime(2026, 6, 20, 4, 0, tzinfo=UTC),
            ),
        )
        for holidays, expected_date, expected_deadline in cases:
            cal = {**base, "holidays": holidays}
            label = "Synthetic Calendar " + (holidays[0] if holidays else "open")
            with patch("django.utils.timezone.now", return_value=created):
                row = receive(
                    synthetic(uuid4(), channel="Project", business=label), self.staff
                )
            self.assertEqual(row.created, created)
            customer = Customer.objects.create(
                name=label, kind="Business", status="Prospect"
            )
            with patch("configuration.calendar.current", return_value=cal):
                routed = routing.route(row, self.staff, customer, "Reviewed inquiry")
            self.assertEqual(routed.opportunity.follow_up, expected_date)

            with patch("django.utils.timezone.now", return_value=created):
                service = receive(
                    synthetic(uuid4(), channel="Service"), self.staff
                )
            self.assertEqual(service.created, created)
            with patch("configuration.calendar.current", return_value=cal):
                ticket = routing.route(service, self.staff, self.c, "Reviewed request")
            self.assertEqual(
                Task.objects.get(service_id=ticket.pk).deadline, expected_deadline
            )
        self.assertGreater(verify()[0], 0)

    def test_ambiguous_or_unqualified_review(self):
        from customers.models import Opportunity

        for options in (dict(existing="Yes"), dict(channel="Contact")):
            row = receive(synthetic(uuid4(), **options), self.staff, verified=True)
            self.assertEqual(row.status, "Needs review")
            self.assertTrue(row.details["review"])
        self.assertEqual(Customer.objects.count(), 1)
        req = dict(id=str(row.id), version=1)
        self.post("convert", req, 400, key=str(uuid4()))
        self.post("route", req, customer=str(self.c.pk), reason="Qualified")
        self.assertEqual(Opportunity.objects.get().customer, self.c)
        self.c.email = "example@fixture.test"
        self.c.status = "Do Not Engage"
        self.c.save()
        for status in ("Do Not Engage", "Archived", "Client"):
            self.c.status = status
            self.c.save()
            row = receive(synthetic(uuid4()), self.staff, verified=True)
            self.assertEqual(row.status, "Needs review")
        Customer.objects.create(
            name="Synthetic caller",
            email=self.c.email,
            kind="Individual",
            status="Prospect",
        )
        self.assertEqual(
            receive(synthetic(uuid4()), self.staff, verified=True).status,
            "Needs review",
        )
        self.assertFalse(Record.objects.filter(kind="ticket").exists())
        for payload in (
            dict(verified="Yes"),
            dict(schema="other"),
            dict(email="someone@example.com"),
        ):
            with self.assertRaises(ValidationError):
                receive(synthetic(uuid4(), **payload), self.staff, verified=True)

    def test_scope_links_and_history(self):
        from customers.models import Location
        from equipment.models import Asset
        from files.models import Blob, Link, Node, Revision
        from projects.models import Project

        ticket = self.ticket(customer=str(self.c.pk))
        other = Customer.objects.create(
            name="Unrelated", kind="Individual", status="Client"
        )
        asset = Asset.objects.create(name="Synthetic switch", customer=other)
        params = dict(
            target=str(asset.pk), targetVersion=1, relation="asset", reason="Diagnosis"
        )
        self.post("attach", ticket, 404, **params)
        asset.customer = self.c
        asset.version = 2
        asset.save()
        self.post("attach", ticket, 409, **params)
        params["targetVersion"] = 2
        linked = self.post("attach", ticket, **params)
        self.post("attach", linked, 400, **params)
        project = Project.objects.create(
            name="Network", customer=self.c, kind="Infrastructure"
        )
        location = Location.objects.create(
            name="Studio", address="Synthetic", customer=self.c
        )
        node = Node.objects.create(name="Evidence", current=1)
        Link.objects.create(node=node, customer=self.c)
        revision = Revision.objects.create(
            node=node,
            number=1,
            actor=self.staff,
            original="file",
            blob=Blob.objects.create(digest="1" * 64, size=2, kind="TXT", pages=0),
        )
        for kind, pk in (
            ("project", project.pk),
            ("location", location.pk),
            ("revision", revision.identity),
        ):
            opts = self.client.get(
                "/api/service", {"id": ticket["id"], "relation": kind}, secure=True
            ).json()
            self.assertEqual(opts["items"][0]["id"], str(pk))
            linked = self.post(
                "attach",
                linked,
                target=str(pk),
                targetVersion=1,
                relation=kind,
                reason="Reference",
            )
        self.assertEqual(len(linked["references"]), 4)
        self.assertEqual(
            self.client.get(
                "/api/service", {"project": str(project.pk)}, secure=True
            ).json()["counts"]["All"],
            1,
        )
        asset.customer = other
        asset.save()
        view = self.client.get("/api/service", {"id": ticket["id"]}, secure=True).json()
        self.assertNotIn("Synthetic switch", str(view["references"]))
        self.assertEqual(
            self.client.get(
                "/api/service", {"asset": str(asset.pk)}, secure=True
            ).json()["counts"]["All"],
            0,
        )
        detached = self.post(
            "detach", linked, target=linked["references"][0]["link"], reason="Moved"
        )
        self.assertEqual(len(detached["references"]), 3)
        self.assertGreater(verify()[0], 0)

    def test_verified_order_and_billing_review(self):
        from datetime import timedelta
        from unittest.mock import patch

        from django.utils.timezone import now

        ticket = self.ticket(customer=str(self.c.pk))
        order = self.post("order", ticket, key=str(uuid4()), description="Install")
        for line in (
            dict(item="Labor", billing="Non-billable"),
            dict(item="Labor", billing="Covered", basis="Unverified"),
            dict(item="Test", billing="Unresolved", approved=True),
        ):
            self.post("coverage", order, 400, lines=[line], reason="Test")
        lines = [dict(item="Labor", billing="Billable", basis="Proposed quote")]
        draft = self.post("coverage", order, lines=lines, reason="Itemize")
        pending = self.post(
            "status", draft, status="Awaiting Authorization", reason="Verify"
        )
        self.post("approve", pending, 403, reason="Bypass")
        proof = dict(
            verified=True,
            order=order["id"],
            customer=str(self.c.pk),
            revision=1,
            signature="fixture",
            expires=now() + timedelta(days=1),
        )
        with patch("service.execution.authority", return_value=proof):
            self.post("approve", pending, 403, reason="Old revision")
            proof["revision"] = draft["revision"]
            self.post("approve", pending, 403, reason="Missing quote")
            proof["quote"] = "Synthetic"
            approved = self.post("approve", pending, reason="Verified")
            scheduled = self.post(
                "schedule", approved, deadline="2099-01-01T10:00", reason="Agreed"
            )
            proof["verified"] = False
            self.post("start", scheduled, 403, reason="Revoked")
            proof["verified"] = True
            running = self.post("start", scheduled, reason="Begin")
            work = dict(
                reason="Finished",
                key=str(uuid4()),
                performed="Connected",
                outcome="Tested",
            )
            self.post("complete", running, 400, key=str(uuid4()), reason="Incomplete")
            proof["verified"] = False
            self.post("complete", running, 403, **work)
            proof["verified"] = True
            done = self.post("complete", running, **work)
            self.assertEqual(
                self.post("complete", running, **work)["version"], done["version"]
            )
            self.post("complete", running, 409, **dict(work, outcome="Changed"))
            closed = self.post("close", done, reason="Accepted")
            self.post("archive", closed, 400, reason="Billing still due")
            self.post("done", closed, 400, reason="Cannot confirm invoice manually")
        self.assertEqual(Task.objects.get().config["title"], "Billing review")
        self.assertEqual(
            self.client.get(
                "/api/service", {"queue": "Billing review"}, secure=True
            ).json()["counts"]["Billing review"],
            1,
        )
        self.assertEqual(Event.objects.filter(action="order_complete").count(), 1)
        self.assertGreater(verify()[0], 0)

    def test_nonbillable_completion_and_followup(self):
        from datetime import timedelta
        from unittest.mock import patch

        from django.utils.timezone import now

        ticket = self.ticket(customer=str(self.c.pk))
        order = self.post("order", ticket, key=str(uuid4()), description="Inspect")
        draft = self.post(
            "coverage",
            order,
            lines=[
                dict(
                    item="Inspect", billing="Non-billable", basis="Courtesy inspection"
                )
            ],
            reason="Review",
        )
        pending = self.post(
            "status", draft, status="Awaiting Authorization", reason="Verify"
        )
        proof = dict(
            verified=True,
            order=order["id"],
            customer=str(self.c.pk),
            revision=draft["revision"],
            signature="fixture",
            expires=now() + timedelta(days=1),
        )
        with patch("service.execution.authority", return_value=proof):
            approved = self.post("approve", pending, reason="Confirmed")
            scheduled = self.post(
                "schedule",
                approved,
                reason="Confirmed",
                deadline=(now() + timedelta(hours=1)).isoformat(),
            )
            started = self.post("start", scheduled, reason="Begin")
            paused = self.post("pause", started, reason="Access wait")
            proof.update(signature="Replaced")
            self.post("resume", paused, 403, reason="Changed evidence")
            proof.update(signature="fixture")
            running = self.post("resume", paused, reason="Access restored")
            completed = self.post(
                "complete",
                running,
                key=str(uuid4()),
                performed="Inspected",
                outcome="Clear",
                reason="Finished",
            )
            closed = self.post("close", completed, reason="Accepted")
        self.assertEqual(Task.objects.get().config["title"], "Order follow-up")
        self.post("archive", closed, 400, reason="Outstanding action")
        followed = self.post("done", closed, reason="Confirmed")
        self.post("archive", followed, reason="Completed")
        self.assertEqual(Task.objects.get().state, "Completed")
        self.assertEqual(
            self.client.get("/api/service", secure=True).json()["counts"][
                "Billing review"
            ],
            0,
        )
        self.assertGreater(verify()[0], 0)

    def test_attachments(self):
        from tempfile import TemporaryDirectory

        from files.models import Revision
        from files.records import associate
        from files.storage import read

        from .models import Context

        with (
            TemporaryDirectory(prefix="jo-fixture-", dir="/tmp") as root,
            self.settings(JASPER_STORAGE=root),
        ):
            key = uuid4()

            def submit(name, body):
                return receive(
                    synthetic(key, attachments=[(name, body)]),
                    self.staff,
                    verified=True,
                )

            for name, body in (
                ("bad.html", b"unsafe"),
                ("bad.txt", b"<script>"),
                ("../bad.txt", b"unsafe"),
            ):
                with self.assertRaises(ValidationError):
                    submit(name, body)
            self.assertFalse(Record.objects.exists())
            row = submit("safe.txt", b"synthetic")
            submit("safe.txt", b"synthetic")
            with self.assertRaises(Conflict):
                submit("safe.txt", b"changed")
            ref = Context.objects.get()
            self.assertEqual(ref.record_id, row.ticket_id)
            self.assertEqual(read(Revision.objects.get().blob), b"synthetic")
            with self.assertRaises(Conflict):
                associate(ref.revision.node, row.customer, self.staff, "unlink")
            self.assertGreater(verify()[0], 0)

    def test_review_files_wait_for_association(self):
        from tempfile import TemporaryDirectory

        from files.models import Revision

        with (
            TemporaryDirectory(prefix="jo-fixture-", dir="/tmp") as root,
            self.settings(JASPER_STORAGE=root),
        ):
            req = receive(
                synthetic(uuid4(), attachments=[("details.txt", b"fiction")]),
                self.staff,
            )
            self.assertFalse(Revision.objects.exists())
            ticket = self.post(
                "convert", dict(id=str(req.pk), version=1), key=str(uuid4())
            )
            self.assertFalse(Revision.objects.exists())
            matched = self.post(
                "match", ticket, customer=str(self.c.pk), reason="Confirmed"
            )
            self.assertEqual(len(matched["references"]), 1)
            self.assertEqual(Revision.objects.count(), 1)
            self.assertGreater(verify()[0], 0)

    def test_service_recipe(self):
        from workflows.test_rules import outcome

        spec = dict(
            name="Intake review",
            module="Service",
            category="Any",
            enabled=True,
            condition="Always",
            trigger="Ticket created",
            rows=[outcome("Check"), outcome("Discuss", deps=["Check"])],
        )

        def save(code, **extra):
            response = self.client.post(
                "/api/workflows",
                dict(
                    action="save",
                    spec=spec,
                    confirmed=True,
                    reason="Fixture",
                    version=extra.pop("version", 0),
                    **extra,
                ),
                content_type="application/json",
                secure=True,
            )
            self.assertEqual(response.status_code, code, response.content[:150])
            return response.json()

        spec["rows"][0]["criteria"] = "Deposit verified"
        save(400)
        spec["rows"][0]["criteria"] = "Manual"
        recipe = save(200)
        ticket = self.ticket()
        self.assertEqual(
            [x["state"] for x in ticket["commitments"]],
            ["Ready", "Pending prerequisites"],
        )
        spec["enabled"] = False
        save(200, series=recipe["series"], version=1)
        self.assertFalse(self.ticket()["commitments"])

        def finish(record, idx, code=200):
            t = record["commitments"][idx]
            return self.post(
                "finish",
                record,
                code,
                target=t["id"],
                targetVersion=t["version"],
                reason="Complete",
            )

        finish(ticket, 1, 400)
        second = finish(ticket, 0)
        self.assertEqual(second["commitments"][0]["revision"], 1)
        self.assertEqual(second["commitments"][0]["state"], "Ready")
        self.assertFalse(finish(second, 0)["commitments"])
        self.assertGreater(verify()[0], 0)

    def test_partial_coverage_remains_unresolved(self):
        from datetime import timedelta
        from unittest.mock import patch

        from django.utils.timezone import now
        from equipment.models import Asset

        asset = Asset.objects.create(name="Synthetic switch", customer=self.c)
        ticket = self.ticket(customer=str(self.c.pk))
        order = self.post("order", ticket, key=str(uuid4()), description="Service")
        linked = self.post(
            "attach",
            order,
            relation="asset",
            target=str(asset.pk),
            targetVersion=1,
            reason="Check warranty",
        )
        item = dict(
            item="Switch",
            billing="Covered",
            basis="Proposed warranty",
            evidence=linked["references"][0]["link"],
        )
        draft = self.post(
            "coverage",
            linked,
            lines=[item, dict(item="Travel", billing="Unresolved")],
            reason="Partial",
        )
        pending = self.post(
            "status", draft, status="Awaiting Authorization", reason="Review"
        )
        self.assertEqual(
            self.client.get("/api/service", secure=True).json()["counts"][
                "Coverage review"
            ],
            1,
        )
        proof = dict(
            verified=True,
            order=order["id"],
            customer=str(self.c.pk),
            revision=pending["revision"],
            signature="fixture",
            expires=now() + timedelta(days=1),
            covered=["0"],
        )
        with patch("service.execution.authority", return_value=proof):
            self.post("approve", pending, 403, reason="Unresolved travel")
            fixed = self.post(
                "coverage", pending, lines=[item], reason="Travel withdrawn"
            )
            pending = self.post(
                "status", fixed, status="Awaiting Authorization", reason="Verify"
            )
            proof.update(revision=fixed["revision"], expires=now() - timedelta(days=1))
            self.post("approve", pending, 403, reason="Expired")
            proof.update(expires=now() + timedelta(days=1), covered=[])
            self.post("approve", pending, 403, reason="Missing item approval")
            proof.update(covered=["0"])
            self.post("approve", pending, 403, reason="Unknown warranty")
            warranty = asset.warranty_links.create(
                kind="Manufacturer",
                start=now().date() - timedelta(days=30),
                expires=now().date() - timedelta(days=2),
                terms="Fixture only",
            )
            self.post("approve", pending, 403, reason="Expired warranty")
            warranty.expires = now().date() + timedelta(days=30)
            warranty.save()
            approved = self.post("approve", pending, reason="Verified")
            revised = self.post(
                "revise", approved, description="More work", reason="Expansion"
            )
            self.assertFalse(revised["verified"])
            self.assertNotIn("approval", revised["details"])
            self.assertEqual(revised["status"], "Draft")

    def test_existing_profile_is_never_promoted(self):
        self.c.email = "example@fixture.test"
        self.c.status = "Prospect"
        self.c.save()
        for channel in ("Project", "Service"):
            req = receive(
                synthetic(uuid4(), business=self.c.name, channel=channel),
                self.staff,
                verified=True,
            )
            self.assertEqual(req.customer_id, self.c.pk)
        self.c.refresh_from_db()
        self.assertEqual(self.c.status, "Prospect")
        self.assertEqual(Customer.objects.count(), 1)
        self.assertEqual(self.c.acquisition, "Unrecorded")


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

    def test_concurrent_routing(self):
        from customers.models import Opportunity

        actor = operator()
        raw = synthetic(uuid4(), channel="Project")

        def submit(_):
            try:
                return receive(
                    raw, User.objects.get(pk=actor.pk), verified=True, delivery=uuid4()
                ).pk
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(len(set(pool.map(submit, range(8)))), 1)
        self.assertEqual(Customer.objects.filter(status="Prospect").count(), 1)
        self.assertEqual(Opportunity.objects.count(), 1)
        self.assertEqual(Event.objects.count(), 2)
        self.assertGreater(verify()[0], 0)
