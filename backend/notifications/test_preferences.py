"""Stage 8.2 chunk 4 preference and quiet-hours checks. Synthetic data only."""

import hashlib
import json
from copy import deepcopy
from datetime import UTC, datetime
from unittest.mock import patch
from uuid import uuid4

from configuration import calendar as business_calendar
from core.models import Account, Event
from core.test_accounts import operator
from customers.models import Customer
from django.test import Client, TestCase
from django.utils.timezone import now
from foundation.ledger import verify
from projects.models import Project
from rest_framework.exceptions import ValidationError

from . import preferences
from .center import emit
from .models import NotificationLog, PushDelivery, PushSubscription

# Owner-confirmed defaults (U1–U6 and Stage 8.2 O08, 2026-12-25).
DEFAULTS = {
    "push_enabled": False,
    "categories": {
        "task_ready": False,
        "reminders": False,
        "overdue": False,
        "escalations": True,
        "service_followups": False,
        "correspondence": False,
    },
    "priorities": {
        "Critical": True,
        "High": True,
        "Standard": True,
        "Informational": True,
    },
    "reminders": [1440, 60],
    "quiet_hours": {"enabled": False, "start": "22:00", "end": "07:00"},
    "escalations": True,
}


def login(client, user):
    client.force_login(user)
    session = client.session
    account = Account.objects.get(user=user)
    session["generation"] = account.generation
    session.save()


class NotificationPreferences(TestCase):
    def setUp(self):
        self.owner = operator("Owner")
        self.staff = operator("Staff")
        self.client = Client()
        login(self.client, self.owner)
        self.staff_client = Client()
        login(self.staff_client, self.staff)

    def _get(self, client=None):
        response = (client or self.client).get(
            "/api/notifications/preferences", secure=True
        )
        self.assertEqual(response.status_code, 200, response.content[:200])
        return response.json()

    def _post(self, body, client=None, status=200):
        response = (client or self.client).post(
            "/api/notifications/preferences",
            json.dumps(body),
            secure=True,
            content_type="application/json",
        )
        self.assertEqual(response.status_code, status, response.content[:300])
        return response.json()

    def test_defaults_validation_save_and_isolation(self):
        first = self._get()
        self.assertEqual(first["version"], 1)
        self.assertEqual(first["preferences"], DEFAULTS)
        self.assertTrue(first["timezone"])
        self.assertTrue(first["timezoneLabel"])
        self.assertNotIn("quiet_bypass", json.dumps(first))

        bad_bodies = []
        good = {"version": 1, "preferences": deepcopy(DEFAULTS)}

        def add(mutator):
            body = deepcopy(good)
            mutator(body)
            bad_bodies.append(body)

        add(lambda b: b.update(extra=True))
        add(lambda b: b.update(version=True))
        add(lambda b: b.update(version="1"))
        add(lambda b: b.update(version=0))
        add(lambda b: b.pop("preferences"))
        add(lambda b: b["preferences"].update(extra=1))
        add(lambda b: b["preferences"].update(push_enabled=1))
        add(lambda b: b["preferences"].update(escalations=0))
        add(lambda b: b["preferences"].update(quiet_bypass=True))
        add(lambda b: b["preferences"].pop("push_enabled"))
        add(lambda b: b["preferences"]["categories"].update(extra=True))
        add(lambda b: b["preferences"]["categories"].pop("task_ready"))
        add(lambda b: b["preferences"]["categories"].update(reminders="yes"))
        add(lambda b: b["preferences"]["categories"].update(overdue=1))
        add(lambda b: b["preferences"]["priorities"].pop("High"))
        add(lambda b: b["preferences"]["priorities"].update(extra=True))
        add(lambda b: b["preferences"]["priorities"].update(Critical=0))
        add(lambda b: b["preferences"].update(reminders=[60, 60]))
        add(lambda b: b["preferences"].update(reminders=[-1]))
        add(lambda b: b["preferences"].update(reminders=[43201]))
        add(lambda b: b["preferences"].update(reminders=[1440, 60, 30, 10]))
        add(lambda b: b["preferences"].update(reminders=[True]))
        add(lambda b: b["preferences"].update(reminders=["60"]))
        add(lambda b: b["preferences"].update(reminders=[1.5]))
        add(lambda b: b["preferences"].update(reminders="60"))
        add(lambda b: b["preferences"]["quiet_hours"].update(enabled=1))
        add(lambda b: b["preferences"]["quiet_hours"].update(start="7:00"))
        add(lambda b: b["preferences"]["quiet_hours"].update(end="24:00"))
        add(lambda b: b["preferences"]["quiet_hours"].update(end="22:00"))
        add(lambda b: b["preferences"]["quiet_hours"].update(extra=True))
        add(lambda b: b["preferences"]["quiet_hours"].pop("start"))

        owner_account = Account.objects.get(user=self.owner)
        for body in bad_bodies:
            self._post(body, status=400)
        owner_account.refresh_from_db()
        self.assertEqual(owner_account.version, 1)
        self.assertEqual(owner_account.notifications, {})

        changed = deepcopy(DEFAULTS)
        changed.update(
            push_enabled=True,
            reminders=[43200, 0, 15],
            escalations=False,
            quiet_hours={"enabled": True, "start": "23:30", "end": "06:15"},
        )
        changed["categories"]["reminders"] = True
        changed["categories"]["service_followups"] = True
        changed["priorities"]["High"] = False
        saved = self._post({"version": 1, "preferences": changed})
        self.assertEqual(saved["version"], 2)
        self.assertEqual(saved["preferences"], changed)
        owner_account.refresh_from_db()
        self.assertEqual(owner_account.version, 2)
        self.assertEqual(owner_account.notifications, changed)
        self.assertEqual(owner_account.display, "Test operator")
        self.assertEqual(owner_account.theme, "system")
        self.assertTrue(
            Event.objects.filter(
                actor=self.owner.pk,
                target=owner_account.pk,
                action="notifications.updated",
            ).exists()
        )
        self.assertEqual(self._get()["preferences"], changed)

        self._post({"version": 1, "preferences": changed}, status=409)
        self._post({"version": 3, "preferences": changed}, status=409)
        self.assertEqual(self._get()["version"], 2)

        other = self._get(self.staff_client)
        self.assertEqual(other["version"], 1)
        self.assertEqual(other["preferences"], DEFAULTS)
        staff_account = Account.objects.get(user=self.staff)
        self.assertEqual(staff_account.notifications, {})

        self.assertEqual(
            self.staff_client.get(
                "/api/notifications/preferences", secure=True
            ).status_code,
            200,
        )
        self.assertTrue(NotificationLog.objects.exists() is False)
        verify()

    def test_quiet_hours_overnight_daytime_dst_and_bypass(self):
        berlin = {"timezone": "Europe/Berlin", "label": "Berlin"}
        fixed = datetime(2026, 1, 15, 22, 30, tzinfo=UTC)
        prefs = deepcopy(DEFAULTS)
        prefs["quiet_hours"] = {"enabled": False, "start": "22:00", "end": "07:00"}
        self.assertEqual(
            preferences.quiet_not_before(prefs, fixed, "reminder", "High", berlin),
            fixed,
        )

        prefs["quiet_hours"]["enabled"] = True
        self.assertEqual(
            preferences.quiet_not_before(prefs, fixed, "reminder", "High", berlin),
            datetime(2026, 1, 16, 6, 0, tzinfo=UTC),
        )
        outside = datetime(2026, 1, 15, 12, 0, tzinfo=UTC)
        self.assertEqual(
            preferences.quiet_not_before(prefs, outside, "reminder", "High", berlin),
            outside,
        )
        at_end = datetime(2026, 1, 16, 6, 0, tzinfo=UTC)
        self.assertEqual(
            preferences.quiet_not_before(prefs, at_end, "reminder", "High", berlin),
            at_end,
        )

        prefs["quiet_hours"] = {"enabled": True, "start": "09:00", "end": "17:00"}
        self.assertEqual(
            preferences.quiet_not_before(prefs, outside, "reminder", "High", berlin),
            datetime(2026, 1, 15, 16, 0, tzinfo=UTC),
        )

        prefs["quiet_hours"] = {"enabled": True, "start": "22:00", "end": "07:00"}
        self.assertEqual(
            preferences.quiet_not_before(prefs, fixed, "reminder", "Critical", berlin),
            fixed,
        )
        self.assertEqual(
            preferences.quiet_not_before(prefs, fixed, "overdue", "High", berlin),
            fixed,
        )
        self.assertEqual(
            preferences.quiet_not_before(
                prefs, fixed, "work_escalated", "High", berlin
            ),
            fixed,
        )

        # Europe/Berlin spring forward skips 02:30 on 29 March 2026.
        prefs["quiet_hours"] = {"enabled": True, "start": "01:00", "end": "02:30"}
        spring_inside = datetime(2026, 3, 29, 0, 30, tzinfo=UTC)
        self.assertEqual(
            preferences.quiet_not_before(
                prefs, spring_inside, "reminder", "High", berlin
            ),
            datetime(2026, 3, 29, 1, 0, tzinfo=UTC),
        )
        prefs["quiet_hours"] = {"enabled": True, "start": "22:00", "end": "02:30"}
        overnight_spring = datetime(2026, 3, 28, 22, 0, tzinfo=UTC)
        self.assertEqual(
            preferences.quiet_not_before(
                prefs, overnight_spring, "reminder", "High", berlin
            ),
            datetime(2026, 3, 29, 1, 0, tzinfo=UTC),
        )

        # Europe/Berlin fall back repeats 02:00-03:00 on 25 October 2026.
        prefs["quiet_hours"] = {"enabled": True, "start": "01:00", "end": "02:30"}
        fold0 = datetime(2026, 10, 25, 0, 15, tzinfo=UTC)
        self.assertEqual(
            preferences.quiet_not_before(prefs, fold0, "reminder", "High", berlin),
            datetime(2026, 10, 25, 0, 30, tzinfo=UTC),
        )
        fold1 = datetime(2026, 10, 25, 1, 15, tzinfo=UTC)
        self.assertEqual(
            preferences.quiet_not_before(prefs, fold1, "reminder", "High", berlin),
            datetime(2026, 10, 25, 1, 30, tzinfo=UTC),
        )

        prefs["quiet_hours"] = {"enabled": True, "start": "22:00", "end": "07:00"}
        snapshot = {"timezone": "Europe/Berlin", "label": "Berlin", "week": {}}
        with patch.object(business_calendar, "current", return_value=snapshot):
            self.assertEqual(
                preferences.quiet_not_before(prefs, fixed, "reminder", "High"),
                datetime(2026, 1, 16, 6, 0, tzinfo=UTC),
            )
            with patch.object(preferences, "now", return_value=fixed):
                account = Account.objects.get(user=self.owner)
                account.notifications = {
                    **deepcopy(DEFAULTS),
                    "quiet_hours": {"enabled": True, "start": "22:00", "end": "07:00"},
                }
                account.save(update_fields=["notifications"])
                row = emit(
                    kind="reminder",
                    priority="High",
                    source_type="task",
                    source_id=uuid4(),
                    subject="Synthetic reminder",
                    target=f"/projects/{uuid4()}",
                    dedupe_key="synthetic:" + uuid4().hex,
                    accounts=[account],
                    actor=self.owner,
                )[0]
                account.refresh_from_db()
                account.notifications = preferences.view(account)
                self.assertEqual(
                    preferences.quiet_not_before(
                        account.notifications, fixed, "reminder", "High"
                    ),
                    datetime(2026, 1, 16, 6, 0, tzinfo=UTC),
                )
                self.assertEqual(row.kind, "reminder")

        with self.assertRaises(ValidationError):
            preferences.validate_preferences(
                {**deepcopy(DEFAULTS), "quiet_bypass": True}
            )

    def test_push_delivery_gating_and_quiet_schedule(self):
        customer = Customer.objects.create(
            name="Synthetic Client", kind="Business", status="Client"
        )
        project = Project.objects.create(
            customer=customer, name="Synthetic project", kind="Infrastructure"
        )
        account = Account.objects.get(user=self.owner)
        subscription = PushSubscription.objects.create(
            account=account,
            label="Synthetic browser",
            endpoint=b"https://push.example.test/synthetic",
            endpoint_hash=hashlib.sha256(b"synthetic-endpoint").hexdigest(),
            p256dh=b"p256dh",
            auth=b"auth",
        )
        fixed = datetime(2026, 1, 15, 22, 30, tzinfo=UTC)
        end = datetime(2026, 1, 16, 6, 0, tzinfo=UTC)
        snapshot = {"timezone": "Europe/Berlin", "label": "Berlin"}
        prefs = deepcopy(DEFAULTS)
        prefs.update(
            push_enabled=True,
            priorities={key: True for key in preferences.PRIORITY_NAMES},
            categories={key: True for key in preferences.CATEGORIES},
            quiet_hours={"enabled": True, "start": "22:00", "end": "07:00"},
        )

        def save_prefs(value):
            Account.objects.filter(pk=account.pk).update(notifications=value)

        def emit_row(kind="reminder", priority="High", **changes):
            data = {
                "kind": kind,
                "priority": priority,
                "source_type": "task",
                "source_id": uuid4(),
                "subject": "Synthetic notice",
                "reference": project.code,
                "target": f"/projects/{project.id}",
                "dedupe_key": "synthetic:" + uuid4().hex,
                "accounts": [account],
                "actor": self.owner,
            }
            data.update(changes)
            return emit(**data)[0]

        with (
            patch.object(business_calendar, "current", return_value=snapshot),
            patch.object(preferences, "now", return_value=fixed),
        ):
            save_prefs(prefs)
            row = emit_row()
            delivery = PushDelivery.objects.get(notification=row)
            self.assertEqual(delivery.status, "queued")
            self.assertEqual(delivery.not_before, end)
            self.assertEqual(delivery.next_attempt, end)
            self.assertEqual(delivery.subscription_id, subscription.pk)

            critical = emit_row(priority="Critical")
            self.assertEqual(
                PushDelivery.objects.get(notification=critical).not_before, fixed
            )
            overdue = emit_row(kind="overdue", priority="Standard")
            self.assertEqual(
                PushDelivery.objects.get(notification=overdue).not_before, fixed
            )

            off = deepcopy(prefs)
            off["categories"]["reminders"] = False
            save_prefs(off)
            category_off = emit_row()
            self.assertFalse(
                PushDelivery.objects.filter(notification=category_off).exists()
            )

            off = deepcopy(prefs)
            off["priorities"]["High"] = False
            save_prefs(off)
            priority_off = emit_row()
            self.assertFalse(
                PushDelivery.objects.filter(notification=priority_off).exists()
            )

            off = deepcopy(prefs)
            off["escalations"] = False
            save_prefs(off)
            escalation_off = emit_row(kind="work_escalated")
            self.assertFalse(
                PushDelivery.objects.filter(notification=escalation_off).exists()
            )

            off = deepcopy(prefs)
            off["push_enabled"] = False
            save_prefs(off)
            push_off = emit_row()
            self.assertFalse(
                PushDelivery.objects.filter(notification=push_off).exists()
            )

            save_prefs(prefs)
            PushSubscription.objects.filter(pk=subscription.pk).update(
                disabled_at=now()
            )
            disabled = emit_row()
            self.assertFalse(
                PushDelivery.objects.filter(notification=disabled).exists()
            )

            subscription.disabled_at = None
            subscription.save(update_fields=["disabled_at"])
            quiet_off = deepcopy(prefs)
            quiet_off["quiet_hours"]["enabled"] = False
            save_prefs(quiet_off)
            immediate = emit_row()
            self.assertEqual(
                PushDelivery.objects.get(notification=immediate).not_before, fixed
            )

            save_prefs(prefs)
            account.refresh_from_db()
            service_followup = emit_row(kind="service_followup", priority="Standard")
            self.assertTrue(
                PushDelivery.objects.filter(notification=service_followup).exists()
            )
            self.assertEqual(row.subject, "Synthetic notice")
            self.assertNotIn("Secret", json.dumps(row.subject))
        verify()
