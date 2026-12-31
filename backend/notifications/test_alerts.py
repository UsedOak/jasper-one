"""Stage 8.2 action-center projection and alert override checks. Synthetic data only."""

import json
from datetime import timedelta
from uuid import uuid4

from core.models import WebsiteGate
from core.test_accounts import operator
from customers.models import Customer, Opportunity
from django.contrib.auth.models import User
from django.db import DatabaseError, transaction
from django.test import Client, TestCase
from django.utils.timezone import now
from foundation.ledger import verify
from foundation.models import Audit, Business
from service.models import Record
from workflows import engine
from workflows.models import Log, Recipe, Task
from workflows.test_rules import outcome, spec

from .models import AlertOverride, NotificationLog


class ActionCenter(TestCase):
    def setUp(self):
        self.owner = operator("Owner")
        self.client.force_login(self.owner)
        self.customer = Customer.objects.create(
            name="Synthetic Client", kind="Business", status="Client"
        )
        self.project = self._project()
        self.recipe = Recipe.objects.create(
            actor=self.owner,
            series=uuid4(),
            version=1,
            spec=spec(
                outcome(
                    "critical",
                    title="Critical action",
                    priority="Critical",
                    unit="Hours",
                    amount=240,
                    anchor="Event",
                ),
                outcome(
                    "overdue",
                    title="Overdue action",
                    priority="Standard",
                    unit="Hours",
                    amount=1,
                    anchor="Event",
                ),
                outcome(
                    "held",
                    title="Held action",
                    priority="Critical",
                    unit="Hours",
                    amount=240,
                    anchor="Event",
                ),
                outcome(
                    "waiting",
                    title="Waiting action",
                    priority="High",
                    party="Customer",
                    unit="Hours",
                    amount=240,
                    anchor="Event",
                ),
            ),
        )
        self._record(occurred=now() - timedelta(days=2))
        engine.drain()
        held = Task.objects.get(config__title="Held action")
        self._edit(held, state="On hold")

    def _project(self):
        from projects.models import Project

        return Project.objects.create(
            customer=self.customer, name="Synthetic project", kind="Infrastructure"
        )

    def _record(self, occurred=None):
        body = {
            "action": "record",
            "project": str(self.project.id),
            "reason": "Fixture",
            "confirmed": True,
            "event": "Work requested",
            "domain": False,
            "hosting": False,
            "key": str(uuid4()),
        }
        if occurred is not None:
            body["occurred"] = occurred.isoformat()
        response = self.client.post(
            "/api/workflows",
            body,
            secure=True,
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200, response.content[:300])

    def _edit(self, task, **data):
        task.refresh_from_db()
        body = {
            "action": "edit",
            "project": str(self.project.id),
            "id": str(task.id),
            "version": task.version,
            "reason": "Synthetic edit",
            "confirmed": True,
        }
        body.update(data)
        response = self.client.post(
            "/api/workflows",
            body,
            secure=True,
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200, response.content[:300])
        task.refresh_from_db()
        return task

    def _ticket(self, **data):
        body = {
            "action": "new",
            "key": str(uuid4()),
            "title": "Synthetic critical ticket",
            "description": "Synthetic only",
            "priority": "Critical",
            "customer": str(self.customer.pk),
        }
        body.update(data)
        response = self.client.post(
            "/api/service",
            body,
            secure=True,
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200, response.content[:300])
        return response.json()

    def _override(
        self, alert, reason="Synthetic override reason", client=None, **extra
    ):
        body = dict(
            action="override",
            key=alert["key"],
            fingerprint=alert["fingerprint"],
            reason=reason,
            **extra,
        )
        return (client or self.client).post(
            "/api/alerts",
            body,
            secure=True,
            content_type="application/json",
        )

    def test_customer_commitments_share_alert_state(self):
        self._ticket()
        url=f"/api/customers/{self.customer.pk}/intelligence?panel=commitments"
        before=Task.objects.count()
        rows=self.client.get(url,secure=True).json()["items"]
        self.assertEqual(sum(r["title"]=="Synthetic critical ticket" for r in rows),1)
        self.assertEqual(next(r for r in rows if r["title"]=="Waiting action")["party"],"Customer")
        self.assertTrue(next(r for r in rows if r["title"]=="Held action")["held"])
        self.assertEqual(next(r for r in rows if r["title"]=="Overdue action")["timing"],"Overdue")
        self.assertEqual(Task.objects.count(),before)
        alert=next(a for a in self.client.get("/api/overview",secure=True).json()["alerts"]
                   if a["summary"]=="Critical action")
        self.assertEqual(self._override(alert).status_code,200)
        updated=self.client.get(url,secure=True).json()["items"]
        self.assertTrue(next(r for r in updated if r["title"]=="Critical action")["held"])
        self.assertFalse(Task.objects.filter(state="Completed").exists())

    def test_action_center_groups_and_links(self):
        from unittest.mock import patch
        from . import alerts as projection

        with patch.object(projection, "_open_tasks", wraps=projection._open_tasks) as read:
            view = self.client.get("/api/overview", secure=True)
            read.assert_called_once()
        self.assertEqual(view.status_code, 200)
        data = view.json()
        alerts = data["alerts"]
        titles = {row["summary"]: row for row in alerts}
        self.assertIn("Critical action", titles)
        self.assertIn("Overdue action", titles)
        self.assertIn("Held action", titles)
        self.assertNotIn("Waiting action", titles)
        critical = titles["Critical action"]
        self.assertEqual(critical["priority"], "Critical")
        self.assertEqual(critical["lane"], "actionable")
        self.assertIn("Critical priority", critical["urgency"])
        self.assertEqual(
            critical["nextAction"]["url"], "/projects/" + str(self.project.id)
        )
        self.assertEqual(critical["reference"], self.project.code)
        overdue = titles["Overdue action"]
        self.assertIn("Overdue", overdue["urgency"])
        self.assertEqual(overdue["lane"], "actionable")
        held = titles["Held action"]
        self.assertEqual(held["lane"], "blocked")
        self.assertIn("on hold", held["reason"])
        self.assertEqual(held["nextAction"]["url"], "")
        self.assertTrue(held["nextAction"]["blocked"])

        center = data["actionCenter"]
        actionable = [x["summary"] for x in center["actionable"]]
        waiting = [x["summary"] for x in center["waiting"]]
        blocked = [x["summary"] for x in center["blocked"]]
        self.assertIn("Critical action", actionable)
        self.assertIn("Overdue action", actionable)
        self.assertIn("Waiting action", waiting)
        self.assertIn("Held action", blocked)
        waiting_row = next(
            x for x in center["waiting"] if x["summary"] == "Waiting action"
        )
        self.assertEqual(waiting_row["nextAction"]["url"], "")
        self.assertEqual(waiting_row["nextAction"]["blocked"], True)
        self.assertIn("Waiting on Customer", waiting_row["nextAction"]["reason"])
        self.assertEqual(data["alertCount"], len(alerts))
        self.assertEqual(sum(len(center[lane]) for lane in center), 4)

        light = self.client.get("/api/alerts", secure=True)
        self.assertEqual(light.status_code, 200)
        self.assertEqual(light.json()["count"], len(alerts))
        self.assertEqual(
            {row["key"] for row in light.json()["alerts"]},
            {row["key"] for row in alerts},
        )

    def test_administrator_justification(self):
        admin = User.objects.create_superuser("SyntheticAdministrator")
        self.client.force_login(admin)
        alert = self.client.get("/api/alerts", secure=True).json()["alerts"][0]
        self.assertEqual(self._override(alert, reason=" ").status_code, 200)
        entry = AlertOverride.objects.get(alert_key=alert["key"])
        self.assertEqual(entry.actor, admin)
        self.assertEqual(entry.reason, "Action performed by Administrator")

    def test_power_user_receives_business_projection_only(self):
        staff = operator("Staff")
        client = Client()
        client.force_login(staff)
        view = client.get("/api/overview", secure=True)
        self.assertEqual(view.status_code, 200)
        data = view.json()
        self.assertIn("alerts", data)
        self.assertIn("actionCenter", data)
        self.assertIn("alertCount", data)
        self.assertFalse(set(data) & {"database", "build", "version", "mode", "free"})
        self.assertEqual(client.get("/api/alerts", secure=True).status_code, 200)
        alert = data["alerts"][0]
        response = self._override(alert, client=client)
        self.assertEqual(response.status_code, 200, response.content[:300])
        self.assertEqual(AlertOverride.objects.get(alert_key=alert["key"]).actor, staff)

    def test_override_validation_audit_and_source_safety(self):
        task = Task.objects.get(config__title="Overdue action")
        alert = next(
            row
            for row in self.client.get("/api/alerts", secure=True).json()["alerts"]
            if row["sourceId"] == str(task.id)
        )
        self.assertEqual(AlertOverride.objects.count(), 0)
        for body in (
            {
                "action": "override",
                "key": alert["key"],
                "fingerprint": alert["fingerprint"],
                "reason": "   ",
            },
            {
                "action": "override",
                "key": alert["key"],
                "fingerprint": alert["fingerprint"],
                "reason": "x" * 501,
            },
            {
                "action": "override",
                "key": alert["key"],
                "fingerprint": alert["fingerprint"],
                "reason": 123,
            },
            {
                "action": "override",
                "key": "not-a-key",
                "fingerprint": alert["fingerprint"],
                "reason": "Valid",
            },
            {
                "action": "complete",
                "key": alert["key"],
                "fingerprint": alert["fingerprint"],
                "reason": "Valid",
            },
            {
                "action": "override",
                "key": alert["key"],
                "fingerprint": alert["fingerprint"],
                "reason": "Valid",
                "extra": "no",
            },
        ):
            response = self.client.post(
                "/api/alerts", body, secure=True, content_type="application/json"
            )
            self.assertEqual(response.status_code, 400, body)
        self.assertEqual(AlertOverride.objects.count(), 0)
        stale = self._override(dict(alert, fingerprint="0" * 64))
        self.assertEqual(stale.status_code, 409)
        self.assertEqual(AlertOverride.objects.count(), 0)

        reason = "Customer confirmed synthetic hold"
        saved = self._override(alert, reason=reason)
        self.assertEqual(saved.status_code, 200, saved.content[:300])
        rows = saved.json()["alerts"]
        self.assertNotIn(alert["key"], {row["key"] for row in rows})
        self.assertEqual(saved.json()["count"], len(rows))
        override = AlertOverride.objects.get(alert_key=alert["key"])
        self.assertEqual(override.reason, reason)
        self.assertEqual(override.actor, self.owner)
        self.assertEqual(override.source_type, "task")
        self.assertEqual(override.source_id, task.id)
        self.assertEqual(
            self.client.get("/api/overview", secure=True).json()["alertCount"],
            len(rows),
        )

        duplicate = self._override(alert, reason="Another reason")
        self.assertEqual(duplicate.status_code, 409)
        self.assertEqual(AlertOverride.objects.count(), 1)

        audit = Audit.objects.get(source="notifications.notificationlog")
        self.assertEqual(audit.action, "alert.overridden")
        self.assertEqual(audit.actor_id, self.owner.pk)
        self.assertEqual(audit.metadata["alert"], alert["key"])
        self.assertEqual(audit.metadata["source_type"], "task")
        self.assertEqual(audit.metadata["fingerprint"], alert["fingerprint"])
        self.assertNotIn(reason, json.dumps(audit.metadata))
        self.assertFalse(Business.objects.filter(metadata__has_key="reason").exists())
        self.assertFalse(Business.objects.filter(action__icontains="alert").exists())

        task.refresh_from_db()
        logs = Log.objects.count()
        self.assertEqual(task.state, "Ready")
        self.assertIsNone(task.completed)
        self.assertEqual(Log.objects.filter(action="workflow.completed").count(), 0)

        fresh = self._edit(task, deadline=(now() - timedelta(hours=3)).isoformat())
        self.assertEqual(Log.objects.count(), logs + 1)
        returned = self.client.get("/api/alerts", secure=True).json()["alerts"]
        again = next(row for row in returned if row["key"] == alert["key"])
        self.assertNotEqual(again["fingerprint"], alert["fingerprint"])
        self.assertEqual(AlertOverride.objects.count(), 1)

        second = self._override(again, reason="New condition reviewed")
        self.assertEqual(second.status_code, 200, second.content[:300])
        self.assertEqual(AlertOverride.objects.count(), 2)

        self._edit(fresh, state="Completed", reason="Done")
        cleared = self.client.get("/api/alerts", secure=True).json()["alerts"]
        self.assertNotIn(alert["key"], {row["key"] for row in cleared})
        self.assertEqual(AlertOverride.objects.count(), 2)
        verify()

    def test_service_website_restrictions_and_dedupe(self):
        critical = self._ticket()
        view = self.client.get("/api/alerts", secure=True).json()["alerts"]
        service_alert = next(
            row
            for row in view
            if row["sourceType"] == "service" and row["sourceId"] == critical["id"]
        )
        self.assertEqual(service_alert["reference"], critical["code"])
        self.assertEqual(service_alert["lane"], "actionable")
        self.assertEqual(
            service_alert["nextAction"]["url"], "/service/" + critical["id"]
        )

        regular = self._ticket(priority="Standard", title="Synthetic due follow-up")
        response = self.client.post(
            "/api/service",
            {
                "action": "follow",
                "id": regular["id"],
                "version": regular["version"],
                "deadline": (now() - timedelta(hours=2)).isoformat(),
            },
            secure=True,
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200, response.content[:300])
        alerts = self.client.get("/api/alerts", secure=True).json()["alerts"]
        matching = [
            row
            for row in alerts
            if row["sourceType"] == "service" and row["sourceId"] == regular["id"]
        ]
        self.assertEqual(matching, [])
        follow_task = Task.objects.get(service_id=regular["id"])
        task_alerts = [
            row
            for row in alerts
            if row["sourceType"] == "task" and row["sourceId"] == str(follow_task.id)
        ]
        self.assertEqual(len(task_alerts), 1)

        opportunity = Opportunity.objects.create(
            customer=self.customer, name="Synthetic website", stage="Accepted"
        )
        from core.models import InboxStream

        billing = InboxStream.objects.create(provider="inkvoice", account=uuid4())
        signing = InboxStream.objects.create(provider="docuseal", account=uuid4())
        WebsiteGate.objects.create(
            opportunity=opportunity,
            billing=billing,
            signing=signing,
            quote="q-" + uuid4().hex,
            deposit="d-" + uuid4().hex,
            submission="s-" + uuid4().hex,
            binding=b"synthetic",
            state="Awaiting verification",
        )
        alerts = self.client.get("/api/alerts", secure=True).json()["alerts"]
        website = next(
            row
            for row in alerts
            if row["sourceType"] == "website" and row["sourceId"] == str(opportunity.pk)
        )
        self.assertEqual(website["summary"], "Synthetic website")
        self.assertIn(
            f"/customers/{self.customer.pk}?tab=opportunities#{opportunity.pk}",
            website["nextAction"]["url"],
        )

        opportunity.archived = True
        opportunity.save(update_fields=["archived"])
        alerts = self.client.get("/api/alerts", secure=True).json()["alerts"]
        self.assertNotIn(
            str(opportunity.pk),
            {row["sourceId"] for row in alerts if row["sourceType"] == "website"},
        )

        self.customer.status = "Do Not Engage"
        self.customer.save()
        alerts = self.client.get("/api/alerts", secure=True).json()["alerts"]
        restricted = [
            row
            for row in alerts
            if row["sourceId"] == critical["id"] or row["sourceType"] == "task"
        ]
        self.assertGreaterEqual(len(restricted), 2)
        self.assertIn(critical["id"], {row["sourceId"] for row in restricted})
        self.assertIn("task", {row["sourceType"] for row in restricted})
        for row in restricted:
            self.assertEqual(row["lane"], "blocked")
            self.assertIn("Do Not Engage", row["reason"])
            self.assertEqual(row["nextAction"]["url"], "")
            self.assertTrue(row["nextAction"]["blocked"])
        ticket = Record.objects.get(pk=critical["id"])
        self.assertEqual(ticket.status, "New")
        self.assertFalse(ticket.archived)

    def test_history_guards(self):
        alert = self.client.get("/api/alerts", secure=True).json()["alerts"][0]
        self.assertEqual(self._override(alert).status_code, 200)
        override = AlertOverride.objects.get()
        log = NotificationLog.objects.get()
        for action in (
            lambda: AlertOverride.objects.filter(pk=override.pk).update(
                reason="Changed"
            ),
            lambda: AlertOverride.objects.filter(pk=override.pk).delete(),
            lambda: NotificationLog.objects.filter(pk=log.pk).update(action="Changed"),
            lambda: NotificationLog.objects.filter(pk=log.pk).delete(),
        ):
            with self.assertRaises(DatabaseError), transaction.atomic():
                action()
        with self.assertRaises(DatabaseError), transaction.atomic():
            AlertOverride.objects.create(
                alert_key=alert["key"],
                fingerprint=alert["fingerprint"],
                source_type="task",
                source_id=uuid4(),
                actor=self.owner,
                reason="Duplicate",
            )
        verify()
