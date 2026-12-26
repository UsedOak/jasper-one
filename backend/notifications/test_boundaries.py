from copy import copy
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from core.test_accounts import operator
from credentials.models import Entry
from customers.models import Customer
from django.http import QueryDict
from django.test import TestCase
from django.utils.timezone import now
from service import models
from service import operations as ops
from service.models import Record
from workflows import tests as w
from workflows.models import Task

from notifications import alerts, center, schedule
from notifications.models import Notification


class Queue(TestCase):
    setUp = w.Workflow.setUp
    call = w.Workflow.call

    def test_due(self):
        self.call(
            "save",
            spec=w.spec(
                w.outcome(
                    "Escalate",
                    unit="Hours",
                    amount=1,
                    anchor="Event",
                    escalation={"unit": "Hours", "amount": 1, "anchor": "Deadline"},
                )
            ),
            version=0,
        )
        self.call(
            "record",
            event="Work requested",
            domain=False,
            hosting=False,
            key=str(uuid4()),
            occurred=(now() - timedelta(hours=3)).isoformat(),
        )
        t = Task.objects.get(config__title="Escalate")
        for i in range(25):
            a = copy(t)
            a.id = uuid4()
            a.slot = "first" + str(i)
            a.config = dict(t.config, escalation=None)
            a.deadline = t.deadline - timedelta(hours=1)
            a.save(force_insert=True)
        for _ in range(3):
            w.e.drain()
        t.refresh_from_db()
        self.assertIsNotNone(t.escalated)
        Task.objects.exclude(id=t.pk).update(state="Completed")
        w.e.drain()
        t.refresh_from_db()
        self.assertEqual(
            w.Log.objects.filter(subject=t.pk, action="workflow.escalated").count(), 1
        )
        self.assertIsNotNone(t.escalated)


class Boundary(TestCase):
    def test_caps(self):
        actor = operator("Operator")
        c = Customer.objects.create(name="Example", kind="Business", status="Client")
        Record.objects.bulk_create(
            [
                Record(
                    customer=c,
                    kind="ticket",
                    number=i + 1,
                    reference=f"TKT-{i + 1:06d}",
                    title="Synthetic",
                    source="Manual",
                    status="New",
                    priority="Critical",
                    intent=str(uuid4()),
                )
                for i in range(121)
            ]
        )
        self.assertEqual(len(alerts._service_alerts()), 121)
        Entry.objects.bulk_create(
            [
                Entry(
                    customer=c,
                    actor=actor,
                    expiry=now().date() + timedelta(days=1),
                    sealed=b"",
                )
                for _ in range(501)
            ]
        )
        with patch("notifications.schedule.emit") as emit:
            for _ in range(2):
                schedule._schedule_credentials([actor], now())
            self.assertEqual(
                len({c.kwargs["source_id"] for c in emit.call_args_list}), 501
            )


class Tasks(TestCase):
    setUp = w.Workflow.setUp
    call = w.Workflow.call

    def test_fair(self):
        operator("QueueTester")
        self.call(
            "save",
            spec=w.spec(
                w.outcome(
                    "Deadline", unit="Hours", amount=1, anchor="Event", notify=True
                )
            ),
            version=0,
        )
        self.call(
            "record",
            event="Work requested",
            domain=False,
            hosting=False,
            key=str(uuid4()),
            occurred=now().isoformat(),
        )
        t = Task.objects.get(config__title="Deadline")
        rows = []
        for i in range(500):
            a = copy(t)
            a.id = uuid4()
            a.slot = "first" + str(i)
            a.config = dict(t.config, notify=False)
            a.deadline = t.deadline - timedelta(minutes=5)
            rows.append(a)
        Task.objects.bulk_create(rows)
        with patch("notifications.schedule._schedule_account") as observe:
            for i in range(3):
                schedule.run_notification_pass()
            self.assertTrue(observe.called)


class Scope(TestCase):
    setUp = w.Workflow.setUp
    call = w.Workflow.call

    def test_scope(self):
        def rule(name):
            return w.spec(
                w.outcome(
                    name,
                    unit="Hours",
                    amount=1,
                    anchor="Event",
                    escalation={"unit": "Hours", "amount": 1, "anchor": "Deadline"},
                )
            )

        cfg = rule("Pinned")
        saved = self.call("save", spec=cfg, version=0)
        self.call(
            "record",
            event="Work requested",
            domain=False,
            hosting=False,
            key=str(uuid4()),
            occurred=now().isoformat(),
        )
        cfg["name"] = "Revision"
        self.call("save", spec=cfg, version=1, series=str(saved["series"]))
        service = dict(
            rule("Service"), module="Service", trigger="Ticket created", name="Intake"
        )
        self.call("save", spec=service, version=0)
        row = Record.objects.create(
            customer=self.c,
            kind="ticket",
            number=1,
            reference="TKT-000001",
            title="Synthetic",
            source="Manual",
            status="New",
            priority="Critical",
            intent=str(uuid4()),
        )
        event = models.Event.objects.create(
            record=row,
            customer=self.c,
            actor=self.actor,
            action="ticket_created",
            version=1,
            snapshot={},
        )
        ops.dispatch(row, event)
        self.call("save", spec=dict(rule("Control"), name="Control"), version=0)
        self.call(
            "record",
            event="Work requested",
            domain=False,
            hosting=False,
            key=str(uuid4()),
            occurred=now().isoformat(),
        )
        with patch.object(w.e, "now", return_value=now() + timedelta(hours=4)):
            w.e.drain()
            self.assertEqual(Task.objects.filter(escalated__isnull=False).count(), 4)


class Repair(TestCase):
    def test_open_prioritizes_read_critical_across_pages(self):
        account = operator("Reader").account
        for i in range(26):
            Notification.objects.create(
                account=account,
                kind="reminder",
                source_type="task",
                source_id=uuid4(),
                priority="Standard" if i else "Critical",
                subject=f"Item {i}",
                dedupe_key=str(i),
            )
        Notification.objects.filter(account=account).update(read_at=now())
        with patch.object(center, "source_state", return_value={}):
            opened = center.listing(account, QueryDict("view=open"))
            history = center.listing(account, QueryDict("view=all"))
        self.assertEqual(opened["items"][0]["subject"], "Item 0")
        self.assertEqual(history["items"][0]["subject"], "Item 25")

    def test_repair(self):
        actor = operator("Repair")
        Notification.objects.bulk_create(
            [
                Notification(
                    account=actor.account,
                    kind="reminder",
                    priority="Standard",
                    source_type="task",
                    source_id=uuid4(),
                    subject="Test",
                    dedupe_key=str(i),
                )
                for i in range(501)
            ]
        )
        with patch("notifications.center.source_state", return_value={}) as s:
            for i in range(3):
                center.reconcile_notifications()
            self.assertEqual(len({call.args[0].pk for call in s.call_args_list}), 501)
