import os
import secrets
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib.auth.models import User
from django.db import DatabaseError, transaction
from django.test import Client, TestCase
from foundation.ledger import verify
from foundation.models import Audit, Business

from .integrations import unseal
from .models import IntegrationChange, IntegrationSetting
from .test_accounts import operator

URL = "/api/admin/integrations"


class IntegrationSetup(TestCase):
    def setUp(self):
        root = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, CREDENTIALS_DIRECTORY=root))
        self.key = Path(root) / "vault.key"
        self.key.write_bytes(os.urandom(32))
        self.password = secrets.token_urlsafe(24)
        self.owner = User.objects.create_superuser(
            "SyntheticOwner", password=self.password
        )
        self.client.force_login(self.owner)
        from .network import save_revision
        save_revision(0, [], providers={
            "inkvoice": "billing.fixture.test",
            "docuseal": "sign.fixture.test",
        })
        self.secret = secrets.token_urlsafe(32)
        self.data = {
            "action": "save",
            "provider": "inkvoice",
            "version": 0,
            "current": self.password,
            "settings": {"base": "https://billing.fixture.test", "secret": self.secret},
            "reason": "Synthetic settings",
        }

    def send(self, code=200, **kwargs):
        r = self.client.post(
            URL, {**self.data, **kwargs}, content_type="application/json", secure=True
        )
        self.assertEqual(r.status_code, code)
        self.assertNotIn(self.secret.encode(), r.content)
        return r.json()

    def test_write_only_version_and_clear(self):
        self.assertTrue(self.send()["saved"])
        row = IntegrationSetting.objects.get()
        self.assertNotIn(self.secret.encode(), bytes(row.sealed))
        self.assertEqual(unseal(row)["settings"]["secret"], self.secret)
        self.send(409)
        self.send(version=1)
        self.assertFalse(self.send(action="clear", version=2, settings={})["saved"])
        row.refresh_from_db()
        self.assertFalse(unseal(row)["settings"])
        self.assertEqual(IntegrationChange.objects.count(), 3)
        self.assertGreaterEqual(verify()[0], 3)
        self.assertFalse(Business.objects.filter(subject=row.pk).exists())
        response = self.client.get(URL, secure=True)
        self.assertEqual(response.status_code, 200)
        providers = response.json()
        inkvoice = next(item for item in providers if item["provider"] == "inkvoice")
        # Clearing credentials preserves the separately approved network origin.
        self.assertEqual(inkvoice.pop("origin"), self.data["settings"]["base"])
        for data in (str(providers), str(list(Audit.objects.values()))):
            for private in (
                self.secret,
                "billing.fixture.test",
                "Synthetic settings",
                self.password,
            ):
                self.assertNotIn(private, data)

    def test_immutable_evidence_and_rollback(self):
        self.send()
        with self.assertRaises(DatabaseError), transaction.atomic():
            IntegrationChange.objects.update(action="changed")
        with self.assertRaises(DatabaseError), transaction.atomic():
            IntegrationSetting.objects.update(version=99)
        with (
            patch(
                "core.integrations.record_history",
                side_effect=RuntimeError("journal unavailable"),
            ),
            self.assertRaises(RuntimeError),
        ):
            self.send(version=1, action="clear", settings={})
        self.assertEqual(IntegrationSetting.objects.get().version, 1)
        self.assertEqual(IntegrationChange.objects.count(), 1)
        self.assertGreater(verify()[0], 0)

    def test_unreadable_and_missing_key(self):
        self.key.unlink()
        self.send(503)
        self.assertFalse(IntegrationSetting.objects.exists())
        self.key.write_bytes(os.urandom(32))
        self.send()
        self.key.write_bytes(os.urandom(32))
        self.assertFalse(
            next(
                x
                for x in self.client.get(URL, secure=True).json()
                if x["provider"] == "inkvoice"
            )["readable"]
        )
        self.send(400, version=1)
        self.assertEqual(IntegrationChange.objects.count(), 1)

    def test_restrictions(self):
        for user in (
            operator(),
            User.objects.create_user("Unprovisioned", is_staff=True),
            None,
        ):
            self.client.logout()
            if user:
                self.client.force_login(user)
            for path in ("/admin/integrations", URL):
                self.assertEqual(self.client.get(path, secure=True).status_code, 403)
            self.send(403)
        csrf = Client(enforce_csrf_checks=True)
        csrf.force_login(self.owner)
        self.assertEqual(
            csrf.post(
                URL, self.data, secure=True, content_type="application/json"
            ).status_code,
            403,
        )
        self.assertFalse(IntegrationChange.objects.exists())

    def test_reauthentication(self):
        for _ in range(5):
            self.send(403, current=secrets.token_hex())
        self.send(429)
        self.assertFalse(IntegrationSetting.objects.exists())

    def test_validation(self):
        self.send(400, action="activate")
        self.send(400, role="Administrator")
        self.send(400, reason=42)
        self.send(400, provider="unregistered")
        self.send(400, provider="gmail")
        self.send(413, reason="x" * 18000)
        for url in (
            "http://example.test",
            "https://acct@example.test",
            "https://example.test/path",
            "https://example.test/?secret",
        ):
            self.send(400, settings={"base": url, "secret": self.secret})
        self.assertFalse(IntegrationSetting.objects.exists())
        self.send(
            provider="gmail",
            settings={
                "mailbox": "synthetic@fixture.test",
                "client": secrets.token_hex(),
                "secret": self.secret,
            },
        )
        self.send(
            provider="docuseal",
            settings={
                "base": "https://sign.fixture.test",
                "secret": self.secret,
            },
        )
        self.assertEqual(IntegrationSetting.objects.count(), 2)

class ConnectionHealth(TestCase):
    def test_recent_success_and_errors(self):
        from django.utils import timezone
        from datetime import timedelta
        from .integrations import connection_health

        stamp = timezone.now()
        old = (stamp - timedelta(days=5)).isoformat()
        row = dict(readable=True, saved=True, verified=old)
        self.assertEqual(connection_health(row)["label"], "Check overdue")
        row["schedule"] = dict(checked=stamp)
        self.assertEqual(connection_health(row)["tone"], "healthy")
        row["schedule"]["problem"] = "Provider rate limit reached."
        self.assertEqual(connection_health(row)["tone"], "warning")
        row["schedule"]["problem"] = "Provider connection failed."
        self.assertEqual(connection_health(row)["tone"], "offline")
        self.assertEqual(connection_health(dict(row, readable=False))["label"], "Storage unavailable")

    def test_stopped_discovery_overrides_access(self):
        from .integrations import connection_health
        from django.utils import timezone
        stamp = timezone.now()
        scan = dict(checked=stamp, due=None, problem="Provider temporarily unavailable.")
        monitor = dict(discovery=dict(scans=[scan]))
        row = dict(readable=True, saved=True, verified=stamp.isoformat(), monitor=monitor)
        self.assertEqual(connection_health(row)["tone"], "warning")
        scan.update(problem="Provider connection failed.")
        self.assertEqual(connection_health(row)["tone"], "offline")
        scan.update(problem="", due=stamp)
        self.assertEqual(connection_health(row)["tone"], "healthy")
        monitor["issues"] = 1
        self.assertEqual(connection_health(row)["tone"], "warning")
        self.assertEqual(connection_health(dict(readable=True, saved=False))["tone"], "neutral")
