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
            for path in [self.url, "/system"] + [
                prefix + area
                for area in ("audit", "maintenance", "recovery", "development")
                for prefix in ("/api/admin/", "/admin/")
            ]:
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

    def test_release_evidence_must_agree(self):
        from .platform.release import status, number

        build = dict(version="0.9.0-dev.8", build="a" * 40)
        verified = dict(**build, phase="verified")
        for progress in (None, {"phase": "verified"}, {**verified, "build": "b" * 40}):
            self.assertNotEqual(
                status(build, build, build, build, progress), "Builds match"
            )
        self.assertEqual(status(build, build, build, build, verified), "Builds match")
        self.assertFalse(
            health.current(Observation(attempted=now() + timedelta(hours=1)), 3)
        )
        ordered = [
            "0.9.0-dev.8",
            "0.10.0-dev.1",
            "1.0.0-dev.9",
            "1.0.0-rc.1",
            "1.0.0-rc.10",
            "1.0.0",
        ]
        self.assertEqual(sorted(reversed(ordered), key=number), ordered)

    def test_release_and_activation(self):
        from .platform.release import status, ready
        import json

        old = dict(version="0.8.0-dev.16", build="a" * 40)
        new = dict(version="0.8.0-dev.17", build="b" * 40)
        self.assertEqual(status(old, new, old, old, None), "Update available")
        self.assertEqual(status(new, new, new, old, None), "Incomplete restart")
        self.assertEqual(
            status(new, None, new, new, None), "Publication comparison unavailable"
        )
        with (
            TemporaryDirectory() as root,
            self.settings(ROOT=Path(root), BUILD=new["build"], VERSION=new["version"]),
        ):
            for phase in (
                "prepared",
                "paused",
                "migrating",
                "migrated",
                "activating",
                "failed",
                "verified",
            ):
                (Path(root) / "activation.json").write_text(
                    json.dumps(dict(**new, at=now().isoformat(), phase=phase))
                )
                self.assertEqual(ready(), phase == "verified")
                self.assertEqual(ready(probe=True), phase in ("activating", "verified"))
            with self.settings(VERSION=old["version"]):
                self.assertFalse(ready())
                self.assertEqual(
                    self.client.get("/healthz", secure=True).status_code, 503
                )
                self.assertEqual(
                    self.client.get("/api/session", secure=True).status_code, 503
                )
            (Path(root) / "publication.json").write_text(
                json.dumps(dict(**new, at=now().isoformat(), extra="PRIVATE_SENTINEL"))
            )
            self.assertNotContains(
                self.client.get("/api/admin/development", secure=True),
                "PRIVATE_SENTINEL",
            )
        self.client.force_login(operator("NotAdmin"))
        for path in ("maintenance", "development", "recovery"):
            for prefix in ("/admin/", "/api/admin/"):
                self.assertEqual(
                    self.client.get(prefix + path, secure=True).status_code, 403
                )

    def test_service_and_integrity_fail_closed(self):
        with (
            self.settings(BUILD="a" * 40),
            patch.object(
                health.subprocess,
                "check_output",
                side_effect=["active", TimeoutError()],
            ),
        ):
            health.pulse(True)
            row = Observation.objects.get(pk="scheduler")
            self.assertEqual(row.status, "service needs review")
            self.assertEqual(row.facts["timer"], "unknown")
        with patch.object(ledger, "verify", side_effect=ValueError):
            self.assertEqual(health.integrity()[0], "broken chain")

    def test_confirmation_audit_and_revocation(self):
        from .platform import maintenance as ops

        self.url = "/api/admin/maintenance"
        health.observe("database", "verified", {})
        data = dict(
            ticket=self.post({"preview": ops.TARGET}).json()["ticket"],
            confirmation=ops.TARGET,
            password=self.password,
        )
        with (
            patch.object(ops, "platform_event", side_effect=RuntimeError),
            self.assertRaises(RuntimeError),
        ):
            self.post(data)
        self.assertFalse(Operation.objects.exists())
        self.assertEqual(self.post(data).status_code, 202)
        a = self.owner.account
        a.generation += 1
        a.save()
        self.assertIsNone(ops.claim(ops.TARGET))
        self.assertEqual(Operation.objects.get().state, "denied")

    def test_failed_retest_postcheck(self):
        from .platform import maintenance as ops

        Operation.objects.create(
            target=ops.TARGET,
            actor=self.owner,
            generation=self.owner.account.generation,
        )
        with (
            patch.object(ops, "retest", return_value=True),
            patch.object(health, "database", return_value=("pending migrations", {})),
            patch.object(ops, "advisories", return_value=("offline", {})),
        ):
            ops.run()
        self.assertEqual(Operation.objects.get().state, "failed")

    def test_pressure_partial_and_mixed(self):
        with TemporaryDirectory() as root, self.settings(ROOT=Path(root)):
            Path(root, "journal-size.json").write_text('{"epoch":1,"bytes":1234}')
            with patch.object(
                health.storage,
                "usage",
                return_value=dict(
                    disk=0,
                    thumbnails=0,
                    orphan=0,
                    capacity=10**11,
                    free=1,
                    available=0,
                    corrupt=0,
                    missing=0,
                    orphan_count=0,
                ),
            ):
                state, facts = health.disk()
                self.assertEqual(state, "low space")
                self.assertEqual(facts["host_journal_bytes"], 1234)
            with patch.object(health.storage, "usage", side_effect=TimeoutError):
                self.assertEqual(health.disk()[0], "incomplete scan")
        with patch.object(
            health,
            "provider",
            side_effect=lambda p: (
                {"gmail": "paused", "docuseal": "review", "inkvoice": "failed"}[p],
                {},
            ),
        ):
            with TemporaryDirectory() as objects, self.settings(JASPER_STORAGE=objects):
                health.check()
        rows = {r["name"]: r["status"] for r in health.report()["checks"]}
        self.assertEqual(
            [rows[k] for k in ("gmail", "docuseal", "inkvoice")],
            ["paused", "review", "failed"],
        )

    def test_restored_notification_and_failed_transfer(self):
        from .platform import recovery as rec
        from .models import RecoveryPoint
        from notifications.center import source_state
        from notifications.models import Notification
        from django.core.management import call_command
        from io import StringIO
        import json

        prior = RecoveryPoint.objects.create(
            repository="a" * 64,
            manifest="b" * 64,
            snapshot="c" * 64,
            cutoff=now(),
            size=75,
            verified=now(),
        )
        job = Operation.objects.create(
            actor=self.owner,
            generation=self.owner.account.generation,
            target="backup",
            state="running",
        )
        with patch(
            "sys.stdin", StringIO(json.dumps({"id": str(job.pk), "state": "uncertain"}))
        ):
            call_command("backup_bridge", "record")
        rec.alert(self.owner)
        self.assertEqual(rec.summary()["success"], prior.transferred)
        notice = Notification.objects.get(kind="backup_health")
        self.assertEqual(source_state(notice)["state"], "Review required")
        health.observe("backup", "verified", {})
        self.assertEqual(source_state(notice)["resolution"], "condition_cleared")
        self.assertEqual(RecoveryPoint.objects.count(), 1)

    def test_logo_directory_verification(self):
        from configuration.models import BrandLogo
        from files import storage

        with TemporaryDirectory() as root, self.settings(JASPER_STORAGE=root):
            directory = Path(root, "branding")
            directory.mkdir(mode=0o700)
            data = b"synthetic logo"
            digest = storage.sha(data)
            logo = directory / (digest + ".png")
            logo.write_bytes(data)
            for version in (1, 2):
                BrandLogo.objects.create(
                    version=version,
                    digest=digest,
                    content_type="image/png",
                    width=1,
                    height=1,
                )
            state, facts = health.disk()
            self.assertEqual(state, "verified")
            self.assertEqual(facts["hashed"], 1)
            self.assertEqual(facts["file_bytes"], 0)
            self.assertEqual(
                storage.usage(clean=True, verify=True)["branding_bytes"],
                logo.stat().st_blocks * 512,
            )
            logo.write_bytes(b"modified")
            self.assertEqual(health.disk()[1]["corrupt"], 1)
            logo.unlink()
            self.assertEqual(health.disk()[1]["missing"], 1)
            logo.symlink_to("/dev/null")
            self.assertEqual(health.disk()[0], "incomplete scan")
            logo.unlink()
            directory.rmdir()
            self.assertEqual(health.disk()[1]["missing"], 1)
            directory.symlink_to(root)
            self.assertEqual(health.disk()[0], "incomplete scan")
            directory.unlink()
            Path(root, "unexpected").mkdir()
            self.assertEqual(health.disk()[0], "incomplete scan")


class DestinationSetup(TestCase):
    def test_setup_access_reauthentication_and_audit(self):
        from .platform import destination

        password = secrets.token_urlsafe(24)
        owner = User.objects.create_superuser("BackupAdmin", password=password)
        url = "/api/admin/destination"
        payload = dict(
            action="test", password=password, secret=secrets.token_urlsafe(32)
        )

        def post():
            return self.client.post(
                url, payload, content_type="application/json", secure=True
            )

        with patch.object(
            destination, "exchange", return_value={"error": True}
        ) as exchange:
            for actor in (None, operator("BackupWorker")):
                if actor:
                    self.client.force_login(actor)
                self.assertEqual(self.client.get(url, secure=True).status_code, 403)
                self.assertEqual(post().status_code, 403)
            self.client.force_login(owner)
            payload["password"] = secrets.token_hex(18)
            self.assertEqual(post().status_code, 403)
            payload["password"] = password
            payload["action"] = "transfer"
            self.assertEqual(post().status_code, 400)
            exchange.assert_not_called()
            payload["action"] = "test"
            self.assertEqual(post().json(), {"error": True})
            exchange.assert_called_once_with(
                {"action": "test", "secret": payload["secret"]}
            )
            rows = ledger.Audit.objects.filter(action="destination.test")
            self.assertEqual(rows.count(), 2)
            self.assertNotIn(payload["secret"], str(list(rows.values())))
            self.assertFalse(Operation.objects.filter(target="backup").exists())

    def test_activation_waits_for_next_window(self):
        from .platform import recovery

        User.objects.create_superuser("ScheduleAdmin", password=secrets.token_hex(16))
        with (
            TemporaryDirectory() as folder,
            patch.object(recovery, "MANAGED", Path(folder)),
        ):
            recovery.tick()
            self.assertFalse(Operation.objects.filter(target="backup").exists())
            self.assertNotEqual(recovery.summary()["status"], "overdue")
