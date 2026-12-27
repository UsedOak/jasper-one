from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from workflows.management.commands.process_workflows import Command


@override_settings(SETUP_ONLY=True)
class ProductionSetup(TestCase):
    def test_setup_is_closed_even_to_owner(self):
        self.assertTrue(self.client.get("/api/session", secure=True).json()["setup"])
        self.assertEqual(self.client.get("/api/business/settings", secure=True).status_code, 403)
        self.client.force_login(User.objects.create_superuser("Owner"))
        for path in ("business/settings", "admin/recovery", "brand", "session"):
            self.assertEqual(self.client.get("/api/" + path, secure=True).status_code, 200, path)
        for path in ("admin/development", "workflows", "customers", "admin/integrations",
                     "inbox", "overview", "admin/manage", "notifications/subscriptions"):
            for method in (self.client.get, self.client.post):
                self.assertEqual(method("/api/" + path, secure=True).status_code, 403, path)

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
