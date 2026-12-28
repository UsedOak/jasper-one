"""Stage 8.4 chunk 1 credential vault checks. Synthetic values only."""

import io
import json
import os
import zipfile
from datetime import UTC, datetime, time, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from core.test_accounts import operator
from customers.models import Customer, Location
from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings
from django.utils.timezone import now
from equipment.models import Asset
from foundation.ledger import verify as verify_ledger
from foundation.models import Audit, Business
from projects.models import Project

from .models import Entry, Event


@override_settings(
    ALLOWED_HOSTS=["testserver"],
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
)
class CredentialVaultTests(TestCase):
    def setUp(self):
        root = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, CREDENTIALS_DIRECTORY=root))
        self.root = Path(root)
        self.key = self.root / "vault.key"
        self.key_bytes = os.urandom(32)
        self.key.write_bytes(self.key_bytes)
        self.password = "synthetic-vault-pass-" + os.urandom(6).hex()
        self.owner = User.objects.create_superuser("principal", password=self.password)
        self.staff = operator("Staff", password=self.password)
        self.staff.account.vault_access = True
        self.staff.account.save(update_fields=["vault_access"])
        self.client = Client()
        self.client.force_login(self.owner)
        self.staff_client = Client()
        self.staff_client.force_login(self.staff)
        self.anonymous = Client()
        self.customer = Customer.objects.create(
            name="Synthetic Vault Client", kind="Business", status="Client"
        )
        self.other = Customer.objects.create(
            name="Other Vault Client", kind="Business", status="Client"
        )
        self.site = Location.objects.create(
            customer=self.customer, name="Synthetic Site", address="1 Test Way"
        )
        self.other_site = Location.objects.create(
            customer=self.other, name="Other Site", address="2 Test Way"
        )
        self.project = Project.objects.create(
            customer=self.customer,
            name="Synthetic Project",
            kind="Infrastructure",
            status="Planning",
        )
        self.other_project = Project.objects.create(
            customer=self.other,
            name="Other Project",
            kind="Infrastructure",
            status="Planning",
        )
        self.asset = Asset.objects.create(
            customer=self.customer, name="Synthetic Router"
        )
        self.other_asset = Asset.objects.create(
            customer=self.other, name="Other Router"
        )
        self.title = "Synthetic Router Login 84"
        self.username = "synthetic-user-marker-84-B"
        self.secret = "synthetic-secret-marker-84-A"
        self.note = "synthetic-note-marker-84-C"
        self.billing = "•••• 4421"

    def post(self, action, status=200, client=None, **data):
        response = (client or self.client).post(
            "/api/credentials",
            {"action": action, **data},
            secure=True,
            content_type="application/json",
        )
        self.assertEqual(response.status_code, status, response.content[:300])
        return response

    def unlock(self, client=None):
        response = self.post("unlock", client=client, password=self.password)
        self.assertEqual(response.json()["seconds"], 1800)
        return response

    def payload(self, **changes):
        data = {
            "customer": str(self.customer.pk),
            "location": str(self.site.pk),
            "project": str(self.project.pk),
            "asset": str(self.asset.pk),
            "title": self.title,
            "category": "Network",
            "expiry": "2027-01-10",
            "fields": [
                {"label": "Username", "kind": "username", "value": self.username},
                {"label": "Password", "kind": "password", "value": self.secret},
                {"label": "Notes", "kind": "note", "value": self.note},
                {"label": "Billing", "kind": "billing", "value": self.billing},
            ],
        }
        data.update(changes)
        return data

    def create(self, client=None, **changes):
        self.unlock(client)
        response = self.post(
            "create", status=201, client=client, **self.payload(**changes)
        )
        return response.json()

    def assert_no_markers(self, content, label):
        if isinstance(content, str):
            content = content.encode()
        for marker in (self.username, self.secret, self.note, self.billing):
            self.assertNotIn(marker.encode(), content, label)

    def test_unlock_access_auto_lock_rate_limit_and_password_change(self):
        self.assertEqual(
            self.anonymous.post(
                "/api/credentials",
                {"action": "list"},
                secure=True,
                content_type="application/json",
            ).status_code,
            403,
        )
        self.assertEqual(
            self.anonymous.get(
                "/api/credentials/options",
                {"customer": str(self.customer.pk)},
                secure=True,
            ).status_code,
            403,
        )
        locked = self.post("list", status=403)
        self.assertIn("Verify your password again", locked.json()["detail"])
        for _ in range(5):
            self.post("unlock", status=403, password="wrong-synthetic-password")
        self.post("unlock", status=429, password=self.password)
        from core.models import Attempt

        Attempt.objects.update(start=now() - timedelta(minutes=11))
        self.unlock()
        listed = self.post("list")
        self.assertEqual(listed["Cache-Control"], "no-store")
        self.assertGreater(listed.json()["seconds"], 0)
        self.post("lock")
        self.post("list", status=403)

        self.unlock(self.staff_client)
        self.post("list", client=self.staff_client)
        other = Client()
        other.force_login(self.owner)
        self.unlock()
        self.post("list", status=403, client=other)
        start = now().fromtimestamp(self.client.session["credentials"][1], tz=now().tzinfo)
        with patch("credentials.api.timezone.now", return_value=start + timedelta(seconds=1799)):
            self.assertEqual(self.post("list").json()["seconds"], 1)
        with patch("credentials.api.timezone.now", return_value=start + timedelta(seconds=1800)):
            self.post("list", status=403)
        self.unlock(self.staff_client)
        new_password = "synthetic-new-pass-" + os.urandom(7).hex()
        changed = self.staff_client.post(
            "/api/password",
            {"current": self.password, "password": new_password},
            secure=True,
        )
        self.assertEqual(changed.status_code, 200, changed.content[:200])
        self.post("list", status=403, client=self.staff_client)
        self.post(
            "unlock", status=403, client=self.staff_client, password=self.password
        )

    def test_encrypted_storage_masked_reveal_copy_and_audit(self):
        created = self.create()
        entry = Entry.objects.get(pk=created["id"])
        for marker in (self.username, self.secret, self.note, self.billing):
            self.assertNotIn(marker.encode(), bytes(entry.sealed))
        for marker in (self.title, "Username", "Password"):
            self.assertNotIn(marker.encode(), bytes(entry.sealed))
        self.assertEqual(created["expiryStatus"], "upcoming")
        self.assertTrue(created["expiryLabel"].startswith("Expires in "))
        self.assertEqual(created["customer"]["name"], "Synthetic Vault Client")
        self.assertEqual(created["location"]["name"], "Synthetic Site")
        self.assertEqual(created["project"]["code"], self.project.code)
        self.assertEqual(created["asset"]["code"], self.asset.code)
        masked = created["fields"]
        self.assertEqual(masked[0]["masked"], "••••••••")
        self.assertEqual(masked[0]["kindLabel"], "Username")
        self.assertEqual(masked[3]["masked"], self.billing)
        self.assertFalse(masked[3]["revealable"])
        listed = self.post("list")
        self.assertNotIn(self.username, listed.content.decode())
        self.assertNotIn(self.secret, listed.content.decode())
        self.assertNotIn(self.note, listed.content.decode())

        view = self.post("reveal", id=created["id"], index=0, mode="view")
        self.assertEqual(view.json()["value"], self.username)
        self.assertEqual(view["Cache-Control"], "no-store")
        copied = self.post("reveal", id=created["id"], index=1, mode="copy")
        self.assertEqual(copied.json()["value"], self.secret)
        billing = self.post("reveal", id=created["id"], index=3, mode="view")
        self.assertEqual(billing.json()["value"], self.billing)
        self.assertEqual(billing.json()["masked"], self.billing)
        self.post("reveal", status=400, id=created["id"], index=9, mode="view")
        self.post("reveal", status=400, id=created["id"], index=0, mode="other")

        audits = Audit.objects.filter(source="credentials.event")
        self.assertTrue(audits.filter(action="Field revealed").exists())
        self.assertTrue(audits.filter(action="Field copied").exists())
        for audit in audits:
            text = json.dumps(audit.metadata)
            self.assert_no_markers(text, "audit metadata")
            self.assertNotIn("Username", text)
            self.assertNotIn(self.title, text)
        events = Business.objects.filter(action__startswith="credential.")
        self.assertEqual(
            list(events.values_list("action", flat=True).order_by("action")),
            ["credential.created"],
        )
        self.assertEqual(events.get().metadata, {"version": 1, "fields": 4})
        self.assertGreater(verify_ledger()[0], 0)

        draft = self.post("draft", id=created["id"])
        self.assertEqual(draft.json()["fields"][1]["value"], self.secret)
        edit_audit = Audit.objects.get(action="Credential edit opened")
        self.assert_no_markers(json.dumps(edit_audit.metadata), "draft audit")

        self.post(
            "create",
            status=400,
            customer=str(self.customer.pk),
            title="Bad billing",
            category="Billing",
            fields=[
                {"label": "Card", "kind": "billing", "value": "4111 1111 1111 1111"}
            ],
        )
        self.post(
            "create",
            status=400,
            customer=str(self.customer.pk),
            title="Bad billing",
            category="Billing",
            fields=[{"label": "Card", "kind": "billing", "value": "1234"}],
        )
        self.post(
            "create",
            status=400,
            customer=str(self.customer.pk),
            title="Bad fields",
            category="Other",
            fields=[],
        )
        self.post(
            "create",
            status=400,
            customer=str(self.customer.pk),
            title="Bad kind",
            category="Other",
            fields=[{"label": "X", "kind": "card", "value": "x"}],
        )
        self.post(
            "create",
            status=400,
            customer=str(self.customer.pk),
            title="Bad expiry",
            category="Other",
            expiry="2027-02-30",
            fields=[{"label": "X", "kind": "note", "value": "x"}],
        )
        self.post(
            "create",
            status=400,
            customer=str(self.customer.pk),
            title="Bad category",
            category="Secrets",
            fields=[{"label": "X", "kind": "note", "value": "x"}],
        )
        self.post(
            "create",
            status=400,
            customer=str(self.customer.pk),
            title="Bad value",
            category="Other",
            fields=[{"label": "X", "kind": "password", "value": "bad\x00value"}],
        )
        self.post(
            "create",
            status=400,
            customer=str(self.customer.pk),
            title="Too long",
            category="Other",
            fields=[{"label": "X", "kind": "password", "value": "x" * 2001}],
        )
        self.post(
            "create",
            status=400,
            customer=str(self.customer.pk),
            title="Extra",
            category="Other",
            fields=[{"label": "X", "kind": "password", "value": "x"}],
            secret="unexpected",
        )
        ending = self.post(
            "create",
            status=201,
            customer=str(self.customer.pk),
            title="Bank ending",
            category="Billing",
            fields=[{"label": "Bank", "kind": "billing", "value": "Bank ending 9087"}],
        )
        self.assertEqual(ending.json()["fields"][0]["masked"], "Bank ending 9087")

    def test_website_scope_requires_unlock_and_same_customer(self):
        from projects.models import Website
        site = Website.objects.create(customer=self.customer, name="Studio", domain="example.org", platform="Static")
        other = Website.objects.create(customer=self.other, name="Shop", domain="example.net", platform="Static")
        self.post("list", website=str(site.pk), status=403)
        self.unlock()
        self.post("create", status=400, **self.payload(website=str(other.pk)))
        entry = self.post("create", status=201, **self.payload(website=str(site.pk))).json()
        self.assertEqual(entry["website"]["name"], "Studio")
        self.assertFalse(self.post("list",website=str(other.pk)).json()["items"])
        scoped = self.post("list",website=str(site.pk)).json()["items"]
        self.assertEqual([item["id"] for item in scoped], [entry["id"]])
        self.assertNotIn("website", self.post("list").json()["items"][0]["fields"][0])

    def test_ownership_stale_writes_archive_merge_and_links(self):
        self.unlock()
        self.post(
            "create", status=400, **self.payload(location=str(self.other_site.pk))
        )
        self.post(
            "create", status=400, **self.payload(project=str(self.other_project.pk))
        )
        self.post("create", status=400, **self.payload(asset=str(self.other_asset.pk)))
        restricted = Customer.objects.create(
            name="Restricted Vault Client", kind="Business", status="Do Not Engage"
        )
        self.post(
            "create",
            status=403,
            customer=str(restricted.pk),
            title="Restricted",
            category="Other",
            fields=[{"label": "X", "kind": "note", "value": "x"}],
        )
        created = self.post("create", status=201, **self.payload()).json()
        key = self.post(
            "edit",
            status=409,
            id=created["id"],
            version=99,
            **self.payload(title="Stale"),
        )
        self.assertIn("changed", key.json()["detail"])
        self.post(
            "edit",
            status=400,
            id=created["id"],
            version=1,
            **self.payload(customer=str(self.other.pk)),
        )
        moved = self.post(
            "edit",
            id=created["id"],
            version=1,
            customer=str(self.other.pk),
            location=None,
            project=None,
            asset=None,
            title="Moved credential",
            category="Account",
            expiry=None,
            fields=[{"label": "New Secret", "kind": "secret", "value": self.secret}],
        ).json()
        self.assertEqual(moved["customer"]["id"], str(self.other.pk))
        self.assertEqual(moved["version"], 2)
        self.assertIsNone(moved["location"])
        self.assertEqual(moved["expiryLabel"], "No expiry")
        revealed = self.post("reveal", id=created["id"], index=0, mode="view")
        self.assertEqual(revealed.json()["value"], self.secret)
        archived = self.post("archive", id=created["id"], version=2).json()
        self.assertTrue(archived["archived"])
        self.assertEqual(archived["version"], 3)
        self.post("archive", status=400, id=created["id"], version=3)
        self.post(
            "edit",
            status=400,
            id=created["id"],
            version=3,
            customer=str(self.other.pk),
            title="Edit archived",
            category="Account",
            fields=[{"label": "X", "kind": "note", "value": "x"}],
        )
        Customer.objects.filter(pk=self.other.pk).update(status="Archived")
        self.post("restore", status=403, id=created["id"], version=3)
        Customer.objects.filter(pk=self.other.pk).update(status="Client")
        restored = self.post("restore", id=created["id"], version=3).json()
        self.assertFalse(restored["archived"])
        self.assertEqual(restored["version"], 4)
        self.post("restore", status=400, id=created["id"], version=4)
        self.post("delete", status=400, id=created["id"])

        customer = Customer.objects.create(
            name="Merge Vault Source", kind="Business", status="Client"
        )
        target = Customer.objects.create(
            name="Merge Vault Target", kind="Business", status="Client"
        )
        site = Location.objects.create(
            customer=customer, name="Merge Site", address="3 Test Way"
        )
        self.unlock(self.staff_client)
        owner_entry = self.post(
            "create",
            status=201,
            customer=str(customer.pk),
            location=str(site.pk),
            title="Merge credential",
            category="Other",
            fields=[{"label": "Secret", "kind": "secret", "value": self.secret}],
        ).json()
        restricted = Client()
        restricted.force_login(operator("NoVault"))
        for action in ("preview", "confirm"):
            denied = restricted.post(
                f"/api/customers/{target.id}/merge",
                {"source": customer.number, "version": target.version, "action": action},
                secure=True, content_type="application/json",
            )
            self.assertEqual(denied.status_code, 403)
            self.assertNotIn(owner_entry["id"], denied.content.decode())
        preview = self.client.post(
            f"/api/customers/{target.id}/merge",
            {"source": customer.number, "version": target.version, "action": "preview"},
            secure=True,
            content_type="application/json",
        )
        self.assertEqual(preview.status_code, 200, preview.content[:200])
        self.assertIn(owner_entry["id"], preview.json()["move"]["credentials"])

        def confirm():
            return self.client.post(
                f"/api/customers/{target.id}/merge",
                {
                    "source": customer.number,
                    "version": target.version,
                    "action": "confirm",
                    "token": preview.json()["token"],
                    "confirmed": True,
                    "reason": "Synthetic vault merge",
                    "choices": {key: "keep" for key in preview.json()["conflicts"]},
                },
                secure=True,
                content_type="application/json",
            )

        original_key = self.key.read_bytes()
        self.key.write_bytes(os.urandom(32))
        self.assertEqual(confirm().status_code, 400)
        self.assertTrue(
            Entry.objects.filter(pk=owner_entry["id"], customer=customer).exists()
        )
        self.assertTrue(Location.objects.filter(pk=site.pk, customer=customer).exists())
        self.key.write_bytes(original_key)
        confirmed = confirm()
        self.assertEqual(confirmed.status_code, 200, confirmed.content[:300])
        entry = Entry.objects.get(pk=owner_entry["id"])
        self.assertEqual(entry.customer_id, target.pk)
        self.assertEqual(entry.location_id, site.pk)
        self.assertEqual(entry.location.customer_id, target.pk)
        self.assertEqual(
            self.post("reveal", id=owner_entry["id"], index=0, mode="view").json()[
                "value"
            ],
            self.secret,
        )

        self.post(
            "archive", status=409, id=owner_entry["id"], version=owner_entry["version"]
        )
        self.post(
            "edit",
            client=self.staff_client,
            status=409,
            id=owner_entry["id"],
            version=owner_entry["version"],
            **self.payload(
                customer=str(customer.pk),
                location=str(site.pk),
                project=None,
                asset=None,
            ),
        )
        self.assertEqual(entry.version, owner_entry["version"] + 1)

    def test_list_continues_across_archived_and_active_entries(self):
        first = self.create()
        second = self.post("create", status=201, **self.payload()).json()
        self.post("archive", id=second["id"], version=second["version"])
        with patch("credentials.api.MAX_ENTRIES", 1):
            page = self.post("list").json()
            self.assertEqual(page["next"], second["id"])
            self.assertEqual([row["id"] for row in page["items"]], [second["id"]])
            page = self.post("list", after=page["next"]).json()
            self.assertEqual([row["id"] for row in page["items"]], [first["id"]])
            self.assertIsNone(page["next"])
            self.post("list", after="bad", status=400)
            self.post("lock")
            self.post("list", after=second["id"], status=403)

    def test_key_recovery_fail_closed_and_runtime_errors(self):
        created = self.create()
        entry = Entry.objects.get(pk=created["id"])
        sealed = bytes(entry.sealed)
        self.key.write_bytes(os.urandom(32))
        denied = self.post("list", status=422)
        self.assertNotIn(self.secret, denied.content.decode())
        self.key.unlink()
        missing = self.post("list", status=503)
        self.assertNotIn(self.secret, missing.content.decode())
        self.post(
            "create",
            status=503,
            customer=str(self.customer.pk),
            title="No key",
            category="Other",
            fields=[{"label": "X", "kind": "note", "value": "x"}],
        )
        self.assertEqual(Entry.objects.count(), 1)
        self.key.write_bytes(self.key_bytes)
        self.post("list")
        Entry.objects.filter(pk=created["id"]).update(sealed=b"v1" + os.urandom(48))
        self.post("list", status=422)
        Entry.objects.filter(pk=created["id"]).update(sealed=sealed, key_version=2)
        self.post("list", status=503)
        Entry.objects.filter(pk=created["id"]).update(key_version=1)
        self.assertEqual(
            self.post("reveal", id=created["id"], index=1, mode="view").json()["value"],
            self.secret,
        )
        failures = Event.objects.filter(action="Vault verification failed")
        self.assertTrue(failures.exists())
        for event in failures:
            self.assertNotIn(self.secret, json.dumps(event.changes))
        self.assertTrue(
            Audit.objects.filter(
                source="credentials.event", action="Vault verification failed"
            ).exists()
        )

    def test_search_suggestions_exports_and_options_exclude_vault(self):
        created = self.create()
        search = self.client.post(
            "/api/search",
            {"q": "marker-84"},
            secure=True,
            content_type="application/json",
        )
        self.assertEqual(search.status_code, 200)
        self.assertEqual(search["Cache-Control"], "no-store")
        self.assertNotIn(self.secret, search.content.decode())
        self.assertNotIn(self.username, search.content.decode())
        for marker in (self.secret, self.username, self.note, self.title):
            self.assertNotIn(marker, search.content.decode())
        preview = self.client.get(
            "/api/exports/preview",
            {"scope": "handover", "customer": str(self.customer.pk)},
            secure=True,
        )
        self.assertEqual(preview.status_code, 200)
        self.assert_no_markers(preview.content, "handover preview")
        exported = self.client.post(
            "/api/exports/download",
            {"scope": "internal", "format": "zip", "includeHistory": True},
            secure=True,
            content_type="application/json",
        )
        body = (
            b"".join(exported.streaming_content)
            if getattr(exported, "streaming", False)
            else exported.content
        )
        self.assertEqual(exported.status_code, 200, body[:200])
        self.assert_no_markers(body, "internal zip")
        with zipfile.ZipFile(io.BytesIO(body)) as archive:
            for name in archive.namelist():
                self.assert_no_markers(archive.read(name), name)

        options = self.client.get(
            "/api/credentials/options",
            {"customer": str(self.customer.pk)},
            secure=True,
        )
        self.assertEqual(options.status_code, 200)
        data = options.json()
        self.assertEqual(
            [item["name"] for item in data["locations"]], ["Synthetic Site"]
        )
        self.assertEqual(
            [item["id"] for item in data["projects"]], [str(self.project.pk)]
        )
        self.assertEqual([item["id"] for item in data["assets"]], [str(self.asset.pk)])
        self.assertNotIn(str(self.other_site.pk), options.content.decode())
        bad = self.client.get(
            "/api/credentials/options", {"customer": "bad"}, secure=True
        )
        self.assertEqual(bad.status_code, 400)
        self.staff_client.force_login(self.staff)
        self.assertEqual(
            self.staff_client.get(
                "/api/credentials/options",
                {"customer": str(self.customer.pk)},
                secure=True,
            ).status_code,
            200,
        )
        entry = Entry.objects.get(pk=created["id"])
        self.assertEqual(entry.version, 1)

    def test_expiry_reminders_resolution_and_secret_exclusion(self):
        from configuration import calendar as business_calendar
        from core.models import Account
        from notifications.center import restrict_customer
        from notifications.models import Notification, NotificationLog
        from notifications.preferences import KIND_CATEGORY
        from notifications.schedule import run_notification_pass

        owner_account = Account.objects.get(user=self.owner)
        today = business_calendar.today()
        at = datetime.combine(today, time(12), tzinfo=UTC)
        upcoming = (today + timedelta(days=20)).isoformat()
        created = self.create(expiry=upcoming)

        run_notification_pass(at=at)
        run_notification_pass(at=at)
        rows = list(
            Notification.objects.filter(
                account=owner_account, kind="vault_expiry"
            ).order_by("created")
        )
        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row.priority, "Standard")
        self.assertEqual(row.source_type, "credential")
        self.assertEqual(str(row.source_id), created["id"])
        self.assertEqual(row.reference, upcoming)
        self.assertEqual(row.target, "/vault")
        token = (today + timedelta(days=20)).strftime("%Y%m%d")
        self.assertEqual(row.dedupe_key, f"vault_expiry:{created['id']}:{token}:30d")
        self.assertIn(self.customer.name, row.subject)
        self.assertIn(upcoming, row.subject)
        self.assertNotIn(self.title, row.subject)
        for marker in (self.username, self.secret, self.note, self.billing):
            self.assertNotIn(marker, row.subject)
        self.assertEqual(KIND_CATEGORY["vault_expiry"], "reminders")
        preferences = self.client.get("/api/notifications/preferences", secure=True)
        self.assertEqual(preferences.status_code, 200)
        self.assertFalse(preferences.json()["preferences"]["push_enabled"])
        listed = self.client.get("/api/notifications", secure=True)
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed["Cache-Control"], "no-store")
        text = listed.content.decode()
        self.assertIn("Credential expiry", text)
        self.assertIn('"/vault"', text)
        self.assert_no_markers(text, "notifications")
        self.assertNotIn(self.title, text)
        item = next(
            entry for entry in listed.json()["items"] if entry["id"] == str(row.pk)
        )
        self.assertEqual(item["nextAction"]["url"], "/vault")
        self.assertFalse(item["nextAction"]["blocked"])
        for log_row in NotificationLog.objects.filter(subject=row.pk):
            self.assert_no_markers(json.dumps(log_row.metadata), "notification log")

        new_expiry = (today + timedelta(days=40)).isoformat()
        self.post(
            "edit", id=created["id"], version=1, **self.payload(expiry=new_expiry)
        )
        row.refresh_from_db()
        self.assertIsNotNone(row.resolved_at)
        self.assertEqual(row.resolution, "deadline_changed")
        run_notification_pass(at=at)
        self.assertEqual(
            Notification.objects.filter(
                account=owner_account, source_id=created["id"]
            ).count(),
            1,
        )
        later = at + timedelta(days=12)
        run_notification_pass(at=later)
        rows = list(
            Notification.objects.filter(
                account=owner_account, source_id=created["id"]
            ).order_by("created")
        )
        self.assertEqual(len(rows), 2)
        self.assertEqual(
            rows[1].dedupe_key,
            f"vault_expiry:{created['id']}:{(today + timedelta(days=40)).strftime('%Y%m%d')}:30d",
        )
        self.assertEqual(rows[1].reference, new_expiry)
        self.post("archive", id=created["id"], version=2)
        rows[1].refresh_from_db()
        self.assertEqual(rows[1].resolution, "source_closed")

        overdue_expiry = (today - timedelta(days=1)).isoformat()
        overdue = self.create(expiry=overdue_expiry, title="Overdue Vault Credential")
        run_notification_pass(at=at)
        expired_rows = Notification.objects.filter(
            account=owner_account, source_id=overdue["id"], kind="vault_expiry"
        )
        self.assertEqual(expired_rows.count(), 1)
        expired = expired_rows.get()
        self.assertEqual(
            expired.dedupe_key,
            f"vault_expiry:{overdue['id']}:{(today - timedelta(days=1)).strftime('%Y%m%d')}:expired",
        )
        self.assertIn(overdue_expiry, expired.subject)
        self.assertNotIn("Overdue Vault Credential", expired.subject)
        revealed = self.post("reveal", id=overdue["id"], index=1, mode="copy").json()
        self.assertEqual(revealed["value"], self.secret)
        for log_row in NotificationLog.objects.filter(subject=expired.pk):
            self.assert_no_markers(json.dumps(log_row.metadata), "expired log")

        restricted_customer = Customer.objects.create(
            name="Restricted Expiry Client", kind="Business", status="Client"
        )
        restricted = self.post(
            "create",
            status=201,
            customer=str(restricted_customer.pk),
            title="Restricted Vault Credential",
            category="Account",
            expiry=(today + timedelta(days=10)).isoformat(),
            fields=[{"label": "Password", "kind": "password", "value": self.secret}],
        ).json()
        run_notification_pass(at=at)
        restricted_row = Notification.objects.get(
            account=owner_account, source_id=restricted["id"], kind="vault_expiry"
        )
        Customer.objects.filter(pk=restricted_customer.pk).update(
            status="Do Not Engage"
        )
        restrict_customer(restricted_customer, actor=self.owner)
        restricted_row.refresh_from_db()
        self.assertEqual(restricted_row.resolution, "restricted")
        self.assertEqual(restrict_customer(restricted_customer, actor=self.owner), 0)
        self.assertTrue(verify_ledger()[0] > 0)

    def test_individual_grant_revocation_and_private_reminders(self):
        from core.models import Event
        from notifications.models import Notification
        from notifications.schedule import run_notification_pass

        user = operator("Default", password=self.password)
        account = user.account
        client = Client()
        self.assertTrue(client.login(username=user.username, password=self.password))
        self.post("unlock", client=client, status=403, password=self.password)
        self.assertEqual(client.get("/api/credentials/options", secure=True).status_code, 403)
        self.assertEqual(client.get("/vault", secure=True).status_code, 302)
        self.create(expiry=(now().date() + timedelta(days=10)).isoformat())
        run_notification_pass()
        rows = Notification.objects.filter(account=account, source_type="credential")
        self.assertFalse(rows.exists())

        def change(action, version, status=200, actor=self.client):
            result = actor.post("/api/admin/manage", dict(
                action=action, id=str(account.pk), version=version, confirm="yes"
            ), secure=True)
            self.assertEqual(result.status_code, status)

        change("grant_vault", 1, 403, client)
        change("grant_vault", 1)
        change("remove_vault", 1, 409)
        self.assertTrue(client.login(username=user.username, password=self.password))
        self.unlock(client)
        self.post("list", client=client)
        run_notification_pass()
        self.assertEqual(rows.count(), 1)
        self.assertContains(client.get("/api/notifications", secure=True), "Credential expiry")
        change("remove_vault", 2)
        self.post("list", client=client, status=403)
        self.assertTrue(client.login(username=user.username, password=self.password))
        self.assertNotContains(client.get("/api/notifications", secure=True), "Credential expiry")
        self.assertEqual(rows.count(), 1)
        notice = rows.get()
        self.assertEqual(client.post(
            "/api/notifications", {"action": "read", "id": str(notice.pk), "version": notice.version},
            secure=True, content_type="application/json",
        ).status_code, 404)
        self.assertEqual(client.post(
            "/api/notifications", {"action": "read_all"},
            secure=True, content_type="application/json",
        ).status_code, 200)
        notice.refresh_from_db()
        self.assertIsNone(notice.read_at)
        change("grant_vault", 3)
        self.assertTrue(client.login(username=user.username, password=self.password))
        self.post("list", client=client, status=403)
        self.assertEqual(Event.objects.filter(target=account.pk, actor=self.owner.pk,
                                             action="account.grant_vault").count(), 2)
