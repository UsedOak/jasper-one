from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from workflows.management.commands.process_workflows import Command


@override_settings(MODE="production")
class ProductionSetup(TestCase):
    def test_setup_is_closed_even_to_owner(self):
        self.assertTrue(self.client.get("/api/session", secure=True).json()["setup"])
        self.assertEqual(
            self.client.get("/api/business/settings", secure=True).status_code, 403
        )
        self.client.force_login(User.objects.create_superuser("Owner"))
        for path in ("business/settings", "admin/recovery", "brand", "session"):
            self.assertEqual(
                self.client.get("/api/" + path, secure=True).status_code, 200, path
            )
        for path in (
            "admin/development",
            "workflows",
            "customers",
            "admin/integrations",
            "inbox",
            "overview",
            "admin/manage",
            "notifications/subscriptions",
        ):
            for method in (self.client.get, self.client.post):
                self.assertEqual(
                    method("/api/" + path, secure=True).status_code, 403, path
                )

    @patch("core.platform.release.ready", return_value=True)
    @patch("core.platform.health.pulse")
    @patch("core.platform.maintenance.run")
    @patch("core.platform.health.check")
    @patch("core.platform.recovery.tick")
    @patch.object(Command, "cycle")
    def test_no_external_jobs_during_setup(self, cycle, recovery, *_):
        Command().handle()
        recovery.assert_called_once()
        cycle.assert_not_called()

    @patch("core.activation.recovery.summary")
    def test_activation_is_owner_only_and_permanent(self, summary):
        from datetime import timedelta
        from django.db import IntegrityError, transaction
        from django.test import Client
        from foundation.ledger import verify
        from .models import Event, InboxStream
        from .test_accounts import operator

        url = "/api/admin/activate"
        confirm = {"confirm": "activate"}
        self.assertEqual(self.client.post(url, confirm, secure=True).status_code, 403)
        self.client.force_login(operator())
        self.assertEqual(self.client.post(url, confirm, secure=True).status_code, 403)
        owner = User.objects.create_superuser("Owner")
        self.client.force_login(owner)
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(owner)
        self.assertEqual(csrf.post(url, confirm, secure=True).status_code, 403)
        with override_settings(MODE="development"):
            self.assertEqual(
                self.client.post(url, confirm, secure=True).status_code, 403
            )
        self.assertEqual(self.client.post(url, secure=True).status_code, 400)
        summary.return_value = dict(enabled=False)
        self.assertEqual(self.client.post(url, confirm, secure=True).status_code, 409)
        rows = Event.objects.filter(action="production.activated")
        self.assertFalse(rows.exists())
        summary.return_value = dict(enabled=True, success=True, status="transferred")
        first = self.client.post(url, confirm, secure=True)
        self.assertEqual(first.status_code, 200)
        summary.return_value = dict(enabled=False)
        self.assertEqual(
            first.json(), self.client.post(url, confirm, secure=True).json()
        )
        event = rows.get()
        self.assertEqual((event.actor, event.target), (owner.pk, owner.account.pk))
        self.assertFalse(self.client.get("/api/session", secure=True).json()["setup"])
        self.assertEqual(
            self.client.get("/api/admin/accounts", secure=True).status_code, 200
        )
        self.assertEqual(
            self.client.get("/api/admin/development", secure=True).status_code, 404
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            Event.objects.create(action=event.action)
        for delta in (-1, 1):
            start = event.created + timedelta(days=delta)
            self.assertEqual(
                InboxStream(activation=start).eligible_from, max(start, event.created)
            )
        verify()
