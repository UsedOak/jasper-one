"""Stage 8.2 chunk 3 notification center checks. Synthetic data only."""

import json
from datetime import timedelta
from uuid import uuid4

from core.models import InboxStream, WebsiteGate
from core.test_accounts import operator
from customers.models import Customer, Opportunity
from django.contrib.auth.models import User
from django.db import DatabaseError, IntegrityError, transaction
from django.test import Client, TestCase
from django.utils.timezone import now
from foundation.ledger import verify
from foundation.models import Audit, Business
from projects.models import Project
from service.models import Record as ServiceRecord
from workflows import engine
from workflows.models import Log, Recipe, Task
from workflows.test_rules import outcome, spec

from .center import emit, reconcile_notifications, restrict_customer
from .models import (
    Notification,
    NotificationLog,
    PushDelivery,
    PushSubscription,
)

SAFE_LEDGER_KEYS = {
    "alert",
    "source_type",
    "source_id",
    "fingerprint",
    "kind",
    "priority",
    "status",
}


class NotificationCenter(TestCase):
    def setUp(self):
        self.owner = operator("Owner")
        self.staff = operator("Staff")
        self.client = Client()
        self.client.force_login(self.owner)
        self.staff_client = Client()
        self.staff_client.force_login(self.staff)
        self.customer = Customer.objects.create(
            name="Synthetic Client", kind="Business", status="Client"
        )
        self.project = Project.objects.create(
            customer=self.customer, name="Synthetic project", kind="Infrastructure"
        )
        Recipe.objects.create(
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
            ),
        )
        body = {
            "action": "record",
            "project": str(self.project.id),
            "reason": "Fixture",
            "confirmed": True,
            "event": "Work requested",
            "domain": False,
            "hosting": False,
            "key": str(uuid4()),
            "occurred": (now() - timedelta(days=2)).isoformat(),
        }
        response = self.client.post(
            "/api/workflows",
            body,
            secure=True,
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200, response.content[:300])
        engine.drain()
        self.critical = Task.objects.get(config__title="Critical action")
        self.overdue = Task.objects.get(config__title="Overdue action")

    def _emit(self, **changes):
        data = {
            "kind": "overdue",
            "priority": "Standard",
            "source_type": "task",
            "source_id": self.overdue.id,
            "subject": "Synthetic overdue action",
            "reference": self.project.code,
            "target": f"/projects/{self.project.id}",
            "source_version": self.overdue.version,
            "dedupe_key": "synthetic:" + uuid4().hex,
            "accounts": [self.owner.account],
            "actor": self.owner,
        }
        data.update(changes)
        return emit(**data)

    def _one(self, **changes):
        created = self._emit(**changes)
        self.assertEqual(len(created), 1)
        return created[0]

    def _post(self, body, client=None, path="notifications"):
        return (client or self.client).post(
            "/api/" + path,
            body,
            secure=True,
            content_type="application/json",
        )

    def _edit(self, task, **data):
        task.refresh_from_db()
        body = {
            "action": "edit",
            "project": str(self.project.id),
            "id": str(task.id),
            "version": task.version,
            "reason": "Synthetic notification edit",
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

    def _subscription(self, label="Synthetic phone", account=None):
        return PushSubscription.objects.create(
            account=account or self.owner.account,
            label=label,
            endpoint=b"https://push.example.test/" + uuid4().hex.encode(),
            endpoint_hash=uuid4().hex * 2,
            p256dh=b"public-key-secret-value",
            auth=b"auth-secret-value",
        )

    def _delivery(self, notification, subscription, status="queued", failure=""):
        values = {
            "notification": notification,
            "subscription": subscription,
            "status": status,
            "failure": failure,
        }
        if status == "sent":
            values["sent_at"] = now()
            values["last_attempt"] = now()
            values["attempts"] = 1
        if status == "failed":
            values["attempts"] = 5
            values["last_attempt"] = now()
        return PushDelivery.objects.create(**values)

    def test_personal_actions_isolation_source_and_audit(self):
        overdue = self._one()
        critical = self._one(
            kind="task_ready",
            priority="Critical",
            source_id=self.critical.id,
            source_version=self.critical.version,
            subject="Synthetic critical ready",
        )
        staff_row = self._one(
            kind="task_ready",
            priority="Standard",
            accounts=[self.staff.account],
            subject="Synthetic staff only",
        )

        summary = self.client.get("/api/notifications/summary", secure=True)
        self.assertEqual(summary.status_code, 200)
        self.assertEqual(summary.json(), {"unread": 2, "open": 2, "urgent": 2})
        staff_summary = self.staff_client.get("/api/notifications/summary", secure=True)
        self.assertEqual(staff_summary.json(), {"unread": 1, "open": 1, "urgent": 0})

        listed = self.client.get("/api/notifications", secure=True)
        self.assertEqual(listed.status_code, 200)
        data = listed.json()
        self.assertEqual(data["view"], "open")
        self.assertEqual(data["total"], 2)
        self.assertEqual(data["page"], 1)
        self.assertEqual(data["pages"], 1)
        self.assertFalse(data["more"])
        self.assertEqual(
            data["counts"],
            {"open": 2, "unread": 2, "all": 2, "resolved": 0, "dismissed": 0},
        )
        subjects = {row["subject"] for row in data["items"]}
        self.assertEqual(
            subjects, {"Synthetic overdue action", "Synthetic critical ready"}
        )
        self.assertNotIn("Synthetic staff only", subjects)
        item = next(
            row for row in data["items"] if row["subject"] == "Synthetic overdue action"
        )
        self.assertEqual(item["kindLabel"], "Overdue")
        self.assertEqual(item["priority"], "Standard")
        self.assertIn("Overdue", item["urgency"])
        self.assertFalse(item["read"])
        self.assertFalse(item["resolved"])
        self.assertEqual(item["delivery"]["summary"], "In-app only")
        self.assertEqual(item["delivery"]["devices"], [])
        self.assertEqual(
            item["nextAction"],
            {
                "label": "Complete action",
                "url": "/projects/" + str(self.project.id),
                "blocked": False,
                "reason": "",
            },
        )
        critical_item = next(
            row for row in data["items"] if row["subject"] == "Synthetic critical ready"
        )
        self.assertIn("Critical priority", critical_item["urgency"])
        self.assertNotIn("body", json.dumps(data).lower())

        focused = self.client.get(
            "/api/notifications", {"focus": str(overdue.pk)}, secure=True
        )
        self.assertEqual(focused.status_code, 200, focused.content[:240])
        self.assertEqual(focused.json()["total"], 1)
        self.assertEqual(focused.json()["items"][0]["id"], str(overdue.pk))
        foreign_focus = self.staff_client.get(
            "/api/notifications", {"focus": str(overdue.pk)}, secure=True
        ).json()
        self.assertEqual(foreign_focus["total"], 0)
        self.assertEqual(foreign_focus["items"], [])
        self.assertEqual(
            self.client.get(
                "/api/notifications", {"focus": "not-a-key"}, secure=True
            ).status_code,
            400,
        )

        staff_list = self.staff_client.get("/api/notifications", secure=True).json()
        self.assertEqual(staff_list["total"], 1)
        self.assertEqual(staff_list["items"][0]["subject"], "Synthetic staff only")
        self.assertEqual(staff_list["counts"]["unread"], 1)

        # Another account, including an administrator, cannot act on foreign rows.
        foreign_read = self._post(
            {"action": "read", "id": str(staff_row.pk), "version": 1}
        )
        self.assertEqual(foreign_read.status_code, 404)
        foreign_dismiss = self._post(
            {"action": "dismiss", "id": str(staff_row.pk), "version": 1}
        )
        self.assertEqual(foreign_dismiss.status_code, 404)
        self.assertEqual(
            self._post(
                {"action": "read", "id": str(overdue.pk), "version": 1},
                client=self.staff_client,
            ).status_code,
            404,
        )
        staff_row.refresh_from_db()
        self.assertIsNone(staff_row.read_at)

        for body in (
            {},
            {"action": "resolve", "id": str(overdue.pk), "version": 1},
            {"action": "read"},
            {"action": "read", "id": str(overdue.pk)},
            {"action": "read", "id": str(overdue.pk), "version": True},
            {"action": "read", "id": str(overdue.pk), "version": "1"},
            {"action": "read", "id": str(overdue.pk), "version": 0},
            {"action": "read", "id": "not-a-key", "version": 1},
            {"action": "read", "id": str(overdue.pk), "version": 1, "extra": 1},
            {"action": "read_all", "version": 1},
            {"action": "read_all", "extra": True},
        ):
            response = self._post(body)
            self.assertEqual(response.status_code, 400, body)
        self.assertEqual(
            self._post(
                {"action": "read", "id": str(overdue.pk), "version": 99}
            ).status_code,
            409,
        )

        overdue.refresh_from_db()
        task_before = Task.objects.get(pk=self.overdue.pk)
        logs_before = Log.objects.count()
        business_before = Business.objects.count()
        read = self._post({"action": "read", "id": str(overdue.pk), "version": 1})
        self.assertEqual(read.status_code, 200, read.content[:300])
        read_body = read.json()
        self.assertTrue(read_body["read"])
        self.assertTrue(read_body["readAt"])
        self.assertFalse(read_body["resolved"])
        self.assertEqual(read_body["version"], 2)
        self.assertEqual(read_body["nextAction"]["url"], item["nextAction"]["url"])
        self.assertIsNone(read_body["resolvedAt"])
        self.assertEqual(Task.objects.get(pk=self.overdue.pk).state, task_before.state)
        self.assertEqual(
            Task.objects.get(pk=self.overdue.pk).version, task_before.version
        )
        self.assertEqual(
            Task.objects.get(pk=self.overdue.pk).deadline, task_before.deadline
        )
        self.assertEqual(Log.objects.count(), logs_before)
        self.assertEqual(Business.objects.count(), business_before)

        read_log = NotificationLog.objects.get(action="notification.read")
        self.assertEqual(
            set(read_log.metadata),
            {"kind", "priority", "status", "source_type", "source_id"},
        )
        self.assertEqual(read_log.metadata["status"], "read")
        audit = Audit.objects.get(
            source="notifications.notificationlog", action="notification.read"
        )
        self.assertEqual(audit.actor_id, self.owner.pk)
        self.assertTrue(set(audit.metadata) <= SAFE_LEDGER_KEYS)
        self.assertNotIn("Synthetic overdue action", json.dumps(audit.metadata))
        self.assertNotIn(self.project.code, json.dumps(audit.metadata))
        self.assertFalse(
            Business.objects.filter(action__icontains="notification").exists()
        )

        dismissed = self._post(
            {"action": "dismiss", "id": str(overdue.pk), "version": 2}
        )
        self.assertEqual(dismissed.status_code, 200)
        dismissed_body = dismissed.json()
        self.assertTrue(dismissed_body["dismissed"])
        self.assertFalse(dismissed_body["resolved"])
        self.assertEqual(dismissed_body["version"], 3)
        self.assertIsNone(dismissed_body["resolvedAt"])
        self.assertEqual(
            self.client.get("/api/notifications", secure=True).json()["total"], 1
        )
        dismissed_view = self.client.get(
            "/api/notifications?view=dismissed", secure=True
        ).json()
        self.assertEqual(dismissed_view["total"], 1)
        self.assertEqual(dismissed_view["items"][0]["id"], str(overdue.pk))
        self.assertTrue(dismissed_view["items"][0]["dismissed"])
        self.assertFalse(dismissed_view["items"][0]["resolved"])

        stale_restore = self._post(
            {"action": "restore", "id": str(overdue.pk), "version": 2}
        )
        self.assertEqual(stale_restore.status_code, 409)
        restored = self._post(
            {"action": "restore", "id": str(overdue.pk), "version": 3}
        )
        self.assertEqual(restored.status_code, 200)
        self.assertFalse(restored.json()["dismissed"])
        self.assertIsNone(restored.json()["dismissedAt"])
        self.assertEqual(restored.json()["version"], 4)
        self.assertEqual(
            self.client.get("/api/notifications", secure=True).json()["total"], 2
        )

        read_all = self._post({"action": "read_all"})
        self.assertEqual(read_all.status_code, 200)
        self.assertEqual(read_all.json()["updated"], 1)
        self.assertEqual(read_all.json()["summary"]["unread"], 0)
        self.assertEqual(read_all.json()["summary"]["open"], 2)
        self.assertEqual(
            self.client.get("/api/notifications/summary", secure=True).json()["unread"],
            0,
        )
        self.assertEqual(
            self.staff_client.get("/api/notifications/summary", secure=True).json()[
                "unread"
            ],
            1,
        )
        staff_row.refresh_from_db()
        self.assertIsNone(staff_row.read_at)
        critical.refresh_from_db()
        self.assertTrue(critical.read_at)
        overdue.refresh_from_db()
        self.assertIsNone(overdue.resolved_at)
        self.assertEqual(overdue.resolution, "")
        self.assertIsNone(staff_row.resolved_at)

        fields = {field.name for field in Notification._meta.get_fields()}
        self.assertFalse(
            fields & {"body", "notes", "description", "email", "payload", "endpoint"}
        )
        verify()

    def test_delivery_cancel_and_safe_summary(self):
        notification = self._one(subject="Synthetic delivery status")
        phone = self._subscription("Synthetic phone")
        laptop = self._subscription("Synthetic laptop")
        tablet = self._subscription("Synthetic tablet")
        queued = self._delivery(notification, phone, "queued")
        sent = self._delivery(notification, laptop, "sent")
        failed = self._delivery(notification, tablet, "failed", "network")

        data = self.client.get("/api/notifications", secure=True).json()
        row = next(item for item in data["items"] if item["id"] == str(notification.pk))
        self.assertEqual(
            row["delivery"]["summary"],
            "Sent to 1 device · Queued on 1 device · Failed on 1 device",
        )
        devices = {device["label"]: device for device in row["delivery"]["devices"]}
        self.assertEqual(devices["Synthetic phone"]["statusLabel"], "Queued")
        self.assertEqual(devices["Synthetic laptop"]["statusLabel"], "Sent")
        self.assertIn("does not prove", devices["Synthetic laptop"]["guidance"])
        self.assertEqual(devices["Synthetic tablet"]["statusLabel"], "Failed")
        self.assertEqual(devices["Synthetic tablet"]["failureLabel"], "Network error")
        self.assertIn("connection failed", devices["Synthetic tablet"]["guidance"])
        content = self.client.get("/api/notifications", secure=True).content
        self.assertNotIn(b"push.example.test", content)
        self.assertNotIn(b"public-key-secret-value", content)
        self.assertNotIn(b"auth-secret-value", content)

        dismissed = self._post(
            {
                "action": "dismiss",
                "id": str(notification.pk),
                "version": 1,
            }
        )
        self.assertEqual(dismissed.status_code, 200)
        self.assertTrue(dismissed.json()["dismissed"])
        queued.refresh_from_db()
        sent.refresh_from_db()
        failed.refresh_from_db()
        self.assertEqual(queued.status, "cancelled")
        self.assertEqual(sent.status, "sent")
        self.assertEqual(failed.status, "failed")
        self.assertIn(
            "Cancelled on 1 device",
            dismissed.json()["delivery"]["summary"],
        )
        self.assertNotIn("Queued on", dismissed.json()["delivery"]["summary"])
        self.assertNotIn(b"push.example.test", dismissed.content)

        second = self._one(subject="Synthetic read all delivery")
        read_queued = self._delivery(second, phone, "queued")
        read_all = self._post({"action": "read_all"})
        self.assertEqual(read_all.status_code, 200)
        read_queued.refresh_from_db()
        self.assertEqual(read_queued.status, "cancelled")

    def test_search_filter_pagination_and_validation(self):
        first = self._one(
            kind="task_ready",
            priority="Critical",
            subject="Synthetic critical ready",
            reference="PRJ-SEARCH-1",
            source_id=self.critical.id,
            source_version=self.critical.version,
        )
        rows = [first]
        for index in range(2, 27):
            rows.append(
                self._one(
                    kind="reminder",
                    priority="High" if index == 2 else "Standard",
                    subject=f"Synthetic queue item {index:02d}",
                    reference=self.project.code,
                )
            )
        Notification.objects.filter(pk__in=[row.pk for row in rows[1:]]).update(
            read_at=now()
        )
        resolved = self._one(
            kind="reminder",
            subject="Synthetic resolved record",
            reference="PRJ-RESOLVED",
        )
        Notification.objects.filter(pk=resolved.pk).update(
            resolved_at=now(), resolution="source_closed", version=2
        )
        dismissed = self._one(
            kind="reminder",
            subject="Synthetic dismissed note",
            reference="PRJ-DISMISSED",
        )
        Notification.objects.filter(pk=dismissed.pk).update(
            dismissed_at=now(), version=2
        )
        both = self._one(
            kind="reminder",
            subject="Synthetic dismissed resolved",
            reference="PRJ-BOTH",
        )
        Notification.objects.filter(pk=both.pk).update(
            dismissed_at=now(),
            resolved_at=now(),
            resolution="source_closed",
            version=3,
        )

        page = self.client.get("/api/notifications", secure=True).json()
        self.assertEqual(page["total"], 26)
        self.assertEqual(page["pages"], 2)
        self.assertEqual(page["page"], 1)
        self.assertTrue(page["more"])
        self.assertEqual(len(page["items"]), 24)
        self.assertEqual(
            page["counts"],
            {"open": 26, "unread": 1, "all": 29, "resolved": 2, "dismissed": 1},
        )
        second_page = self.client.get("/api/notifications?page=2", secure=True).json()
        self.assertEqual(second_page["page"], 2)
        self.assertEqual(len(second_page["items"]), 2)
        self.assertEqual(second_page["total"], 26)
        self.assertFalse(second_page["more"])
        beyond = self.client.get("/api/notifications?page=99", secure=True).json()
        self.assertEqual(beyond["page"], 99)
        self.assertEqual(beyond["items"], [])
        self.assertEqual(beyond["pages"], 2)
        self.assertFalse(beyond["more"])

        unread = self.client.get("/api/notifications?view=unread", secure=True).json()
        self.assertEqual(unread["total"], 1)
        self.assertEqual(unread["items"][0]["id"], str(first.pk))
        resolved_view = self.client.get(
            "/api/notifications?view=resolved", secure=True
        ).json()
        self.assertEqual(resolved_view["total"], 2)
        self.assertEqual(
            {row["subject"] for row in resolved_view["items"]},
            {"Synthetic resolved record", "Synthetic dismissed resolved"},
        )
        both_item = next(
            row
            for row in resolved_view["items"]
            if row["subject"] == "Synthetic dismissed resolved"
        )
        self.assertTrue(both_item["dismissed"])
        self.assertTrue(both_item["resolved"])
        self.assertEqual(both_item["resolutionLabel"], "Source closed")
        dismissed_view = self.client.get(
            "/api/notifications?view=dismissed", secure=True
        ).json()
        self.assertEqual(dismissed_view["total"], 1)
        self.assertEqual(
            dismissed_view["items"][0]["subject"], "Synthetic dismissed note"
        )
        all_view = self.client.get("/api/notifications?view=all", secure=True).json()
        self.assertEqual(all_view["total"], 29)
        self.assertEqual(len(all_view["items"]), 24)
        self.assertTrue(all_view["more"])

        def search(query):
            return self.client.get("/api/notifications?" + query, secure=True)

        self.assertEqual(search("q=critical").json()["total"], 1)
        self.assertEqual(search("q=CRITICAL").json()["total"], 1)
        self.assertEqual(search("q=PRJ-SEARCH-1").json()["total"], 1)
        self.assertEqual(search("q=Reminder").json()["total"], 25)
        high = search("q=High").json()
        self.assertEqual(high["total"], 1)
        self.assertEqual(high["items"][0]["priority"], "High")
        self.assertEqual(search("q=queue+item+25").json()["total"], 1)
        self.assertEqual(search("q=Synthetic&view=resolved").json()["total"], 2)
        self.assertEqual(search("q=dismissed&view=all").json()["total"], 2)
        self.assertEqual(search("priority=High").json()["total"], 1)
        self.assertEqual(search("kind=task_ready").json()["total"], 1)
        self.assertEqual(search("kind=reminder&priority=Standard").json()["total"], 24)
        combined = search("q=queue&priority=High").json()
        self.assertEqual(combined["total"], 1)
        self.assertEqual(combined["items"][0]["reference"], self.project.code)

        for query in (
            "q=" + "x" * 161,
            "unknown=1",
            "view=closed",
            "priority=Urgent",
            "kind=email",
            "page=0",
            "page=abc",
            "page=9999999",
            "priority=High&priority=Standard",
        ):
            self.assertEqual(search(query).status_code, 400, query)

        staff_list = self.staff_client.get(
            "/api/notifications?q=critical", secure=True
        ).json()
        self.assertEqual(staff_list["total"], 0)
        self.assertEqual(staff_list["items"], [])
        self.assertEqual(staff_list["counts"]["all"], 0)
        self.assertEqual(
            self.client.get("/api/notifications/summary", secure=True).json(),
            {"unread": 1, "open": 26, "urgent": 1},
        )

    def test_source_resolution_restrictions_and_reconcile(self):
        deadline_row = self._one(
            kind="overdue",
            subject="Synthetic deadline notice",
            target=f"/projects/{self.project.id}",
        )
        subscription = self._subscription()
        queued = self._delivery(deadline_row, subscription, "queued")
        edited = self._edit(
            self.overdue,
            deadline=(now() + timedelta(days=3)).isoformat(),
        )
        deadline_row.refresh_from_db()
        self.assertEqual(deadline_row.resolution, "deadline_changed")
        self.assertIsNotNone(deadline_row.resolved_at)
        self.assertEqual(deadline_row.version, 2)
        queued.refresh_from_db()
        self.assertEqual(queued.status, "cancelled")
        self.assertEqual(edited.state, "Ready")
        self.assertGreater(edited.deadline, now())
        resolved_view = self.client.get(
            "/api/notifications?view=resolved&q=deadline+notice", secure=True
        ).json()
        self.assertEqual(resolved_view["total"], 1)
        resolved_item = resolved_view["items"][0]
        self.assertTrue(resolved_item["resolved"])
        self.assertEqual(resolved_item["resolutionLabel"], "Deadline changed")
        self.assertEqual(resolved_item["nextAction"]["url"], "")
        self.assertTrue(resolved_item["nextAction"]["blocked"])
        resolved_log = NotificationLog.objects.filter(
            action="notification.resolved",
            metadata__status="deadline_changed",
        ).get()
        self.assertEqual(resolved_log.subject, deadline_row.pk)

        ready_row = self._one(
            kind="task_ready",
            source_id=self.critical.id,
            source_version=self.critical.version,
            subject="Synthetic ready action",
        )
        before_ready = self.critical.version
        completed = self._edit(self.critical, state="Completed")
        self.assertEqual(completed.state, "Completed")
        ready_row.refresh_from_db()
        self.assertEqual(ready_row.resolution, "source_closed")
        self.assertIsNotNone(ready_row.resolved_at)
        self.assertNotEqual(completed.version, before_ready)

        ticket = self._ticket(title="Synthetic service center ticket")
        service_row = self._one(
            source_type="service",
            source_id=ticket["id"],
            kind="service_followup",
            subject=ticket["title"],
            reference=ticket["code"],
            target="/service/" + ticket["id"],
            source_version=ticket["version"],
        )
        listed = self.client.get(
            "/api/notifications?q=Synthetic+service+center+ticket", secure=True
        ).json()
        self.assertEqual(listed["total"], 1)
        self.assertEqual(
            listed["items"][0]["nextAction"]["url"], "/service/" + ticket["id"]
        )
        resolved = self.client.post(
            "/api/service",
            {
                "action": "status",
                "id": ticket["id"],
                "version": ticket["version"],
                "status": "Resolved",
                "reason": "Synthetic resolution",
            },
            secure=True,
            content_type="application/json",
        )
        self.assertEqual(resolved.status_code, 200, resolved.content[:300])
        service_row.refresh_from_db()
        self.assertEqual(service_row.resolution, "source_closed")
        self.assertIsNotNone(service_row.resolved_at)
        self.assertEqual(ServiceRecord.objects.get(pk=ticket["id"]).status, "Resolved")

        ticket2 = self._ticket(title="Synthetic cancelled ticket")
        cancel_row = self._one(
            source_type="service",
            source_id=ticket2["id"],
            kind="service_followup",
            subject=ticket2["title"],
            reference=ticket2["code"],
            target="/service/" + ticket2["id"],
            source_version=ticket2["version"],
        )
        cancelled = self.client.post(
            "/api/service",
            {
                "action": "status",
                "id": ticket2["id"],
                "version": ticket2["version"],
                "status": "Cancelled",
                "reason": "Synthetic cancellation",
            },
            secure=True,
            content_type="application/json",
        )
        self.assertEqual(cancelled.status_code, 200, cancelled.content[:300])
        cancel_row.refresh_from_db()
        self.assertEqual(cancel_row.resolution, "source_cancelled")

        ticket3 = self._ticket(title="Synthetic restricted ticket")
        restricted_service = self._one(
            source_type="service",
            source_id=ticket3["id"],
            kind="service_followup",
            subject=ticket3["title"],
            reference=ticket3["code"],
            target="/service/" + ticket3["id"],
            source_version=ticket3["version"],
        )
        restricted_task = self._one(
            kind="task_ready",
            source_id=self.overdue.id,
            source_version=self.overdue.version,
            subject="Synthetic restricted task",
        )
        before_ticket = ServiceRecord.objects.get(pk=ticket3["id"])
        self.customer.refresh_from_db()
        restricted = self.client.patch(
            f"/api/customers/{self.customer.pk}",
            {
                "data": {"status": "Do Not Engage"},
                "reason": "Synthetic restriction",
                "version": self.customer.version,
            },
            secure=True,
            content_type="application/json",
        )
        self.assertEqual(restricted.status_code, 200, restricted.content[:300])
        restricted_service.refresh_from_db()
        restricted_task.refresh_from_db()
        self.assertEqual(restricted_service.resolution, "restricted")
        self.assertEqual(restricted_task.resolution, "restricted")
        after_ticket = ServiceRecord.objects.get(pk=ticket3["id"])
        self.assertEqual(after_ticket.status, before_ticket.status)
        self.assertEqual(after_ticket.version, before_ticket.version)
        self.assertFalse(after_ticket.archived)
        self.assertEqual(restricted_service.version, 2)

        archive_customer = Customer.objects.create(
            name="Synthetic Archive Client", kind="Business", status="Client"
        )
        archived_ticket = self._ticket(
            customer=str(archive_customer.pk),
            title="Synthetic archived source ticket",
        )
        archived_row = self._one(
            source_type="service",
            source_id=archived_ticket["id"],
            kind="service_followup",
            subject=archived_ticket["title"],
            reference=archived_ticket["code"],
            target="/service/" + archived_ticket["id"],
            source_version=archived_ticket["version"],
        )
        ServiceRecord.objects.filter(pk=archived_ticket["id"]).update(
            archived=True, version=archived_ticket["version"] + 1
        )
        before_archive = ServiceRecord.objects.get(pk=archived_ticket["id"])
        hidden = self.client.get(
            "/api/notifications?q=Synthetic+archived+source+ticket", secure=True
        ).json()
        self.assertEqual(hidden["total"], 1)
        hidden_item = hidden["items"][0]
        self.assertFalse(hidden_item["resolved"])
        self.assertEqual(hidden_item["nextAction"]["url"], "")
        self.assertTrue(hidden_item["nextAction"]["blocked"])
        self.assertEqual(
            hidden_item["nextAction"]["reason"],
            "The service record is archived.",
        )
        archived_row.refresh_from_db()
        self.assertIsNone(archived_row.resolved_at)
        self.assertEqual(
            ServiceRecord.objects.get(pk=archived_ticket["id"]).version,
            before_archive.version,
        )

        direct_customer = Customer.objects.create(
            name="Synthetic Direct Restriction", kind="Business", status="Client"
        )
        direct_ticket = self._ticket(
            customer=str(direct_customer.pk),
            title="Synthetic direct restriction ticket",
        )
        direct_row = self._one(
            source_type="service",
            source_id=direct_ticket["id"],
            kind="service_followup",
            subject=direct_ticket["title"],
            reference=direct_ticket["code"],
            target="/service/" + direct_ticket["id"],
            source_version=direct_ticket["version"],
        )
        Customer.objects.filter(pk=direct_customer.pk).update(status="Do Not Engage")
        blocked = self.client.get(
            "/api/notifications?q=Synthetic+direct+restriction+ticket",
            secure=True,
        ).json()
        self.assertEqual(blocked["total"], 1)
        blocked_item = blocked["items"][0]
        self.assertFalse(blocked_item["resolved"])
        self.assertEqual(blocked_item["nextAction"]["url"], "")
        self.assertIn("Do Not Engage", blocked_item["nextAction"]["reason"])
        direct_row.refresh_from_db()
        self.assertIsNone(direct_row.resolved_at)

        opportunity = Opportunity.objects.create(
            customer=archive_customer,
            name="Synthetic website center",
            stage="Accepted",
        )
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
        website_row = self._one(
            source_type="website",
            source_id=opportunity.pk,
            kind="task_ready",
            priority="Standard",
            subject="Synthetic website center",
            reference="Website verification",
            target=(
                f"/customers/{archive_customer.pk}?tab=opportunities#{opportunity.pk}"
            ),
        )
        website = self.client.get(
            "/api/notifications?q=Synthetic+website+center", secure=True
        ).json()
        self.assertEqual(
            website["items"][0]["nextAction"]["url"],
            f"/customers/{archive_customer.pk}?tab=opportunities#{opportunity.pk}",
        )
        Opportunity.objects.filter(pk=opportunity.pk).update(archived=True)
        cleared = self.client.get(
            "/api/notifications?q=Synthetic+website+center", secure=True
        ).json()
        self.assertEqual(cleared["items"][0]["nextAction"]["url"], "")
        self.assertFalse(cleared["items"][0]["resolved"])
        website_row.refresh_from_db()
        self.assertIsNone(website_row.resolved_at)

        changed = reconcile_notifications(actor=self.owner)
        self.assertGreaterEqual(changed.get("condition_cleared", 0), 2)
        self.assertGreaterEqual(changed.get("restricted", 0), 1)
        for row, code in (
            (archived_row, "condition_cleared"),
            (direct_row, "restricted"),
            (website_row, "condition_cleared"),
        ):
            row.refresh_from_db()
            self.assertEqual(row.resolution, code)
            self.assertIsNotNone(row.resolved_at)
        self.assertFalse(
            Notification.objects.filter(
                pk__in=[archived_row.pk, direct_row.pk, website_row.pk],
                resolved_at__isnull=True,
            ).exists()
        )
        reconcile_again = reconcile_notifications(actor=self.owner)
        self.assertEqual(reconcile_again, {})
        verify()

    def test_emit_validation_dedupe_recipients_constraints_and_ledger(self):
        base = {
            "kind": "task_ready",
            "priority": "High",
            "source_type": "task",
            "source_id": self.overdue.id,
            "subject": "Synthetic safe subject",
            "reference": self.project.code,
            "target": f"/projects/{self.project.id}",
            "source_version": self.overdue.version,
            "dedupe_key": "valid:" + uuid4().hex,
            "actor": self.owner,
        }

        def invalid(**changes):
            with self.assertRaises(ValueError):
                emit(**{**base, "dedupe_key": "bad:" + uuid4().hex, **changes})

        invalid(kind="bogus")
        invalid(priority="Urgent")
        invalid(source_type="email")
        invalid(source_id="not-a-key")
        invalid(subject="")
        invalid(subject="   ")
        invalid(subject="x" * 161)
        invalid(subject="bad\x00subject")
        invalid(subject=123)
        invalid(reference="x" * 33)
        invalid(reference="bad\x00ref")
        invalid(target="")
        invalid(target="https://evil.test/x")
        invalid(target="//evil.test/x")
        invalid(target="bad\x00path")
        invalid(target="x" * 201)
        invalid(source_version=0)
        invalid(source_version=True)
        invalid(dedupe_key="")
        invalid(dedupe_key="x" * 241)
        invalid(accounts=["not-an-account"])
        self.assertEqual(Notification.objects.count(), 0)

        created = emit(**base, accounts=[self.owner.account, self.staff.account])
        self.assertEqual(len(created), 2)
        self.assertEqual(
            set(Notification.objects.values_list("account_id", flat=True)),
            {self.owner.account.pk, self.staff.account.pk},
        )
        duplicate = emit(**{**base, "subject": "Changed subject"})
        self.assertEqual(duplicate, [])
        self.assertEqual(Notification.objects.count(), 2)
        self.assertEqual(
            Notification.objects.get(account=self.owner.account).subject,
            "Synthetic safe subject",
        )

        required = operator("Required")
        required.account.required = True
        required.account.save(update_fields=["required"])
        inactive = operator("Inactive")
        User.objects.filter(pk=inactive.pk).update(is_active=False)
        retired = operator("Retired")
        User.objects.filter(pk=retired.pk).update(is_active=False)
        retired.account.refresh_from_db()
        retired.account.retired = True
        retired.account.save(update_fields=["retired"])
        automatic = emit(**{**base, "dedupe_key": "auto:" + uuid4().hex})
        self.assertEqual(
            {row.account_id for row in automatic},
            {self.owner.account.pk, self.staff.account.pk},
        )
        for account in (required.account, inactive.account, retired.account):
            self.assertFalse(
                Notification.objects.filter(
                    account=account, dedupe_key=base["dedupe_key"]
                ).exists()
            )
        targeted = emit(
            **{**base, "dedupe_key": "target:" + uuid4().hex},
            accounts=[required.account, inactive.account, retired.account],
        )
        self.assertEqual(targeted, [])
        only_staff = emit(
            **{**base, "dedupe_key": "staff:" + uuid4().hex},
            accounts=[self.staff.account],
        )
        self.assertEqual(
            {row.account_id for row in only_staff}, {self.staff.account.pk}
        )

        owner_row = Notification.objects.get(
            account=self.owner.account, dedupe_key=base["dedupe_key"]
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            Notification.objects.create(
                account=self.owner.account,
                dedupe_key=base["dedupe_key"],
                kind="task_ready",
                priority="High",
                source_type="task",
                source_id=self.overdue.id,
                subject="Duplicate",
                target=f"/projects/{self.project.id}",
            )
        with self.assertRaises(DatabaseError), transaction.atomic():
            Notification.objects.filter(pk=owner_row.pk).update(kind="bogus")
        with self.assertRaises(DatabaseError), transaction.atomic():
            Notification.objects.filter(pk=owner_row.pk).update(
                resolved_at=now(), resolution=""
            )

        subscription = self._subscription("Synthetic phone")
        with self.assertRaises(IntegrityError), transaction.atomic():
            PushSubscription.objects.create(
                account=self.staff.account,
                label="Duplicate endpoint",
                endpoint=b"other",
                endpoint_hash=subscription.endpoint_hash,
                p256dh=b"key",
                auth=b"auth",
            )
        PushSubscription.objects.filter(pk=subscription.pk).update(
            disabled_at=now(), failure="expired"
        )
        replacement = PushSubscription.objects.create(
            account=self.staff.account,
            label="Replacement endpoint",
            endpoint=b"replacement",
            endpoint_hash=subscription.endpoint_hash,
            p256dh=b"key",
            auth=b"auth",
        )
        self.assertNotEqual(replacement.pk, subscription.pk)
        delivery = PushDelivery.objects.create(
            notification=owner_row, subscription=replacement, status="queued"
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            PushDelivery.objects.create(
                notification=owner_row, subscription=replacement, status="queued"
            )
        self.assertEqual(delivery.status, "queued")

        log_rows = list(NotificationLog.objects.all())
        self.assertGreaterEqual(len(log_rows), 1)
        for row in log_rows:
            self.assertTrue(set(row.metadata) <= SAFE_LEDGER_KEYS)
            self.assertNotIn("Synthetic safe subject", json.dumps(row.metadata))
            self.assertNotIn(self.project.code, json.dumps(row.metadata))
        audit_rows = Audit.objects.filter(source="notifications.notificationlog")
        self.assertTrue(audit_rows.exists())
        for audit in audit_rows:
            self.assertTrue(set(audit.metadata) <= SAFE_LEDGER_KEYS)
            self.assertNotIn("Synthetic safe subject", json.dumps(audit.metadata))
        self.assertFalse(
            Business.objects.filter(action__icontains="notification").exists()
        )
        for action in (
            lambda: NotificationLog.objects.filter(pk=log_rows[0].pk).update(
                action="Changed"
            ),
            lambda: NotificationLog.objects.filter(pk=log_rows[0].pk).delete(),
        ):
            with self.assertRaises(DatabaseError), transaction.atomic():
                action()
        verify()

        # Explicit customer restriction hook also resolves open rows.
        row_for_hook = self._one(
            subject="Synthetic hook restricted",
            kind="task_ready",
            source_id=self.overdue.id,
            source_version=self.overdue.version,
        )
        restrict_customer(self.customer, actor=self.owner)
        row_for_hook.refresh_from_db()
        self.assertEqual(row_for_hook.resolution, "restricted")
        self.assertIsNotNone(row_for_hook.resolved_at)
        verify()
