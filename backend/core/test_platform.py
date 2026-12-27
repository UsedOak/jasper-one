from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4
import secrets

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils.timezone import now
from files.models import Blob
from foundation import ledger
from .models import Operation, Observation
from .platform import health
from .test_accounts import operator


class Platform(TestCase):
    def setUp(self):
        self.password = secrets.token_urlsafe(24)
        self.owner = User.objects.create_superuser("Owner", password=self.password)
        self.client.force_login(self.owner)
        self.url = "/api/admin/platform"

    def post(self, data):
        return self.client.post(
            self.url, data, content_type="application/json", secure=True
        )

    def test_denied(self):
        for user in (
            operator("Worker"),
            User.objects.create_user("Bare", is_staff=True),
        ):
            if not user.is_staff:
                user.account.vault_access = True
                user.account.save()
            self.client.force_login(user)
            for path in [self.url, "/api/admin/audit", "/admin/audit", "/system"]:
                self.assertEqual(self.client.get(path, secure=True).status_code, 403)
            self.assertEqual(self.post({"action": "preview"}).status_code, 403)
        self.client.force_login(self.owner)
        a = self.owner.account
        a.generation += 1
        a.save()
        self.assertEqual(self.post({"action": "preview"}).status_code, 403)

    def test_cached_refresh(self):
        with patch.object(health, "check") as run:
            self.assertEqual(self.client.get(self.url, secure=True).status_code, 200)
            run.assert_not_called()
        self.assertEqual(
            self.post({"action": "refresh", "id": str(uuid4())}).status_code, 202
        )
        self.assertEqual(
            self.post({"action": "refresh", "id": str(uuid4())}).status_code, 409
        )
        with TemporaryDirectory() as root, self.settings(JASPER_STORAGE=root):
            health.pulse(True)
            health.check()
            self.assertEqual(Operation.objects.get().state, "verified")
            Blob.objects.create(digest="a" * 64, size=2, kind="test", pages=1)
            self.assertEqual(health.disk()[1]["missing"], 1)
            Path(root, "a" * 64).write_bytes(b"no")
            self.assertEqual(health.disk()[0], "broken objects")
        health.observe("scheduler", "failed", {"error": "PRIVATE_SENTINEL"})
        response = self.post({"action": "preview"})
        self.assertNotContains(response, "PRIVATE_SENTINEL")
        self.assertIsNotNone(Observation.objects.get(pk="scheduler").success)
        Observation.objects.update(attempted=now() - timedelta(days=3))
        self.assertTrue(all(r["status"] == "stale" for r in health.report()["checks"]))
        self.assertEqual(health.sample("database", lambda: 1 / 0), "unavailable")
        ledger.verify()

    def test_cursor(self):
        with patch("foundation.ledger.timezone.now", return_value=now()):
            for _ in range(43):
                ledger.platform_event(
                    self.owner, uuid4(), "diagnostic.preview", "generated"
                )
        url = "/api/admin/audit?actor=Owner&outcome=generated"
        page = self.client.get(url, secure=True).json()
        more = self.client.get(
            url + "&before=" + str(page["before"]), secure=True
        ).json()
        self.assertEqual(
            len({e["position"] for e in page["entries"] + more["entries"]}), 43
        )

    def test_maintenance(self):
        from .platform import maintenance as ops

        self.url = "/api/admin/maintenance"
        health.observe("database", "verified", {})

        def prepare():
            return dict(
                confirmation=ops.TARGET,
                password=self.password,
                ticket=self.post({"preview": ops.TARGET}).json()["ticket"],
            )

        self.assertEqual(self.post({"preview": "restart"}).status_code, 400)
        data = prepare()
        self.assertEqual(self.post(data).status_code, 202)
        self.assertEqual(self.post(data).status_code, 409)
        with (
            patch.object(ops, "retest", side_effect=TimeoutError),
            patch.object(ops, "advisories", return_value=("offline", {})),
        ):
            ops.run()
        self.assertEqual(Operation.objects.get().state, "uncertain")
        self.assertEqual(self.post(prepare()).status_code, 409)
        data = prepare()
        health.observe("database", "failed", {})
        self.assertEqual(self.post(data).status_code, 409)
        ledger.verify()

    def test_advisories(self):
        from .platform import maintenance as ops

        item = dict(group="python", name="example", installed="1", pin="1")
        row = dict(
            group="python",
            name="example",
            source="python",
            version="1",
            candidate="2.0rc1",
            compatible=True,
            stable=True,
            severity="high",
            notice="PYSEC-2026-1",
        )
        self.assertNotIn("candidate", ops.evaluate([item], [row])[0])
        self.assertIn(
            "candidate", ops.evaluate([item], [dict(row, candidate="2.0")])[0]
        )
        with patch.object(ops, "FEED", Path("/nonexistent/synthetic")):
            self.assertEqual(ops.advisories()[0], "offline")

    def test_backup_schedule_and_retention(self):
        from .platform import recovery as rec
        from datetime import date, datetime, UTC
        from zoneinfo import ZoneInfo
        from types import SimpleNamespace

        tz = ZoneInfo("America/New_York")
        self.assertEqual(rec.due(date(2026, 3, 8), tz).astimezone(tz).hour, 3)
        self.assertEqual(rec.due(date(2026, 11, 1), tz).hour, 7)
        at = datetime(2026, 12, 26, 13, tzinfo=UTC)
        points = [
            SimpleNamespace(
                snapshot=i,
                cutoff=at - timedelta(days=i),
                verified=i == 222,
                rehearsed=i == 224,
                held=i == 240,
            )
            for i in range(260)
        ]
        retained = rec.retain(points, tz)
        self.assertTrue(set(range(7)) | {222, 224, 240} <= retained)
        self.assertLessEqual(len(retained), 20)
        with (
            patch.object(rec, "now", return_value=at),
            patch.object(rec, "ENABLED") as flag,
        ):
            flag.is_file.return_value = True
            rec.tick()
            rec.tick()
            self.assertEqual(Operation.objects.filter(target="backup").count(), 1)
            self.assertContains(
                self.client.get("/api/notifications", secure=True), "Backup health"
            )
            self.assertEqual(
                self.client.get("/api/admin/recovery", secure=True).status_code, 200
            )
            self.client.force_login(operator("BackupDenied"))
            self.assertNotContains(
                self.client.get("/api/notifications", secure=True), "Backup health"
            )
            self.assertEqual(
                self.client.get("/api/admin/recovery", secure=True).status_code, 403
            )
