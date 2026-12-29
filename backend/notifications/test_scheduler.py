"""Stage 8.2 chunk 4 scheduling checks. Synthetic data only."""

import hashlib
import json
from copy import deepcopy
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from core.models import Account
from core.test_accounts import operator
from customers.models import Customer
from django.test import Client, TestCase
from django.utils.timezone import now
from foundation.ledger import verify
from projects.models import Project
from workflows import engine as e
from workflows.models import Task
from workflows.test_rules import outcome, spec

from . import preferences, schedule
from .models import Notification, PushDelivery, PushSubscription
from .schedule import run_notification_pass


def login(client, user):
    client.force_login(user)
    session = client.session
    session["generation"] = Account.objects.get(user=user).generation
    session.save()


class NotificationScheduler(TestCase):
    def setUp(self):
        self.owner = operator("Owner")
        self.staff = operator("Staff")
        self.client = Client()
        login(self.client, self.owner)
        self.staff_client = Client()
        login(self.staff_client, self.staff)
        self.customer = Customer.objects.create(
            name="Synthetic Client", kind="Business", status="Client"
        )
        self.project = Project.objects.create(
            customer=self.customer, name="Synthetic project", kind="Infrastructure"
        )

    def _save(self, cfg, version=0, series=None):
        body = {
            "action": "save",
            "project": str(self.project.id),
            "reason": "Synthetic workflow",
            "confirmed": True,
            "version": version,
            "spec": cfg,
        }
        if series:
            body["series"] = series
        response = self.client.post(
            "/api/workflows",
            body,
            secure=True,
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200, response.content[:400])
        return response.json()

    def _record(self, key, occurred, title="Work requested"):
        response = self.client.post(
            "/api/workflows",
            {
                "action": "record",
                "project": str(self.project.id),
                "reason": "Synthetic event",
                "confirmed": True,
                "event": title,
                "domain": False,
                "hosting": False,
                "key": key,
                "occurred": occurred.isoformat(),
            },
            secure=True,
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 200, response.content[:400])
        e.drain()

    def _edit(self, task, **data):
        task.refresh_from_db()
        body = {
            "action": "edit",
            "project": str(self.project.id),
            "id": str(task.id),
            "version": task.version,
            "reason": "Synthetic scheduler edit",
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
            "title": "Synthetic manual follow-up",
            "description": "Synthetic only",
            "customer": str(self.customer.pk),
            "priority": "Standard",
        }
        body.update(data)
        response = self.staff_client.post(
            "/api/service", body, secure=True, content_type="application/json"
        )
        self.assertEqual(response.status_code, 200, response.content[:300])
        return response.json()

    def _service_action(self, action, row, **data):
        body = {
            "action": action,
            "id": row["id"],
            "version": row["version"],
            **data,
        }
        response = self.staff_client.post(
            "/api/service", body, secure=True, content_type="application/json"
        )
        self.assertEqual(response.status_code, 200, response.content[:300])
        return response.json()

    def _prefs(self, account, **changes):
        value = deepcopy(preferences._defaults())
        for key, item in changes.items():
            if key in ("categories", "priorities", "quiet_hours"):
                value[key].update(item)
            else:
                value[key] = item
        Account.objects.filter(pk=account.pk).update(notifications=value)

    def _by(self, account, **filters):
        return Notification.objects.filter(account=account, **filters)

    def test_push_pipeline_from_new_work(self):
        from .test_push import PushBase
        from . import push
        fixture = PushBase()
        fixture.addCleanup = self.addCleanup
        fixture.assertEqual = self.assertEqual
        fixture.setUpPush()
        fixture.subscribe(self.client)
        account = Account.objects.get(user=self.owner)
        self._save(spec(outcome("prompt",title="New task",notify=True,priority="High",
                                unit="Hours",amount=25,anchor="Event")))
        self._record(str(uuid4()),now())
        self.assertEqual(self._by(account,kind="task_ready").get().push_gate,"Account push disabled")
        self.assertFalse(PushDelivery.objects.exists())
        self._prefs(account,push_enabled=True,categories={"task_ready":True,"reminders":True})
        self._record(str(uuid4()),now())
        sent=[]
        def transport(**request):
            sent.append(json.loads(request["payload"])["kind"])
            return push.PushReply(201)
        push.run_push_worker(transport=transport)
        self.assertEqual(sent,["task_ready"])
        at=now()+timedelta(hours=1,minutes=1)
        run_notification_pass(at=at)
        push.run_push_worker(transport=transport,at=at)
        self.assertEqual(sent,["task_ready","reminder","reminder"])
        self.assertEqual(PushDelivery.objects.filter(status="sent").count(),3)

    def test_notify_flag_ready_reminders_overdue_dedupe_and_no_backfill(self):
        cfg = spec(
            outcome(
                "prompt",
                title="Prompt action",
                notify=True,
                priority="High",
                unit="Hours",
                amount=48,
                anchor="Event",
            ),
            outcome(
                "silent",
                title="Silent action",
                notify=False,
                priority="Critical",
                unit="Hours",
                amount=1,
                anchor="Event",
            ),
            outcome(
                "past",
                title="Past action",
                notify=True,
                unit="Hours",
                amount=1,
                anchor="Event",
            ),
        )
        self._save(cfg)
        occurred = now() - timedelta(hours=2)
        self._record(str(uuid4()), occurred)
        prompt = Task.objects.get(config__title="Prompt action")
        silent = Task.objects.get(config__title="Silent action")
        past = Task.objects.get(config__title="Past action")
        owner = Account.objects.get(user=self.owner)
        staff = Account.objects.get(user=self.staff)
        for account in (owner, staff):
            ready = self._by(account, kind="task_ready", source_id=prompt.pk)
            self.assertEqual(ready.count(), 1)
            row = ready.get()
            self.assertEqual(row.source_type, "task")
            self.assertEqual(row.source_id, prompt.pk)
            self.assertEqual(row.subject, "Prompt action")
            self.assertEqual(row.reference, self.project.code)
            self.assertEqual(row.target, f"/projects/{self.project.id}")
            self.assertEqual(row.priority, "High")
            self.assertEqual(row.source_version, prompt.version)
            self.assertFalse(
                self._by(account, source_id=silent.pk, kind="task_ready").exists()
            )
            self.assertEqual(
                self._by(account, source_id=past.pk, kind="task_ready").count(), 1
            )
        e.drain()
        e.drain()
        self.assertEqual(Notification.objects.filter(kind="task_ready").count(), 4)
        self.assertFalse(Notification.objects.filter(source_id=silent.pk).exists())

        deadline = prompt.deadline
        first_moment = deadline - timedelta(hours=24)
        run_notification_pass(at=first_moment)
        run_notification_pass(at=first_moment)
        for account in (owner, staff):
            rows = self._by(account, source_id=prompt.pk, kind="reminder")
            self.assertEqual(rows.count(), 1)
            self.assertTrue(rows.get().dedupe_key.endswith(":1440"))
        second_moment = deadline - timedelta(hours=1)
        run_notification_pass(at=second_moment)
        run_notification_pass(at=second_moment)
        for account in (owner, staff):
            rows = self._by(account, source_id=prompt.pk, kind="reminder").order_by(
                "created"
            )
            self.assertEqual(rows.count(), 2)
            self.assertEqual(
                sorted(row.dedupe_key.rsplit(":", 1)[-1] for row in rows),
                ["1440", "60"],
            )
            # Already-past offsets never flood when the task is first observed.
            self.assertFalse(
                self._by(account, source_id=past.pk, kind="reminder").exists()
            )

        overdue_at = deadline + timedelta(seconds=1)
        run_notification_pass(at=overdue_at)
        run_notification_pass(at=deadline + timedelta(hours=5))
        for account in (owner, staff):
            overdue = self._by(account, source_id=prompt.pk, kind="overdue")
            self.assertEqual(overdue.count(), 1)
            self.assertEqual(overdue.get().resolution, "")
            self.assertEqual(
                self._by(account, source_id=past.pk, kind="overdue").count(), 1
            )
            self.assertFalse(self._by(account, source_id=silent.pk).exists())
        self.assertEqual(
            Notification.objects.filter(source_id=past.pk, kind="overdue").count(), 2
        )
        # Dismiss/read/action state and other fields are not copied into notices.
        self.assertNotIn(
            "Synthetic only", json.dumps(list(Notification.objects.values("subject")))
        )
        verify()

    def test_holds_resume_escalation_opt_out_and_revision_deadline(self):
        cfg = spec(
            outcome(
                "held",
                title="Held escalation",
                notify=True,
                priority="High",
                unit="Hours",
                amount=2,
                anchor="Event",
                escalation={"unit": "Hours", "amount": 1, "anchor": "Deadline"},
            ),
            outcome(
                "silent",
                title="Silent escalation",
                notify=False,
                priority="Standard",
                unit="Hours",
                amount=2,
                anchor="Event",
                escalation={"unit": "Hours", "amount": 1, "anchor": "Deadline"},
            ),
        )
        self._save(cfg)
        occurred = now() - timedelta(hours=1)
        self._record(str(uuid4()), occurred)
        held = Task.objects.get(config__title="Held escalation")
        silent = Task.objects.get(config__title="Silent escalation")
        owner = Account.objects.get(user=self.owner)
        staff = Account.objects.get(user=self.staff)
        # Readiness notices exist, but no escalation or overdue notice while on hold.
        for task in (held, silent):
            self._edit(task, state="On hold", reason="Synthetic hold")
        future = now() + timedelta(hours=3)
        with (
            patch("workflows.engine.now", return_value=future),
            patch("notifications.schedule.now", return_value=future),
        ):
            e.drain()
            run_notification_pass(at=future)
        self.assertFalse(Notification.objects.filter(kind="work_escalated").exists())
        self.assertFalse(Notification.objects.filter(kind="overdue").exists())
        self.assertIsNone(Task.objects.get(pk=held.pk).escalated)
        self.assertIsNone(Task.objects.get(pk=silent.pk).escalated)

        for task in (held, silent):
            self._edit(task, state="Ready", reason="Synthetic resume")
        with (
            patch("workflows.engine.now", return_value=future),
            patch("notifications.schedule.now", return_value=future),
        ):
            e.drain()
            e.drain()
        self.assertEqual(self._by(owner, kind="work_escalated").count(), 2)
        self.assertEqual(self._by(staff, kind="work_escalated").count(), 2)
        self.assertEqual(
            Notification.objects.filter(
                kind="work_escalated", source_id=silent.pk
            ).count(),
            2,
        )
        self.assertEqual(
            Notification.objects.filter(kind="overdue", source_id=held.pk).count(), 2
        )
        self.assertFalse(
            Notification.objects.filter(
                source_id=silent.pk, kind__in=("task_ready", "reminder", "overdue")
            ).exists()
        )

        # Escalation opt-out suppresses both in-app and push escalation notices.
        self._prefs(owner, escalations=False)
        self._prefs(staff, escalations=False)
        cfg2 = spec(
            outcome(
                "optout",
                title="Opted out escalation",
                notify=False,
                unit="Hours",
                amount=1,
                anchor="Event",
                escalation={"unit": "Hours", "amount": 1, "anchor": "Deadline"},
            ),
            trigger="Deposit attested",
        )
        self._save(cfg2)
        self._record(str(uuid4()), now() - timedelta(hours=3), title="Deposit attested")
        optout = Task.objects.get(config__title="Opted out escalation")
        e.drain()
        optout.refresh_from_db()
        self.assertFalse(Notification.objects.filter(source_id=optout.pk).exists())
        self.assertIsNotNone(optout.escalated)

        # Deadline revision resolves old notices, cancels queued deliveries and
        # lets the new deadline produce fresh notices without duplicating ready.
        self._prefs(owner, escalations=True)
        self._prefs(staff, escalations=True)
        cfg3 = spec(
            outcome(
                "revised",
                title="Revised deadline",
                notify=True,
                unit="Hours",
                amount=120,
                anchor="Event",
            ),
            trigger="Customer approval",
        )
        recipe = self._save(cfg3)
        self._record(str(uuid4()), now(), title="Customer approval")
        revised = Task.objects.get(config__title="Revised deadline")
        self.assertEqual(
            self._by(owner, source_id=revised.pk, kind="task_ready").count(), 1
        )
        old_deadline = revised.deadline
        run_notification_pass(at=old_deadline - timedelta(minutes=60))
        for account in (owner, staff):
            self.assertEqual(
                self._by(account, source_id=revised.pk, kind="reminder").count(), 1
            )
        row = self._by(owner, source_id=revised.pk, kind="reminder").get()
        subscription = PushSubscription.objects.create(
            account=owner,
            label="Synthetic browser",
            endpoint=b"https://push.example.test/revised",
            endpoint_hash=hashlib.sha256(b"revised-endpoint").hexdigest(),
            p256dh=b"p256dh",
            auth=b"auth",
        )
        queued = PushDelivery.objects.create(
            notification=row,
            subscription=subscription,
            status="queued",
            next_attempt=now(),
        )

        cfg3["rows"][0]["amount"] = 144
        self._save(cfg3, version=1, series=recipe["series"])
        kwargs = {
            "project": str(self.project.id),
            "reason": "Synthetic revision",
            "confirmed": True,
            "signal": str(revised.signal_id),
            "series": recipe["series"],
        }
        review = self.client.post(
            "/api/workflows",
            {"action": "review", **kwargs},
            secure=True,
            content_type="application/json",
        )
        self.assertEqual(review.status_code, 200, review.content[:300])
        applied = self.client.post(
            "/api/workflows",
            {"action": "apply", "token": review.json()["token"], **kwargs},
            secure=True,
            content_type="application/json",
        )
        self.assertEqual(applied.status_code, 200, applied.content[:300])
        revised.refresh_from_db()
        self.assertGreater(revised.deadline, old_deadline)
        for account in (owner, staff):
            old = self._by(account, source_id=revised.pk, kind="reminder")
            self.assertTrue(
                all(item.resolved_at is not None for item in old),
            )
            self.assertTrue(
                all(item.resolution == "deadline_changed" for item in old),
            )
        queued.refresh_from_db()
        self.assertEqual(queued.status, "cancelled")
        self.assertIsNone(queued.next_attempt)
        self.assertEqual(
            self._by(owner, source_id=revised.pk, kind="task_ready").count(), 1
        )
        run_notification_pass(at=revised.deadline - timedelta(minutes=60))
        run_notification_pass(at=revised.deadline - timedelta(minutes=60))
        for account in (owner, staff):
            unresolved = self._by(
                account, source_id=revised.pk, kind="reminder", resolved_at__isnull=True
            )
            self.assertEqual(unresolved.count(), 1)
            self.assertIn(
                schedule._deadline_key(revised.deadline),
                unresolved.get().dedupe_key,
            )
        verify()

    def test_project_hold_release_generates_ready_once(self):
        self.project.status = "On hold"
        self.project.save(update_fields=["status"])
        cfg = spec(
            outcome(
                "held_project",
                title="Project hold action",
                notify=True,
                unit="Hours",
                amount=48,
                anchor="Event",
            )
        )
        self._save(cfg)
        self._record(str(uuid4()), now())
        task = Task.objects.get(config__title="Project hold action")
        owner = Account.objects.get(user=self.owner)
        staff = Account.objects.get(user=self.staff)
        for account in (owner, staff):
            self.assertFalse(
                self._by(account, source_id=task.pk, kind="task_ready").exists()
            )
        self.project.status = "Planning"
        self.project.save(update_fields=["status"])
        from projects.api import history as project_history

        project_history(
            self.project,
            self.owner,
            "updated",
            before={"status": "On hold"},
            after={"status": "Planning"},
        )
        project_history(
            self.project,
            self.owner,
            "updated",
            before={"status": "On hold"},
            after={"status": "Planning"},
        )
        for account in (owner, staff):
            self.assertEqual(
                self._by(account, source_id=task.pk, kind="task_ready").count(), 1
            )
        verify()

    def test_manual_service_followups_opt_in_and_source_close(self):
        owner = Account.objects.get(user=self.owner)
        staff = Account.objects.get(user=self.staff)
        ticket = self._ticket()
        waiting = self._service_action(
            "status", ticket, status="Awaiting Customer", reason="Synthetic wait"
        )
        deadline_local = (now() + timedelta(hours=30)).strftime("%Y-%m-%dT%H:%M")
        _followed = self._service_action("follow", waiting, deadline=deadline_local)
        e.drain()
        service_key = waiting["id"].replace("-", "")
        task = Task.objects.filter(service_id=service_key).order_by("-created").first()
        self.assertFalse(
            Notification.objects.filter(source_type="task", source_id=task.pk).exists()
        )

        self._prefs(owner, categories={"service_followups": True})
        # A second following action on the same ticket after finishing the first.
        current = self._service_action("done", _followed, reason="Synthetic done")
        follow = self._service_action(
            "follow",
            current,
            deadline=(now() + timedelta(hours=30)).strftime("%Y-%m-%dT%H:%M"),
        )
        e.drain()
        task = Task.objects.filter(service_id=service_key).order_by("-created").first()
        rows = self._by(owner, source_type="task", source_id=task.pk)
        self.assertEqual(rows.filter(kind="service_followup").count(), 1)
        self.assertEqual(
            rows.get(kind="service_followup").target, f"/service/{waiting['id']}"
        )
        self.assertEqual(rows.get(kind="service_followup").reference, waiting["code"])
        self.assertFalse(self._by(staff, source_id=task.pk).exists())
        # Overdue/reminder offsets only exist for the opted-in account.
        run_notification_pass(at=task.deadline + timedelta(seconds=1))
        self.assertEqual(self._by(owner, source_id=task.pk, kind="overdue").count(), 1)
        self.assertFalse(self._by(owner, source_id=task.pk, kind="reminder").exists())
        self.assertFalse(self._by(staff, source_id=task.pk).exists())
        # Closing the ticket resolves open notices for linked tasks.
        self._service_action(
            "status", follow, status="Resolved", reason="Synthetic resolved"
        )
        rows = self._by(owner, source_id=task.pk)
        self.assertTrue(all(row.resolved_at is not None for row in rows))
        self.assertTrue(
            all(row.resolution in ("source_closed", "source_cancelled") for row in rows)
        )
        # Staff opt-in follows the same path.
        self._prefs(staff, categories={"service_followups": True})
        ticket2 = self._ticket(title="Synthetic second follow-up")
        waiting2 = self._service_action(
            "status", ticket2, status="Awaiting Customer", reason="Synthetic wait"
        )
        self._service_action(
            "follow",
            waiting2,
            deadline=(now() + timedelta(hours=30)).strftime("%Y-%m-%dT%H:%M"),
        )
        task2 = (
            Task.objects.filter(service_id=waiting2["id"].replace("-", ""))
            .order_by("-created")
            .first()
        )
        for account in (owner, staff):
            self.assertEqual(
                self._by(account, source_id=task2.pk, kind="service_followup").count(),
                1,
            )
        verify()
